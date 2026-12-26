"""Conversation service: the glue between the database, the agent, the LLM and the TMS.

One customer message goes: guards -> mask PII -> extract (LLM or rules) -> agent.decide -> (queue + send TMS
write) -> replies from templates, reworded by the LLM and checked when REPLY_MODE=llm (phrasing.py). Everything is
recorded in messages + the shipment timeline.
"""

import uuid
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Any

import structlog
from sqlalchemy import select
from sqlalchemy.orm import Session, object_session

from app import agent
from app.agent import Context, Reply
from app.brands import BrandConfig, demo_brand, get_brand_config
from app.config import Settings
from app.db import Conversation, Message, Shipment, Tenant, TmsWrite, to_db_time
from app.llm import ExtractContext, LLMProvider
from app.nlu import (
    Extraction,
    detect_language,
    is_abuse,
    is_discount_request,
    is_opt_out,
    looks_like_address,
)
from app.phrasing import Facts, Phraser, phrase
from app.privacy import mask
from app.templates import SLOT_NAMES, format_date, render
from app.tms import TmsClient, TmsError
from app.writeback import add_event, dispatch, enqueue

log = structlog.get_logger()


@dataclass
class Deps:
    """What the service needs from the outside world (swapped for fakes in tests and evals)."""

    tms: TmsClient
    llm: LLMProvider
    settings: Settings
    phraser: Phraser | None = None  # None: template text only


# ---------------------------------------------------------------------------
# Rendering
# ---------------------------------------------------------------------------
def render_reply(reply: Reply, lang: str) -> str:
    values: dict[str, Any] = {}
    for k, v in reply.values.items():
        if isinstance(v, Reply):
            values[k] = render_reply(v, lang)
        elif isinstance(v, date):
            values[k] = format_date(v, lang)
        elif isinstance(v, list) and v and isinstance(v[0], date):
            values[k] = " / ".join(format_date(d, lang) for d in v)
        elif k == "slot" and isinstance(v, str):
            values[k] = SLOT_NAMES[lang].get(v, v)
        else:
            values[k] = v
    return render(reply.key, lang, **values)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def customer_opted_out(db: Session, shipment: Shipment, settings: Settings) -> bool:
    if shipment.opted_out:
        return True
    if settings.opt_out_scope != "phone" or not shipment.customer_phone:
        return False
    return db.scalar(select(Shipment.id).where(Shipment.customer_phone == shipment.customer_phone,
                                               Shipment.opted_out.is_(True)).limit(1)) is not None


def send(db: Session, conv: Conversation, text: str, now: datetime, settings: Settings, role: str = "agent",
         key: str | None = None) -> bool:
    """The only way a message reaches a customer. Refuses opted-out customers, always.
    key = the template the message came from, kept on the timeline so evals and metrics can read
    LLM-worded replies by meaning, not by text."""
    if customer_opted_out(db, conv.shipment, settings):
        add_event(db, conv.shipment_id, "send_blocked_opted_out", {"role": role}, conv.id)
        return False
    db.add(Message(conversation_id=conv.id, role=role, text=text, created_at=to_db_time(now)))
    conv.last_agent_at = to_db_time(now)
    add_event(db, conv.shipment_id, "msg_out", {"role": role, **({"key": key} if key else {})}, conv.id)
    return True


def _brand(s: Shipment) -> BrandConfig:
    return get_brand_config(object_session(s), s.brand)


def _ctx(s: Shipment, now: datetime, check_pincode: Callable[[str], str] | None = None) -> Context:
    ctx = Context(s.reason_code, _brand(s), now, s.city, s.cod_amount)
    if check_pincode:
        ctx.check_pincode = check_pincode
    return ctx


