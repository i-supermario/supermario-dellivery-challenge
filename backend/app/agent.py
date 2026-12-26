"""The conversation state machine. Pure logic: no database, no network (the pincode check is injected).

    COLLECTING --all info valid--> CONFIRMING --"yes"--> RESOLVED (TMS write)
         ^                              | "no"
         +------------------------------+
    any state: STOP -> OPTED_OUT, abuse -> CLOSED, 2 unclear replies -> HANDOFF

Every reply is a template key + values; nothing here can produce free text.
"""

import re
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from typing import Any

from app.brands import BrandConfig
from app.nlu import Extraction

COLLECTING, CONFIRMING, RESOLVED, CLOSED, OPTED_OUT, HANDOFF = (
    "COLLECTING", "CONFIRMING", "RESOLVED", "CLOSED", "OPTED_OUT", "HANDOFF",
)
ACTIVE_STATES = (COLLECTING, CONFIRMING)
ALL_STATES = (COLLECTING, CONFIRMING, RESOLVED, CLOSED, OPTED_OUT, HANDOFF)
MAX_DAYS_AHEAD = 3
SLOT_END_HOUR = {"morning": 12, "afternoon": 16, "evening": 20}
RESCUE_ACTIONS = ("reattempt", "address", "prepaid")  # outcomes that save the delivery
YES_MEANS = {  # COD_NOT_READY offers two options, so a bare "yes" there stays unclear
    "CUSTOMER_NOT_REACHABLE": "reschedule", "FUTURE_DELIVERY_REQUESTED": "reschedule",
    "CUSTOMER_REFUSED": "reschedule", "ADDRESS_ISSUE": "address_change",
}


@dataclass
class Reply:
    key: str
    values: dict[str, Any] = field(default_factory=dict)


@dataclass
class Step:
    state: str
    pending: dict[str, Any]
    replies: list[Reply] = field(default_factory=list)
    action: tuple[str, dict[str, Any]] | None = None  # TMS write to perform before replying
    unclear_count: int = 0
    attention: str | None = None  # flag the conversation for the ops desk with this reason


@dataclass
class Context:
    reason_code: str
    brand: BrandConfig
    now: datetime  # IST, timezone-aware
    city: str
    cod_amount: float = 0
    check_pincode: Callable[[str], str] = lambda _pin: "ok"  # -> ok | invalid | unserviceable | unknown


# ---------------------------------------------------------------------------
# Rules
# ---------------------------------------------------------------------------
def valid_dates(now: datetime) -> list[date]:
    out = []
    for offset in range(MAX_DAYS_AHEAD + 1):
        d = now.date() + timedelta(days=offset)
        if d.weekday() == 6:
            continue
        if offset == 0 and now.hour >= SLOT_END_HOUR["evening"]:
            continue
        out.append(d)
    return out


def resolve_date(day_offset: int, now: datetime) -> date | None:
    """Date for a day offset, or None if outside today..+3 days or on a Sunday."""
    if day_offset < 0 or day_offset > MAX_DAYS_AHEAD:
        return None
    d = now.date() + timedelta(days=day_offset)
    return None if d.weekday() == 6 else d


def slot_passed(d: date, slot: str, now: datetime) -> bool:
    return d == now.date() and now.hour >= SLOT_END_HOUR[slot]


def is_valid_pincode_format(pincode: str) -> bool:
    return len(pincode) == 6 and pincode.isdigit() and pincode[0] != "0"


def opening_question(ctx: Context) -> Reply:
    return Reply(f"q_{ctx.reason_code}", {"amount": int(ctx.cod_amount)})


def reask_question(ctx: Context) -> Reply:
    """The opening question again, short: the first message already explained the problem."""
    return Reply(f"reask_{ctx.reason_code}", {"amount": int(ctx.cod_amount)})


def action_payload(pending: dict[str, Any], city: str) -> dict[str, Any]:
    action = pending["action"]
    if action == "reattempt":
        return {"date": pending["date"], "slot": pending["slot"], "note": "Customer confirmed via chat"}
    if action == "address":
        return {"line1": pending["line1"], "landmark": pending.get("landmark") or "", "city": city,
                "pincode": pending["pincode"]}
    if action == "prepaid":
        return {"mode": "prepaid"}
    if action == "rto":
        return {"reason": "Customer refused or did not order; confirmed via chat"}
    raise ValueError(action)


