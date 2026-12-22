"""Customer-facing chat (the WhatsApp-style page). A conversation is addressed by its unguessable UUID."""

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import now_ist
from app.conversations import Deps, handle_customer_message
from app.db import Conversation, Message, from_db_time, get_db
from app.deps import get_deps

router = APIRouter(prefix="/api/chat", tags=["chat"])


class ChatMessage(BaseModel):
    id: int
    role: str
    text: str
    at: str


class ChatView(BaseModel):
    conversation_id: str
    brand: str
    awb: str
    messages: list[ChatMessage]


class CustomerText(BaseModel):
    text: str = Field(min_length=1, max_length=2000)


@router.get("/{conversation_id}", response_model=ChatView)
def view(conversation_id: str, after: int = 0, db: Session = Depends(get_db)) -> ChatView:
    conv = db.get(Conversation, conversation_id)
    if conv is None:
        raise HTTPException(404, "conversation not found")
    msgs = db.scalars(select(Message).where(Message.conversation_id == conv.id, Message.id > after)
                      .order_by(Message.id)).all()
    return ChatView(conversation_id=conv.id, brand=conv.shipment.brand, awb=conv.shipment.awb,
                    messages=[ChatMessage(id=m.id, role=m.role, text=m.text,
                                          at=from_db_time(m.created_at).isoformat()) for m in msgs])  # type: ignore[union-attr]


@router.post("/{conversation_id}/messages")
def send(conversation_id: str, body: CustomerText, db: Session = Depends(get_db),
         deps: Deps = Depends(get_deps)) -> dict[str, list[dict[str, str]]]:
    try:
        replies = handle_customer_message(db, conversation_id, body.text, now_ist(), deps)
    except KeyError as e:
        raise HTTPException(404, "conversation not found") from e
    return {"messages": [{"text": r} for r in replies]}