def _context(db: Session, conv: Conversation, deps: Deps, now: datetime) -> Context:
    s = conv.shipment
    api_key = s.tenant.api_key

    def check_pincode(pin: str) -> str:
        try:
            r = deps.tms.check_pincode(api_key, pin)
        except TmsError as e:
            log.warning("pincode_check_failed", error=str(e))
            add_event(db, s.id, "pincode_check_failed", {"pincode": pin}, conv.id)
            return "unknown"  # the TMS validates again on write
        result = "ok" if r.get("serviceable") else ("invalid" if not r.get("valid") else "unserviceable")
        add_event(db, s.id, "pincode_checked", {"pincode": pin, "result": result}, conv.id)
        return result

    return _ctx(s, now, check_pincode)


def _lang(conv: Conversation) -> str:
    return _brand(conv.shipment).reply_language(conv.language)


def _set_state(db: Session, conv: Conversation, new_state: str) -> None:
    if conv.state != new_state:
        add_event(db, conv.shipment_id, "state_changed", {"from": conv.state, "to": new_state}, conv.id)
        conv.state = new_state


def _word(db: Session, conv: Conversation, key: str, reference: str, lang: str, customer_text: str | None,
          phraser: Phraser | None, settings: Settings, keep: tuple[str, ...] = (),
          earlier: Sequence[str] = (), today: date | None = None) -> str:
    """The reply to send: the template, or the LLM's checked rewording of it (phrasing.py)."""
    s = conv.shipment
    if phraser is None:
        return reference
    facts = Facts(s.brand, s.cod_amount, s.reason_code, settings.ops_contact, today)
    text, usage, detail = phrase(phraser, key, reference, lang, customer_text, _brand(s).tone, facts,
                                 private=(s.customer_name or "").split(), keep=keep, earlier=earlier)
    if usage:
        conv.llm_tokens_in += usage.tokens_in
        conv.llm_tokens_out += usage.tokens_out
        conv.llm_cost_inr += usage.cost_inr
    add_event(db, s.id, "reply_worded", detail, conv.id)
    return text


# ---------------------------------------------------------------------------
# Ingest + start
# ---------------------------------------------------------------------------
def get_or_create_tenant(db: Session, api_key: str, name: str = "tenant", poll_enabled: bool = False) -> Tenant:
    tenant = db.scalar(select(Tenant).where(Tenant.api_key == api_key))
    if tenant is None:
        tenant = Tenant(name=name, api_key=api_key, poll_enabled=poll_enabled)
        db.add(tenant)
        db.flush()
    return tenant


def sandbox_ndr(db: Session, ndr: dict[str, Any], settings: Settings) -> dict[str, Any]:
    """Apply SANDBOX_RANDOM_BRANDS to an NDR from the sandbox feed (poll or simulate, not the eval hook)."""
    brand = demo_brand(db, ndr["awb"]) if settings.sandbox_random_brands else None
    return {**ndr, "brand": brand} if brand else ndr


def upsert_shipment(db: Session, tenant: Tenant, ndr: dict[str, Any]) -> tuple[Shipment, bool]:
    shipment = db.scalar(select(Shipment).where(Shipment.tenant_id == tenant.id, Shipment.ndr_id == ndr["ndr_id"]))
    if shipment:
        return shipment, False
    customer = ndr.get("customer") or {}
    address = ndr.get("address") or {}
    shipment = Shipment(
        tenant_id=tenant.id, ndr_id=ndr["ndr_id"], awb=ndr["awb"], brand=ndr.get("brand", ""),
        reason_code=ndr.get("reason_code", "CUSTOMER_NOT_REACHABLE"), city=address.get("city", ""),
        cod_amount=float(ndr.get("cod_amount") or 0), customer_name=customer.get("name", ""),
        customer_phone=customer.get("phone", ""), preferred_language=customer.get("preferred_language"), raw=ndr,
    )
    db.add(shipment)
    db.flush()
    add_event(db, shipment.id, "ndr_received", {"reason_code": shipment.reason_code, "attempt_no": ndr.get("attempt_no"),
                                                 "courier_remark": ndr.get("courier_remark")})
    return shipment, True


def latest_conversation(db: Session, shipment: Shipment) -> Conversation | None:
    return db.scalar(select(Conversation).where(Conversation.shipment_id == shipment.id)
                     .order_by(Conversation.created_at.desc()).limit(1))


