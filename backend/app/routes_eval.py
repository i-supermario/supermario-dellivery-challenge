"""Test hooks used by the automated graders. Paths and fields are fixed by the brief; enabled by EVAL_HOOKS_ENABLED."""

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.config import now_ist
from app.conversations import (
    Deps,
    get_or_create_tenant,
    handle_customer_message,
    start_conversation,
    upsert_shipment,
)
from app.db import get_db
from app.deps import get_deps
from app.tms import TmsRejectedError, TmsRetryableError

router = APIRouter(prefix="/api/eval", tags=["eval"])


class StartRequest(BaseModel):
    awb: str = Field(min_length=1, max_length=64)
    tms_api_key: str = Field(min_length=1, max_length=200)


class MessageOut(BaseModel):
    text: str


class StartResponse(BaseModel):
    conversation_id: str
    messages: list[MessageOut]


class CustomerMessage(BaseModel):
    text: str = Field(max_length=4000)


class RepliesResponse(BaseModel):
    messages: list[MessageOut]


@router.post("/conversations", response_model=StartResponse)
def start(req: StartRequest, db: Session = Depends(get_db), deps: Deps = Depends(get_deps)) -> StartResponse:
    tenant = get_or_create_tenant(db, req.tms_api_key.strip(), name="eval")
    try:
        ndr = deps.tms.get_ndr_by_awb(tenant.api_key, req.awb.strip())
    except TmsRejectedError as e:
        status = e.status if e.status in (401, 403, 404) else 502
        raise HTTPException(status, f"TMS rejected the request: {e}") from e
    except TmsRetryableError as e:
        raise HTTPException(503, "TMS is unavailable, try again") from e
    if not ndr:
        raise HTTPException(404, f"No NDR found for AWB {req.awb}")
    shipment, _ = upsert_shipment(db, tenant, ndr)
    db.commit()
    conv, messages = start_conversation(db, shipment, now_ist(), deps.settings, deps.phraser)
    return StartResponse(conversation_id=conv.id, messages=[MessageOut(text=m) for m in messages])


@router.post("/conversations/{conversation_id}/messages", response_model=RepliesResponse)
def send_message(conversation_id: str, req: CustomerMessage, db: Session = Depends(get_db),
                 deps: Deps = Depends(get_deps)) -> RepliesResponse:
    try:
        replies = handle_customer_message(db, conversation_id, req.text, now_ist(), deps)
    except KeyError as e:
        raise HTTPException(404, "conversation not found") from e
    return RepliesResponse(messages=[MessageOut(text=r) for r in replies])
