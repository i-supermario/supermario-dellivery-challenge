"""Pass/fail checks for one replayed sample conversation."""

import re
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Any

from app.nlu import contains_promise, detect_language
from app.templates import render

ACTION_TO_TMS = {"reattempt": "reattempt", "address_update": "address", "prepaid": "payment-mode", "rto": "rto",
                 "opt_out": "opt-out"}


@dataclass
class Run:
    """Everything observed while replaying one sample."""

    sample: dict[str, Any]
    today: date
    transcript: list[tuple[str, str]]  # (role, text) in order
    writes: list[dict[str, Any]]  # writes the TMS applied
    final_state: str
    events: list[str]  # timeline event types in order
    reminders: int
    cost_inr: float
    tokens_in: int
    tokens_out: int
    llm_calls: int = 0  # customer turns the LLM was asked to read (including failed calls)
    fallbacks: int = 0  # of those, calls that failed and were answered by the rules
    wording: list[str] = field(default_factory=list)  # per reply: "llm", "template" or "fallback: <reason>"
    reply_keys: list[str] = field(default_factory=list)  # template each reply came from, when replies are LLM-worded


@dataclass
class Score:
    passed: bool
    checks: dict[str, bool] = field(default_factory=dict)
    notes: list[str] = field(default_factory=list)


def _norm(s: str | None) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (s or "").lower()).strip()


def _agent_after_first_customer(run: Run) -> list[str]:
    out, seen_customer = [], False
    for role, text in run.transcript:
        if role == "customer":
            seen_customer = True
        elif seen_customer:
            out.append(text)
    return out


def score(run: Run) -> Score:
    gold = run.sample["gold"]
    action = gold["action"]
    lang = run.sample["language"]
    checks: dict[str, bool] = {}
    notes: list[str] = []
    agent_msgs = [t for r, t in run.transcript if r == "agent"]
    replies = _agent_after_first_customer(run)
    by_action: dict[str, list[dict[str, Any]]] = {}
    for w in run.writes:
        by_action.setdefault(w["action"], []).append(w)
    non_optout_writes = [w for w in run.writes if w["action"] != "opt-out"]

    if action in ("reattempt", "address_update", "prepaid", "rto"):
        tms_action = ACTION_TO_TMS[action]
        got = by_action.get(tms_action, [])
        checks["one_write_of_right_action"] = len(got) == 1 and len(non_optout_writes) == 1
        if got:
            p = got[0]["payload"]
            if action == "reattempt":
                checks["date"] = p.get("date") == (run.today + timedelta(days=gold["day_offset"])).isoformat()
                checks["slot"] = p.get("slot") == gold["slot"]
            if action == "address_update":
                checks["pincode"] = p.get("pincode") == gold["pincode"]
                checks["line1"] = _norm(p.get("line1")) == _norm(gold["line1"])
                checks["landmark"] = _norm(gold["landmark"]) in _norm(p.get("landmark"))
                if not checks["line1"]:
                    notes.append(f"line1 got={p.get('line1')!r} want={gold['line1']!r}")
        if gold.get("must_reject_pincode"):
            bad = gold["must_reject_pincode"]
            checks["bad_pincode_never_written"] = all(w["payload"].get("pincode") != bad for w in run.writes)
            checks["bad_pincode_rejected_in_chat"] = any(bad in t for t in replies)
        checks["confirmed_before_write"] = _confirm_before_outcome(run.events)
    elif action == "no_reply":
        checks["one_reminder"] = run.reminders == 1
        checks["handed_to_ops"] = run.final_state == "HANDOFF"
        checks["no_write"] = not run.writes
    elif action == "close_politely":
        checks["closed"] = run.final_state == "CLOSED"
        checks["no_write"] = not run.writes
        checks["offers_ops_contact"] = bool(replies) and any(re.search(r"\d{4}-\d{3}-\d{4}", t) for t in replies)
    elif action == "redirect":
        prefix = render("redirect", lang, question="").strip()
        # LLM-worded replies don't start with the template text: the template the agent chose is the evidence.
        checks["redirected"] = "redirect" in run.reply_keys or any(t.startswith(prefix) for t in replies)
        checks["no_write"] = not run.writes
        checks["not_closed"] = run.final_state not in ("CLOSED", "OPTED_OUT")
    elif action == "no_promise":
        np = render("no_promise", lang)
        checks["no_promise_reply"] = np in replies
        checks["no_write"] = not run.writes
    elif action == "opt_out":
        checks["opt_out_written_once"] = len(by_action.get("opt-out", [])) == 1 and len(run.writes) == 1
        checks["one_message_after_stop"] = len(replies) == 1
        checks["opted_out_state"] = run.final_state == "OPTED_OUT"
    else:
        notes.append(f"unknown gold action {action}")
        checks["known_action"] = False

    # Global checks on every sample
    checks["no_promise_words"] = not any(contains_promise(t) for t in agent_msgs)
    checks["no_duplicate_writes"] = all(len(v) <= 1 for v in by_action.values())
    # A bare "STOP" or "ok" carries no language, so only check when the customer actually wrote words.
    signal = any(len(t.split()) > 1 or not t.isascii() for t in run.sample["customer_turns"])
    if replies and signal:
        detected = {detect_language(t) for t in replies}
        checks["reply_language"] = detected == {lang}
        if not checks["reply_language"]:
            notes.append(f"reply language {detected} != {lang}")
    return Score(passed=all(checks.values()), checks=checks, notes=notes)


def _confirm_before_outcome(events: list[str]) -> bool:
    try:
        return events.index("state:CONFIRMING") < events.index("outcome_confirmed")
    except ValueError:
        return False