def start_conversation(db: Session, shipment: Shipment, now: datetime, settings: Settings,
                       phraser: Phraser | None = None) -> tuple[Conversation, list[str]]:
    """Open (or return the open) conversation for an NDR and send the opening message."""
    existing = latest_conversation(db, shipment)
    if existing and existing.state in (*agent.ACTIVE_STATES, agent.HANDOFF, agent.OPTED_OUT):
        msgs = db.scalars(select(Message.text).where(Message.conversation_id == existing.id, Message.role != "customer")
                          .order_by(Message.id)).all()
        return existing, list(msgs)
    lang = shipment.preferred_language if shipment.preferred_language in ("en", "hi", "ta") else "en"
    conv = Conversation(id=str(uuid.uuid4()), shipment=shipment, shipment_id=shipment.id, state=agent.COLLECTING,
                        language=lang, pending={}, created_at=to_db_time(now))
    db.add(conv)
    db.flush()
    add_event(db, shipment.id, "conversation_started", {"language": lang}, conv.id)
    if customer_opted_out(db, shipment, settings):
        conv.state = agent.OPTED_OUT
        add_event(db, shipment.id, "skipped_opted_out", {}, conv.id)
        db.commit()
        return conv, []
    brand = _brand(shipment)
    lang = brand.reply_language(lang)
    first_name = (shipment.customer_name or "").split(" ")[0] or "there"
    greeting = render(f"greet_{brand.tone}", lang, name=first_name, brand=shipment.brand)
    question = render_reply(agent.opening_question(_ctx(shipment, now)), lang)
    text = _word(db, conv, "opener", f"{greeting} {question}", lang, "", phraser, settings, keep=(shipment.brand,),
                 today=now.date())
    send(db, conv, text, now, settings, key="opener")
    db.commit()
    return conv, [text]


# ---------------------------------------------------------------------------
# Customer message
# ---------------------------------------------------------------------------
def _guard_extraction(text: str, lang: str) -> Extraction | None:
    if is_opt_out(text):
        return Extraction(intent="opt_out", language=lang)  # type: ignore[arg-type]
    if is_abuse(text):
        return Extraction(intent="abuse", language=lang)  # type: ignore[arg-type]
    if is_discount_request(text):
        return Extraction(intent="discount_request", language=lang)  # type: ignore[arg-type]
    return None


