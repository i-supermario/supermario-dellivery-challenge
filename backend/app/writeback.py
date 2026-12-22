"""TMS write-back through an outbox.

1. `enqueue` stores the write in the same DB transaction as the outcome. The idempotency key is
   sha256(tenant, NDR, action) and unique in the table, so the same outcome can never be queued twice.
2. `dispatch` sends it with that key as the Idempotency-Key header. A retry after a lost response reuses
   the key, so the TMS keeps exactly one write.
3. If retries run out, we read the shipment back from the TMS: if the write is visible there, it succeeded.
4. Anything still pending is retried later by the worker (`dispatch_due`).
"""

import hashlib
from datetime import timedelta
from typing import Any

import structlog
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import Conversation, Event, Shipment, TmsWrite, utcnow
from app.tms import TmsClient, TmsError, TmsRejectedError, TmsRetryableError

log = structlog.get_logger()

INLINE_LEASE = timedelta(seconds=120)  # keeps the worker away while the request thread is dispatching
MAX_TOTAL_ATTEMPTS = 8  # across inline + worker retries (each "attempt" is one client call with its own retries)


def idempotency_key(tenant_id: int, ndr_id: str, action: str) -> str:
    return hashlib.sha256(f"dellivery:{tenant_id}:{ndr_id}:{action}".encode()).hexdigest()


def add_event(db: Session, shipment_id: int, type_: str, detail: dict[str, Any] | None = None,
              conversation_id: str | None = None) -> None:
    db.add(Event(shipment_id=shipment_id, conversation_id=conversation_id, type=type_, detail=detail or {}))


def enqueue(db: Session, shipment: Shipment, action: str, payload: dict[str, Any],
            conversation_id: str | None = None) -> TmsWrite:
    """Queue a write (caller commits). Returns the existing row if this outcome was already queued."""
    key = idempotency_key(shipment.tenant_id, shipment.ndr_id, action)
    existing = db.scalar(select(TmsWrite).where(TmsWrite.idempotency_key == key))
    if existing:
        add_event(db, shipment.id, "tms_write_duplicate_ignored", {"action": action, "key": key[:12]}, conversation_id)
        return existing
    write = TmsWrite(shipment_id=shipment.id, conversation_id=conversation_id, idempotency_key=key, action=action,
                     payload=payload, status="pending", next_attempt_at=utcnow() + INLINE_LEASE)
    db.add(write)
    add_event(db, shipment.id, "tms_write_queued", {"action": action, "payload": payload, "key": key[:12]},
              conversation_id)
    return write


def _visible_in_tms(tms: TmsClient, api_key: str, awb: str, action: str, payload: dict[str, Any]) -> bool:
    """Read the shipment back and check whether this write already took effect."""
    try:
        s = tms.get_shipment(api_key, awb)
    except TmsError:
        return False
    if action == "reattempt":
        na = s.get("next_attempt") or {}
        return na.get("date") == payload["date"] and na.get("slot") == payload["slot"]
    if action == "address":
        addr = s.get("address") or {}
        return addr.get("pincode") == payload["pincode"] and addr.get("line1") == payload["line1"]
    if action == "prepaid":
        return str(s.get("payment_mode", "")).upper().startswith("PREPAID")
    if action == "rto":
        return s.get("status") == "RTO_CONFIRMED"
    if action == "opt_out":
        return bool(s.get("opted_out"))
    return False


def dispatch(db: Session, write: TmsWrite, tms: TmsClient) -> str:
    """Send one queued write. Returns the new status: done | pending | failed. Commits."""
    if write.status != "pending":
        return write.status
    shipment = write.shipment
    api_key = shipment.tenant.api_key
    write.attempts += 1
    try:
        resp = tms.write(api_key, shipment.awb, write.action, write.payload, write.idempotency_key)
        _mark_done(db, write, resp, "tms_write_ok")
    except TmsRejectedError as e:
        if _visible_in_tms(tms, api_key, shipment.awb, write.action, write.payload):
            _mark_done(db, write, {"verified": True}, "tms_write_ok_verified")
        else:
            write.status, write.last_error = "failed", f"{e.status} {e.code}: {e}"
            add_event(db, shipment.id, "tms_write_failed",
                      {"action": write.action, "status": e.status, "code": e.code, "error": str(e)}, write.conversation_id)
            _flag(db, write, f"TMS rejected {write.action}: {e.code or e.status}")
    except TmsRetryableError as e:
        if _visible_in_tms(tms, api_key, shipment.awb, write.action, write.payload):
            _mark_done(db, write, {"verified": True}, "tms_write_ok_verified")
        elif write.attempts >= MAX_TOTAL_ATTEMPTS:
            write.status, write.last_error = "failed", str(e)
            add_event(db, shipment.id, "tms_write_failed", {"action": write.action, "error": str(e)}, write.conversation_id)
            _flag(db, write, f"TMS unavailable for {write.action}")
        else:
            write.last_error = str(e)
            write.next_attempt_at = utcnow() + timedelta(seconds=min(600, 30 * 2 ** (write.attempts - 1)))
            add_event(db, shipment.id, "tms_write_retry_scheduled",
                      {"action": write.action, "attempt": write.attempts, "error": str(e)}, write.conversation_id)
    db.commit()
    log.info("tms_write_dispatched", action=write.action, status=write.status, attempts=write.attempts)
    return write.status


def _mark_done(db: Session, write: TmsWrite, resp: dict[str, Any], event: str) -> None:
    write.status, write.done_at, write.response, write.last_error = "done", utcnow(), resp, None
    add_event(db, write.shipment_id, event,
              {"action": write.action, "tms_status": resp.get("status"), "key": write.idempotency_key[:12]},
              write.conversation_id)


def _flag(db: Session, write: TmsWrite, reason: str) -> None:
    if write.conversation_id:
        conv = db.get(Conversation, write.conversation_id)
        if conv:
            conv.needs_attention, conv.attention_reason = True, reason


def claim_due_writes(db: Session, limit: int = 20) -> list[TmsWrite]:
    """Claim pending writes whose retry time has come, so no other worker picks them up meanwhile."""
    q = (select(TmsWrite).where(TmsWrite.status == "pending", TmsWrite.next_attempt_at <= utcnow())
         .order_by(TmsWrite.next_attempt_at).limit(limit))
    if db.bind is not None and db.bind.dialect.name == "postgresql":
        q = q.with_for_update(skip_locked=True)
    writes = list(db.scalars(q))
    for w in writes:
        w.next_attempt_at = utcnow() + INLINE_LEASE
    db.commit()
    return writes
