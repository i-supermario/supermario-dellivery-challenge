"""Ops console API: login, live list with filters, conversation view, human takeover, metrics, test tools."""

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app import conversations as svc
from app.agent import ALL_STATES
from app.brands import ALL_ACTIONS, ALL_LANGS, DEFAULT, TONES, Action, Lang, Tone, merge
from app.config import get_settings, now_ist
from app.conversations import Deps
from app.db import BrandSetting, Conversation, Event, Message, Shipment, TmsWrite, from_db_time, get_db
from app.deps import (
    SESSION_COOKIE,
    SESSION_MAX_AGE_S,
    check_credentials,
    get_deps,
    make_session_token,
    require_user,
)
from app.metrics import compute_metrics
from app.privacy import mask_phone_for_display
from app.tms import TmsError

auth_router = APIRouter(prefix="/api/auth", tags=["auth"])
router = APIRouter(prefix="/api/ops", tags=["ops"], dependencies=[Depends(require_user)])

REASONS = ["CUSTOMER_NOT_REACHABLE", "ADDRESS_ISSUE", "FUTURE_DELIVERY_REQUESTED", "CUSTOMER_REFUSED", "COD_NOT_READY"]


def _iso(dt: Any) -> str | None:
    d = from_db_time(dt)
    return d.isoformat() if d else None


# ---- auth -------------------------------------------------------------------
class Login(BaseModel):
    username: str = Field(max_length=100)
    password: str = Field(max_length=200)


@auth_router.post("/login")
def login(body: Login, response: Response) -> dict[str, str]:
    if not check_credentials(body.username, body.password):
        raise HTTPException(401, "invalid username or password")
    response.set_cookie(SESSION_COOKIE, make_session_token(body.username), max_age=SESSION_MAX_AGE_S,
                        httponly=True, samesite="lax", secure=get_settings().cookie_secure)
    return {"user": body.username}


@auth_router.post("/logout")
def logout(response: Response) -> dict[str, bool]:
    response.delete_cookie(SESSION_COOKIE)
    return {"ok": True}


@auth_router.get("/me")
def me(user: str = Depends(require_user)) -> dict[str, str]:
    return {"user": user}


# ---- list + detail ---------------------------------------------------------------
@router.get("/conversations")
def list_conversations(state: str | None = None, reason: str | None = None, brand: str | None = None,
                       language: str | None = None, attention: bool | None = None, mode: str | None = None,
                       q: str | None = None, page: int = 1, page_size: int = 50,
                       db: Session = Depends(get_db)) -> dict[str, Any]:
    page_size = max(1, min(page_size, 200))
    stmt = select(Conversation, Shipment).join(Shipment, Conversation.shipment_id == Shipment.id)
    if state:
        stmt = stmt.where(Conversation.state == state)
    if reason:
        stmt = stmt.where(Shipment.reason_code == reason)
    if brand:
        stmt = stmt.where(Shipment.brand == brand)
    if language:
        stmt = stmt.where(Conversation.language == language)
    if attention is not None:
        stmt = stmt.where(Conversation.needs_attention.is_(attention))
    if mode:
        stmt = stmt.where(Conversation.mode == mode)
    if q:
        like = f"%{q.strip()}%"
        stmt = stmt.where(or_(Shipment.awb.ilike(like), Conversation.id.ilike(like)))
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    last_activity = func.coalesce(Conversation.last_customer_at, Conversation.last_agent_at, Conversation.created_at)
    rows = db.execute(stmt.order_by(Conversation.needs_attention.desc(), last_activity.desc())
                      .offset((page - 1) * page_size).limit(page_size)).all()
    ids = [c.id for c, _ in rows]
    last_msg: dict[str, str] = {}
    if ids:
        sub = select(Message.conversation_id, func.max(Message.id).label("mid")).where(
            Message.conversation_id.in_(ids)).group_by(Message.conversation_id).subquery()
        for cid, text in db.execute(select(Message.conversation_id, Message.text).join(sub, Message.id == sub.c.mid)):
            last_msg[cid] = text[:120]
    items = [{
        "id": c.id, "awb": s.awb, "brand": s.brand, "reason_code": s.reason_code, "state": c.state, "mode": c.mode,
        "language": c.language, "needs_attention": c.needs_attention, "attention_reason": c.attention_reason,
        "outcome": (c.outcome or {}).get("action"), "last_message": last_msg.get(c.id, ""),
        "created_at": _iso(c.created_at),
        "last_activity_at": _iso(max(filter(None, [c.last_customer_at, c.last_agent_at, c.created_at]))),
    } for c, s in rows]
    return {"items": items, "total": total, "page": page, "page_size": page_size}