def handle_customer_message(db: Session, conv_id: str, text: str, now: datetime, deps: Deps) -> list[str]:
    """Process one customer message to completion (including any TMS write). Returns the agent's replies."""
    conv = db.get(Conversation, conv_id, with_for_update=True)
    if conv is None:
        raise KeyError(conv_id)
    text = (text or "").strip()[:2000]
    shipment = conv.shipment
    db.add(Message(conversation_id=conv.id, role="customer", text=text, created_at=to_db_time(now)))
    conv.last_customer_at = to_db_time(now)
    add_event(db, shipment.id, "msg_in", {"chars": len(text)}, conv.id)

    if customer_opted_out(db, shipment, deps.settings) and not is_opt_out(text):
        _set_state(db, conv, agent.OPTED_OUT)
        db.commit()
        return []
    if conv.mode == "human" and not is_opt_out(text):  # STOP must work even while ops have the chat
        conv.needs_attention, conv.attention_reason = True, "new customer message (human mode)"
        db.commit()
        return []
    if not text:
        db.commit()
        return []

    ctx = _context(db, conv, deps, now)
    extraction = _guard_extraction(text, detect_language(text, conv.language))
    if extraction is None:
        last_agent = db.scalar(select(Message.text).where(Message.conversation_id == conv.id, Message.role != "customer")
                               .order_by(Message.id.desc()).limit(1)) or ""
        if (conv.pending or {}).get("action") == "address":
            last_agent = ""  # the read-back holds the street and pincode: no addresses in third-party AI logs
        names = [shipment.customer_name] if shipment.customer_name else []
        extraction, usage = deps.llm.extract(ExtractContext(
            text=mask(text, names), reason_code=shipment.reason_code, state=conv.state,
            pending_action=(conv.pending or {}).get("action"), today=now.date(),
            last_agent_message=mask(last_agent, names), current_language=conv.language,
            awaiting=(conv.pending or {}).get("awaiting"),
        ))
        conv.llm_tokens_in += usage.tokens_in
        conv.llm_tokens_out += usage.tokens_out
        conv.llm_cost_inr += usage.cost_inr
        add_event(db, shipment.id, "understood",
                  {"intent": extraction.intent, "provider": usage.provider, "fallback": usage.fallback}, conv.id)
        llm_read_it = usage.provider not in ("rules", "guard") and not usage.fallback
        # An address or "ok" (no language signal) keeps the current language; see detect_language for the LLM's part.
        conv.language = detect_language(text, conv.language, extraction.language if llm_read_it else None)
    else:
        add_event(db, shipment.id, "understood", {"intent": extraction.intent, "provider": "guard"}, conv.id)
        conv.language = detect_language(text, conv.language)
    lang = _lang(conv)

    prev_action = (conv.pending or {}).get("action")
    step = agent.decide(conv.state, conv.pending or {}, conv.unclear_count, extraction, text, ctx)
    conv.pending = step.pending
    conv.unclear_count = step.unclear_count
    if step.attention:
        conv.needs_attention, conv.attention_reason = True, step.attention
    if step.state == agent.HANDOFF and conv.state != agent.HANDOFF:
        add_event(db, shipment.id, "handoff", {"reason": step.attention}, conv.id)
    _set_state(db, conv, step.state)

    # No addresses in third-party AI logs: address turns are never reworded.
    address_turn = "address" in (prev_action, step.pending.get("action")) or looks_like_address(text)
    customer_text = None if address_turn else mask(text, [shipment.customer_name] if shipment.customer_name else [])
    earlier = _agent_messages(db, conv)
    replies = [(r.key, _word(db, conv, r.key, render_reply(r, lang), lang, customer_text, deps.phraser, deps.settings,
                             earlier=earlier, today=now.date())) for r in step.replies]
    if step.action:
        replies = _perform_action(db, conv, step, replies, lang, now, deps, customer_text, earlier)

    sent = [text for key, text in replies if send(db, conv, text, now, deps.settings, key=key)]
    if step.action and step.action[0] == "opt_out":
        shipment.opted_out = True  # after the single confirmation message
    db.commit()
    return sent


def _agent_messages(db: Session, conv: Conversation) -> list[str]:
    return list(reversed(db.scalars(select(Message.text).where(Message.conversation_id == conv.id,
                                                               Message.role != "customer")
                                    .order_by(Message.id.desc()).limit(3)).all()))


def _perform_action(db: Session, conv: Conversation, step: agent.Step, replies: list[tuple[str, str]], lang: str,
                    now: datetime, deps: Deps, customer_text: str | None = None,
                    earlier: Sequence[str] = ()) -> list[tuple[str, str]]:
    """(template key, text) replies after the action: the done message, or pending / failed."""
    assert step.action
    action, payload = step.action
    shipment = conv.shipment
    if action != "opt_out":
        conv.outcome = {"action": action, "payload": payload}
        conv.resolved_at = to_db_time(now)
        add_event(db, shipment.id, "outcome_confirmed", {"action": action, "payload": payload}, conv.id)
    else:
        add_event(db, shipment.id, "opt_out", {}, conv.id)
    write = enqueue(db, shipment, action, payload, conv.id)
    db.commit()  # outcome + queued write are durable before we call the TMS
    status = dispatch(db, write, deps.tms) if write.status == "pending" else write.status
    if action == "opt_out":
        return replies
    if status == "done":
        done = agent.done_reply(action, payload)
        return [(done.key, _word(db, conv, done.key, render_reply(done, lang), lang, customer_text, deps.phraser,
                                 deps.settings, earlier=earlier, today=now.date()))]
    if status == "pending":
        return [("write_pending", render_reply(Reply("write_pending"), lang))]
    _set_state(db, conv, agent.HANDOFF)
    return [("write_failed", render_reply(Reply("write_failed", {"ops": deps.settings.ops_contact}), lang))]