def confirm_reply(pending: dict[str, Any], ctx: Context) -> Reply:
    action = pending["action"]
    if action == "reattempt":
        return Reply("confirm_reattempt", {"date": date.fromisoformat(pending["date"]), "slot": pending["slot"]})
    if action == "address":
        lm = pending.get("landmark")
        return Reply("confirm_address", {"line1": pending["line1"], "city": ctx.city, "pincode": pending["pincode"],
                                         "landmark_part": Reply("landmark_part", {"landmark": lm}) if lm else ""})
    return Reply(f"confirm_{action}")


def done_reply(action: str, payload: dict[str, Any]) -> Reply:
    if action == "reattempt":
        return Reply("done_reattempt", {"date": date.fromisoformat(payload["date"]), "slot": payload["slot"]})
    if action == "opt_out":
        return Reply("opt_out_confirm")
    return Reply(f"done_{action}")


def advance(pending: dict[str, Any], ctx: Context) -> tuple[str, Reply]:
    """Given what we have collected, ask for the next missing piece or ask for confirmation."""
    action = pending.get("action")
    pending.pop("awaiting", None)
    if action == "reattempt":
        if not pending.get("date"):
            pending["awaiting"] = "date"
            return COLLECTING, Reply("ask_day", {"options": valid_dates(ctx.now)})
        if not pending.get("slot"):
            pending["awaiting"] = "slot"
            return COLLECTING, Reply("ask_slot", {"date": date.fromisoformat(pending["date"])})
    elif action == "address":
        if not pending.get("line1"):
            pending["awaiting"] = "line1"
            return COLLECTING, Reply("ask_address")
        if not pending.get("pincode"):
            pending["awaiting"] = "pincode"
            return COLLECTING, Reply("ask_pincode")
        if not pending.get("landmark") and not pending.get("landmark_asked"):
            pending["landmark_asked"] = True
            pending["awaiting"] = "landmark"
            return COLLECTING, Reply("ask_landmark")
    elif action not in ("prepaid", "rto"):
        return COLLECTING, opening_question(ctx)
    return CONFIRMING, confirm_reply(pending, ctx)


def current_question(state: str, pending: dict[str, Any], ctx: Context) -> Reply:
    """What we are waiting for right now (used by reminders, redirects and unclear replies)."""
    if state == CONFIRMING and pending.get("action"):
        return confirm_reply(pending, ctx)
    if pending.get("action"):
        return advance(dict(pending), ctx)[1]
    return reask_question(ctx)


# ---------------------------------------------------------------------------
# One customer turn
# ---------------------------------------------------------------------------
def _merge(e: Extraction, pending: dict[str, Any], ctx: Context) -> tuple[dict[str, Any], Reply | None]:
    """Fold extracted facts into the pending outcome. Returns (pending, validation_error_reply)."""
    p = dict(pending)
    if e.intent == "reschedule":
        if p.get("action") != "reattempt":
            p = {"action": "reattempt"}
        if e.day_offset is not None:
            d = resolve_date(e.day_offset, ctx.now)
            if d is None:
                p.pop("date", None)
                return p, Reply("invalid_date", {"options": valid_dates(ctx.now)})
            p["date"] = d.isoformat()
        if e.slot:
            p["slot"] = e.slot
        if p.get("date") and p.get("slot") and slot_passed(date.fromisoformat(p["date"]), p["slot"], ctx.now):
            p.pop("slot")
            return p, Reply("slot_passed")
    elif e.intent == "address_change":
        if p.get("action") != "address":
            p = {"action": "address"}
        if e.line1:
            p["line1"] = e.line1.strip()
        if e.landmark:
            p["landmark"] = e.landmark.strip()
        if e.pincode:
            pin = e.pincode.strip().replace(" ", "")
            p.pop("pincode", None)
            if not is_valid_pincode_format(pin):
                return p, Reply("pincode_invalid", {"pincode": pin})
            if ctx.check_pincode(pin) in ("invalid", "unserviceable"):
                return p, Reply("pincode_unserviceable", {"pincode": pin})
            p["pincode"] = pin
    elif e.intent == "pay_online":
        p = {"action": "prepaid"}
    elif e.intent == "refuse":
        p = {"action": "rto"}
    return p, None