@router.get("/filters")
def filters(db: Session = Depends(get_db)) -> dict[str, list[str]]:
    brands = sorted(b for b in db.scalars(select(Shipment.brand).distinct()) if b)
    return {"brands": brands, "reasons": REASONS, "languages": list(ALL_LANGS), "states": list(ALL_STATES)}


def _get_conv(db: Session, conversation_id: str) -> Conversation:
    conv = db.get(Conversation, conversation_id)
    if conv is None:
        raise HTTPException(404, "conversation not found")
    return conv


@router.get("/transcripts")
def export_transcripts(ids: str = "", db: Session = Depends(get_db), deps: Deps = Depends(get_deps)) -> JSONResponse:
    """Dev only: transcripts of the given conversations (comma-separated ids), or of all of them, as a JSON download."""
    if not deps.settings.dev_tools:
        raise HTTPException(404, "Not found")
    stmt = select(Conversation, Shipment).join(Shipment, Conversation.shipment_id == Shipment.id).order_by(
        Conversation.created_at)
    wanted = [i for i in ids.split(",") if i]
    if wanted:
        stmt = stmt.where(Conversation.id.in_(wanted))
    rows = db.execute(stmt).all()
    msgs: dict[str, list[dict[str, Any]]] = {c.id: [] for c, _ in rows}
    for m in db.scalars(select(Message).where(Message.conversation_id.in_(msgs)).order_by(Message.id)):
        msgs[m.conversation_id].append({"role": m.role, "text": m.text, "at": _iso(m.created_at)})
    out = [{"id": c.id, "awb": s.awb, "brand": s.brand, "reason_code": s.reason_code, "language": c.language,
            "state": c.state, "outcome": c.outcome, "created_at": _iso(c.created_at), "messages": msgs[c.id]}
           for c, s in rows]
    name = f"transcripts-{now_ist():%Y%m%d-%H%M}.json"
    return JSONResponse(out, headers={"Content-Disposition": f'attachment; filename="{name}"'})