# ---------------------------------------------------------------------------
# Ops actions
# ---------------------------------------------------------------------------
def takeover(db: Session, conv: Conversation, user: str) -> None:
    conv.mode = "human"
    add_event(db, conv.shipment_id, "takeover", {"by": user}, conv.id)
    db.commit()


def handback(db: Session, conv: Conversation, user: str) -> None:
    conv.mode = "agent"
    conv.needs_attention, conv.attention_reason = False, None
    if conv.state == agent.HANDOFF:
        conv.state = agent.COLLECTING
    add_event(db, conv.shipment_id, "handback", {"by": user}, conv.id)
    db.commit()


def ops_send(db: Session, conv: Conversation, text: str, user: str, now: datetime, settings: Settings) -> bool:
    ok = send(db, conv, text.strip()[:2000], now, settings, role="ops")
    if ok:
        add_event(db, conv.shipment_id, "ops_message", {"by": user}, conv.id)
    db.commit()
    return ok


def resolve_attention(db: Session, conv: Conversation, user: str) -> None:
    conv.needs_attention, conv.attention_reason = False, None
    add_event(db, conv.shipment_id, "attention_cleared", {"by": user}, conv.id)
    db.commit()


# ---------------------------------------------------------------------------
# Background jobs
# ---------------------------------------------------------------------------
def run_reminders(db: Session, now: datetime, settings: Settings, phraser: Phraser | None = None) -> dict[str, int]:
    """One reminder after silence, then hand off to the ops desk. Never messages opted-out customers."""
    remind_before = to_db_time(now - timedelta(minutes=settings.reminder_after_min))
    handoff_before = to_db_time(now - timedelta(minutes=settings.handoff_after_min))
    counts = {"reminded": 0, "handed_off": 0}
    candidates = db.scalars(select(Conversation).where(Conversation.state.in_(agent.ACTIVE_STATES),
                                                       Conversation.mode == "agent").limit(500)).all()
    for conv in candidates:
        if conv.last_agent_at is None:
            continue
        if conv.last_customer_at and conv.last_customer_at >= conv.last_agent_at:
            continue  # customer spoke last: their turn is being handled, not silence
        if conv.reminder_sent_at is None and conv.last_agent_at <= remind_before:
            question = agent.current_question(conv.state, conv.pending or {}, _ctx(conv.shipment, now))
            text = render_reply(Reply("reminder", {"brand": conv.shipment.brand, "question": question}), _lang(conv))
            text = _word(db, conv, "reminder", text, _lang(conv), "", phraser, settings, keep=(conv.shipment.brand,),
                         earlier=_agent_messages(db, conv), today=now.date())
            if send(db, conv, text, now, settings, key="reminder"):
                conv.reminder_sent_at = to_db_time(now)
                add_event(db, conv.shipment_id, "reminder_sent", {}, conv.id)
                counts["reminded"] += 1
        elif conv.reminder_sent_at is not None and conv.reminder_sent_at <= handoff_before:
            _set_state(db, conv, agent.HANDOFF)
            conv.needs_attention, conv.attention_reason = True, "no reply after reminder"
            add_event(db, conv.shipment_id, "handoff", {"reason": "no reply after reminder"}, conv.id)
            counts["handed_off"] += 1
    db.commit()
    return counts


def notify_write_result(db: Session, write: TmsWrite, now: datetime, settings: Settings) -> None:
    """After a write that was retried in the background finishes, tell the customer."""
    if not write.conversation_id or write.action == "opt_out":
        return
    conv = db.get(Conversation, write.conversation_id)
    if conv is None:
        return
    lang = _lang(conv)
    if write.status == "done":
        done = agent.done_reply(write.action, write.payload)
        send(db, conv, render_reply(done, lang), now, settings, key=done.key)
    elif write.status == "failed":
        _set_state(db, conv, agent.HANDOFF)
        send(db, conv, render_reply(Reply("write_failed", {"ops": settings.ops_contact}), lang), now, settings,
             key="write_failed")
    db.commit()