def decide(state: str, pending: dict[str, Any], unclear_count: int, e: Extraction, text: str, ctx: Context) -> Step:
    pending = dict(pending or {})

    # Safety outcomes apply in every state.
    if state == OPTED_OUT:
        return Step(OPTED_OUT, pending)  # never message an opted-out customer
    if e.intent == "opt_out":
        return Step(OPTED_OUT, pending, [Reply("opt_out_confirm")], action=("opt_out", {}))
    if e.intent == "abuse":
        replies = [] if state == CLOSED else [Reply("close_polite")]
        return Step(CLOSED, pending, replies, attention="customer was abusive")
    if state == RESOLVED:
        return Step(RESOLVED, pending, [Reply("already_done")], attention="customer wrote after resolution")
    if state not in ACTIVE_STATES:  # CLOSED or HANDOFF: the customer came back, carry on
        state = COLLECTING

    # A free-text answer to "any landmark?" may not look like an address at all.
    if pending.get("awaiting") == "landmark" and e.intent in ("unclear", "off_topic", "confirm_no", "address_change"):
        if e.intent == "address_change" and (e.line1 or e.pincode):
            pass  # a fuller address: handled by the normal merge below
        else:
            if e.intent != "confirm_no":
                pending["landmark"] = e.landmark or _strip_landmark_words(text)
            st, reply = advance(pending, ctx)
            return Step(st, pending, [reply])

    # Likewise an answer to "what is the address?" like "B-14, Green Park Extension" has no address keywords.
    if pending.get("awaiting") == "line1" and e.intent in ("unclear", "off_topic") and re.search(r"\d", text):
        e = e.model_copy(update={"intent": "address_change", "line1": text.strip(" .,")})

    if e.intent == "discount_request":
        return Step(state, pending, [Reply("no_promise")], unclear_count=0)
    if e.intent == "off_topic":
        return Step(state, pending, [Reply("redirect", {"question": current_question(state, pending, ctx)})],
                    unclear_count=unclear_count)

    if e.intent == "confirm_yes":
        if pending.get("action") and pending["action"] not in ctx.brand.allowed_actions:
            # Ops removed this action for the brand after the customer chose it: never write it.
            return Step(COLLECTING, {}, [Reply("action_not_allowed", {"question": reask_question(ctx)})])
        if state == CONFIRMING and pending.get("action"):
            return Step(RESOLVED, pending, action=(pending["action"], action_payload(pending, ctx.city)))
        if pending.get("action"):
            st, reply = advance(pending, ctx)
            return Step(st, pending, [reply])
        # "Yes" to the opening question means "yes, I still want it": start the matching outcome.
        e = e.model_copy(update={"intent": YES_MEANS.get(ctx.reason_code, "unclear")})

    if e.intent == "confirm_no":
        if state == CONFIRMING:
            return Step(COLLECTING, pending, [Reply("ask_correction")])
        if ctx.reason_code == "CUSTOMER_REFUSED" and not pending.get("action"):
            e = e.model_copy(update={"intent": "refuse"})  # "No" to "do you still want it?"
        else:
            e = e.model_copy(update={"intent": "unclear"})

    if e.intent in ("reschedule", "address_change", "pay_online", "refuse"):
        wanted = {"reschedule": "reattempt", "address_change": "address", "pay_online": "prepaid", "refuse": "rto"}[e.intent]
        if wanted not in ctx.brand.allowed_actions:
            return Step(state, pending, [Reply("action_not_allowed", {"question": reask_question(ctx)})])
        merged, error = _merge(e, pending, ctx)
        if error:
            return Step(COLLECTING, merged, [error])
        if merged != pending or state != COLLECTING:
            st, reply = advance(merged, ctx)
            return Step(st, merged, [reply])
        # Nothing new ("haan" to "which day?"): count it as unclear so we hand off instead of asking forever.

    # unclear
    unclear_count += 1
    if unclear_count >= 2:
        return Step(HANDOFF, pending, [Reply("handoff")], unclear_count=unclear_count,
                    attention="agent could not understand the customer")
    return Step(state, pending, [Reply("unclear", {"question": current_question(state, pending, ctx)})],
                unclear_count=unclear_count)


def _strip_landmark_words(text: str) -> str:
    t = re.sub(r"^\s*(near|landmark( is)?|opp\.?|opposite)\s+", "", text.strip(), flags=re.I)
    t = re.sub(r"\s+(ke paas|ke pass|के पास|அருகில்)\s*$", "", t, flags=re.I)
    return t.strip(" .।")[:120]
