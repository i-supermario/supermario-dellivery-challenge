from sqlalchemy import select

from app import conversations as svc
from app.db import Conversation, TmsWrite
from app.writeback import dispatch, enqueue
from tests.conftest import MONDAY_10AM, make_ndr


def _shipment(db, fake_tms, deps, awb="AWB1", reason="CUSTOMER_NOT_REACHABLE"):
    ndr = make_ndr(awb=awb, reason=reason)
    fake_tms.add_ndr(ndr)
    tenant = svc.get_or_create_tenant(db, "key-1")
    shipment, _ = svc.upsert_shipment(db, tenant, ndr)
    db.commit()
    return shipment


def test_lost_response_still_writes_exactly_once(db, fake_tms, deps):
    """The TMS applies the write but the response is lost; our retry reuses the key and is deduplicated."""
    shipment = _shipment(db, fake_tms, deps)
    fake_tms.force_lost_once.add("reattempt")
    write = enqueue(db, shipment, "reattempt", {"date": "2026-12-22", "slot": "evening", "note": "t"})
    db.commit()
    assert dispatch(db, write, deps.tms) == "done"
    assert len(fake_tms.writes_for("AWB1", "reattempt")) == 1
    assert fake_tms.requests["POST shipments"] == 2  # original + retry


def test_same_outcome_is_never_queued_twice(db, fake_tms, deps):
    shipment = _shipment(db, fake_tms, deps)
    w1 = enqueue(db, shipment, "rto", {"reason": "x"})
    db.commit()
    w2 = enqueue(db, shipment, "rto", {"reason": "x"})
    db.commit()
    assert w1.id == w2.id
    assert len(db.scalars(select(TmsWrite)).all()) == 1


def test_rejected_write_fails_and_flags_ops(db, fake_tms, deps):
    shipment = _shipment(db, fake_tms, deps)
    conv, _ = svc.start_conversation(db, shipment, MONDAY_10AM, deps.settings)
    write = enqueue(db, shipment, "reattempt", {"date": "2027-01-30", "slot": "morning", "note": "t"}, conv.id)
    db.commit()
    assert dispatch(db, write, deps.tms) == "failed"
    db.refresh(conv)
    assert conv.needs_attention and "reattempt" in (conv.attention_reason or "")
    assert fake_tms.writes_for("AWB1") == []


def test_tms_down_keeps_write_pending_for_worker(db, fake_tms, deps):
    shipment = _shipment(db, fake_tms, deps)
    fake_tms.flaky, fake_tms.p_500, fake_tms.p_429, fake_tms.p_lost = True, 1.0, 0.0, 0.0
    write = enqueue(db, shipment, "rto", {"reason": "x"})
    db.commit()
    assert dispatch(db, write, deps.tms) == "pending"
    assert write.attempts == 1 and write.last_error
    fake_tms.flaky = False  # TMS recovers: the worker's retry succeeds
    assert dispatch(db, write, deps.tms) == "done"
    assert len(fake_tms.writes_for("AWB1", "rto")) == 1


def test_conversation_write_is_queued_in_db_before_tms_call(db, fake_tms, deps):
    shipment = _shipment(db, fake_tms, deps, reason="COD_NOT_READY")
    conv, _ = svc.start_conversation(db, shipment, MONDAY_10AM, deps.settings)
    svc.handle_customer_message(db, conv.id, "Can I pay online?", MONDAY_10AM, deps)
    replies = svc.handle_customer_message(db, conv.id, "yes", MONDAY_10AM, deps)
    assert "online payment" in replies[0]
    conv = db.get(Conversation, conv.id)
    assert conv.state == "RESOLVED" and conv.outcome["action"] == "prepaid"
    w = db.scalar(select(TmsWrite))
    assert w.status == "done" and len(w.idempotency_key) == 64