@router.get("/conversations/{conversation_id}")
def conversation_detail(conversation_id: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    conv = _get_conv(db, conversation_id)
    s = conv.shipment
    msgs = db.scalars(select(Message).where(Message.conversation_id == conv.id).order_by(Message.id)).all()
    events = db.scalars(select(Event).where(Event.shipment_id == s.id).order_by(Event.id)).all()
    writes = db.scalars(select(TmsWrite).where(TmsWrite.shipment_id == s.id).order_by(TmsWrite.id)).all()
    return {
        "conversation": {
            "id": conv.id, "state": conv.state, "mode": conv.mode, "language": conv.language,
            "pending": conv.pending, "outcome": conv.outcome, "needs_attention": conv.needs_attention,
            "attention_reason": conv.attention_reason, "llm_cost_inr": round(conv.llm_cost_inr, 3),
            "created_at": _iso(conv.created_at), "resolved_at": _iso(conv.resolved_at),
            "reminder_sent_at": _iso(conv.reminder_sent_at),
        },
        "shipment": {
            "awb": s.awb, "ndr_id": s.ndr_id, "brand": s.brand, "reason_code": s.reason_code,
            "courier_remark": (s.raw or {}).get("courier_remark"), "attempt_no": (s.raw or {}).get("attempt_no"),
            "cod_amount": s.cod_amount, "customer_name": s.customer_name,
            "customer_phone": mask_phone_for_display(s.customer_phone), "city": s.city,
            "address": (s.raw or {}).get("address"), "preferred_language": s.preferred_language,
            "opted_out": s.opted_out,
        },
        "messages": [{"id": m.id, "role": m.role, "text": m.text, "at": _iso(m.created_at)} for m in msgs],
        "timeline": [{"id": e.id, "type": e.type, "detail": e.detail, "at": _iso(e.created_at)} for e in events],
        "tms_writes": [{"id": w.id, "action": w.action, "payload": w.payload, "status": w.status,
                        "attempts": w.attempts, "last_error": w.last_error, "key": w.idempotency_key[:12],
                        "created_at": _iso(w.created_at), "done_at": _iso(w.done_at)} for w in writes],
    }


# ---- takeover ------------------------------------------------------------------
class OpsText(BaseModel):
    text: str = Field(min_length=1, max_length=2000)


@router.post("/conversations/{conversation_id}/takeover")
def takeover(conversation_id: str, db: Session = Depends(get_db), user: str = Depends(require_user)) -> dict[str, str]:
    conv = _get_conv(db, conversation_id)
    svc.takeover(db, conv, user)
    return {"mode": conv.mode}


@router.post("/conversations/{conversation_id}/handback")
def handback(conversation_id: str, db: Session = Depends(get_db), user: str = Depends(require_user)) -> dict[str, str]:
    conv = _get_conv(db, conversation_id)
    svc.handback(db, conv, user)
    return {"mode": conv.mode}


@router.post("/conversations/{conversation_id}/messages")
def ops_message(conversation_id: str, body: OpsText, db: Session = Depends(get_db), user: str = Depends(require_user),
                deps: Deps = Depends(get_deps)) -> dict[str, bool]:
    conv = _get_conv(db, conversation_id)
    if conv.mode != "human":
        raise HTTPException(409, "take over the conversation before replying")
    if not svc.ops_send(db, conv, body.text, user, now_ist(), deps.settings):
        raise HTTPException(409, "customer has opted out; message not sent")
    return {"sent": True}


@router.post("/conversations/{conversation_id}/resolve-attention")
def resolve_attention(conversation_id: str, db: Session = Depends(get_db), user: str = Depends(require_user)) -> dict[str, bool]:
    svc.resolve_attention(db, _get_conv(db, conversation_id), user)
    return {"ok": True}


# ---- metrics ------------------------------------------------------------------
@router.get("/metrics")
def metrics(brand: str | None = None, hours: int | None = None, db: Session = Depends(get_db)) -> dict[str, Any]:
    return compute_metrics(db, brand, hours)


# ---- brand settings -------------------------------------------------------------
class BrandIn(BaseModel):
    """A brand's overrides. null (or leaving a field out) means "use the default"."""

    tone: Tone | None = None
    allowed_actions: list[Action] | None = Field(default=None, min_length=1)
    languages: list[Lang] | None = Field(default=None, min_length=1)


def _brand_view(row: BrandSetting) -> dict[str, Any]:
    return {"brand": row.brand, "tone": row.tone, "allowed_actions": row.allowed_actions, "languages": row.languages,
            "effective": vars(merge(row)), "updated_by": row.updated_by, "updated_at": _iso(row.updated_at)}


@router.get("/brands")
def list_brands(db: Session = Depends(get_db)) -> dict[str, Any]:
    rows = db.scalars(select(BrandSetting).order_by(BrandSetting.brand)).all()
    configured = {r.brand for r in rows}
    seen = sorted(b for b in db.scalars(select(Shipment.brand).distinct()) if b and b not in configured)
    return {"defaults": vars(DEFAULT), "options": {"tones": TONES, "actions": ALL_ACTIONS, "languages": ALL_LANGS},
            "brands": [_brand_view(r) for r in rows], "unconfigured": seen}


@router.put("/brands/{brand:path}")
def save_brand(brand: str, body: BrandIn, db: Session = Depends(get_db),
               user: str = Depends(require_user)) -> dict[str, Any]:
    name = brand.strip()
    if not 0 < len(name) <= 100:
        raise HTTPException(422, "brand name must be 1-100 characters")
    row = db.scalar(select(BrandSetting).where(BrandSetting.brand == name)) or BrandSetting(brand=name)
    row.tone = body.tone
    # dict.fromkeys drops duplicates and keeps the order
    row.allowed_actions = list(dict.fromkeys(body.allowed_actions)) if body.allowed_actions else None
    row.languages = list(dict.fromkeys(body.languages)) if body.languages else None
    row.updated_by = user
    db.add(row)
    db.commit()
    return _brand_view(row)


@router.delete("/brands/{brand:path}")
def reset_brand(brand: str, db: Session = Depends(get_db)) -> dict[str, bool]:
    """Remove a brand's overrides: it goes back to the defaults."""
    row = db.scalar(select(BrandSetting).where(BrandSetting.brand == brand.strip()))
    if row is None:
        raise HTTPException(404, "brand has no settings")
    db.delete(row)
    db.commit()
    return {"ok": True}


# ---- test tools: simulate an NDR, manage sandbox tenants --------------------------
class Simulate(BaseModel):
    reason_code: str = Field(pattern="^(" + "|".join(REASONS) + ")$")
    language: str = Field(default="en", pattern="^(en|hi|ta)$")
    customer_name: str = Field(default="Test Customer", max_length=60)


@router.post("/simulate")
def simulate(body: Simulate, db: Session = Depends(get_db), deps: Deps = Depends(get_deps)) -> dict[str, str]:
    """Create a fresh NDR in the TMS sandbox and start a conversation for it."""
    key = deps.settings.tms_api_key
    if not key:
        raise HTTPException(400, "TMS_API_KEY is not configured on the server")
    try:
        ndr = deps.tms.create_sandbox_ndr(key, body.reason_code, body.language, body.customer_name)
    except TmsError as e:
        raise HTTPException(502, f"TMS error: {e}") from e
    tenant = svc.get_or_create_tenant(db, key, "default", poll_enabled=True)
    shipment, _ = svc.upsert_shipment(db, tenant, svc.sandbox_ndr(db, ndr, deps.settings))
    db.commit()
    conv, _ = svc.start_conversation(db, shipment, now_ist(), deps.settings, deps.phraser)
    return {"conversation_id": conv.id, "awb": shipment.awb}

