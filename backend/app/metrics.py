"""Numbers for the ops console.

contacted   conversations where the agent sent at least one message
engaged     the customer replied at least once
resolved    an outcome was confirmed by the customer (re-attempt, address, prepaid or RTO)
rescued     a delivery-saving outcome (re-attempt, address, prepaid) that is written in the TMS
rescued %   rescued / contacted
time to resolve   median minutes from first message to confirmed outcome
"""

from collections import defaultdict
from datetime import timedelta
from statistics import median
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agent import RESCUE_ACTIONS
from app.db import Conversation, Shipment, TmsWrite, utcnow


def compute_metrics(db: Session, brand: str | None = None, hours: int | None = None) -> dict[str, Any]:
    q = select(Conversation, Shipment).join(Shipment, Conversation.shipment_id == Shipment.id)
    if brand:
        q = q.where(Shipment.brand == brand)
    if hours:
        q = q.where(Conversation.created_at >= utcnow() - timedelta(hours=hours))
    rows = db.execute(q).all()
    shipment_ids = {ship.id for _, ship in rows}
    done_writes: set[tuple[int, str]] = set()
    write_status: dict[str, int] = defaultdict(int)
    for shipment_id, write_action, status in db.execute(select(TmsWrite.shipment_id, TmsWrite.action, TmsWrite.status)):
        if shipment_id in shipment_ids:  # follow the brand / time filter
            write_status[status] += 1
            if status == "done":
                done_writes.add((shipment_id, write_action))

    contacted = engaged = resolved = rescued = rto = opted_out = handoff = attention = 0
    resolve_minutes: list[float] = []
    cost = 0.0
    by_state: dict[str, int] = defaultdict(int)
    by_reason: dict[str, dict[str, int]] = defaultdict(lambda: {"contacted": 0, "rescued": 0})
    by_language: dict[str, dict[str, int]] = defaultdict(lambda: {"contacted": 0, "rescued": 0})
    by_outcome: dict[str, int] = defaultdict(int)
    for conv, ship in rows:
        by_state[conv.state] += 1
        cost += conv.llm_cost_inr
        attention += conv.needs_attention
        opted_out += conv.state == "OPTED_OUT"
        handoff += conv.state == "HANDOFF"
        if conv.last_agent_at is None:
            continue
        contacted += 1
        by_reason[ship.reason_code]["contacted"] += 1
        by_language[conv.language]["contacted"] += 1
        engaged += conv.last_customer_at is not None
        action = (conv.outcome or {}).get("action")
        if action:
            resolved += 1
            by_outcome[action] += 1
            if conv.resolved_at:
                resolve_minutes.append((conv.resolved_at - conv.created_at).total_seconds() / 60)
        if action == "rto" and (ship.id, "rto") in done_writes:
            rto += 1
        if action in RESCUE_ACTIONS and (ship.id, action) in done_writes:
            rescued += 1
            by_reason[ship.reason_code]["rescued"] += 1
            by_language[conv.language]["rescued"] += 1

    return {
        "conversations": len(rows),
        "contacted": contacted,
        "engaged": engaged,
        "resolved": resolved,
        "rescued": rescued,
        "rescued_pct": round(100 * rescued / contacted, 1) if contacted else 0.0,
        "rto_confirmed": rto,
        "opted_out": opted_out,
        "handed_off": handoff,
        "needs_attention": attention,
        "median_minutes_to_resolve": round(median(resolve_minutes), 1) if resolve_minutes else None,
        "llm_cost_inr": round(cost, 2),
        "cost_per_rescue_inr": round(cost / rescued, 2) if rescued else None,
        "by_state": dict(by_state),
        "by_outcome": dict(by_outcome),
        "by_reason": dict(by_reason),
        "by_language": dict(by_language),
        "tms_writes": dict(write_status),
    }
