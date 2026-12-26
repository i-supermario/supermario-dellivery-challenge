"""Conversation quality, measured by rules on the transcripts (no LLM, no reference replies needed).

Correctness (the right TMS write) is scored in scoring.py. This scores how the chat felt for the customer:
did we stall, repeat ourselves, or ignore what they asked? It is the baseline any change to replies
(for example LLM phrasing) must beat without breaking correctness.
"""

import re
from typing import Any

from app.templates import LANGS, T
from evals.scoring import Run

# Literal template text with every {value} as a wildcard, so a sent message maps back to its template key.
_PATTERNS = sorted(
    ((key, re.compile("^" + re.sub(r"\\\{\w+\\\}", "(.*?)", re.escape(T[key][lang])) + "$", re.S),
      len(re.sub(r"\{\w+\}", "", T[key][lang])))
     for key in T for lang in LANGS),
    key=lambda p: -p[2],  # most literal text first: "unclear + ask_day" is unclear, not ask_day
)
_QUESTION = re.compile(r"\?|\b(why|when|where|what|how|can i|kab|kyun|kya|kahan|kaise)\b|क्यों|कब|कहाँ|क्या|ஏன்|எப்போது|லாமா",
                       re.I)
# Replies that move on without engaging with what the customer said.
_GENERIC = {"unclear", "reminder", "handoff", "ask_day", "ask_slot", "ask_address", "ask_pincode", "ask_landmark",
            "ask_correction"}


def template_key(text: str) -> str:
    for key, pattern, _ in _PATTERNS:
        if pattern.match(text):
            return key
    return "?"  # not from a template (e.g. an LLM-written reply)


def measure(run: Run) -> dict[str, Any]:
    """Quality counts for one conversation. Replies = agent messages after the first customer message.

    Each message's template comes from the timeline (run.reply_keys), so LLM-worded replies count by what
    they mean. Matching the text against the templates is the fallback for transcripts without it."""
    replies: list[tuple[str, str]] = []  # (key, text)
    questions = ignored = 0
    last_customer: str | None = None
    sent = [t for r, t in run.transcript if r != "customer"]
    keys_by_order = iter(run.reply_keys if len(run.reply_keys) == len(sent) else [template_key(t) for t in sent])
    for role, text in run.transcript:
        if role == "customer":
            last_customer = text
            continue
        key = next(keys_by_order)
        if last_customer is None:
            continue  # greeting
        if _QUESTION.search(last_customer):
            questions += 1
            ignored += key in _GENERIC
        last_customer = ""  # only the first reply answers a customer turn
        replies.append((key, text))
    keys = [k for k, _ in replies]
    texts = [t for _, t in replies]
    return {
        "replies": len(replies),
        "customer_turns": len(run.sample["customer_turns"]),
        "unclear": keys.count("unclear"),
        "reasked": sum(a == b and a.startswith("ask_") for a, b in zip(keys, keys[1:], strict=False)),
        "verbatim_repeats": len(texts) - len(set(texts)),
        "repeats": len(keys) - len(set(keys)),  # same reply by meaning, however it was worded
        "questions": questions,
        "questions_ignored": ignored,
        "chars": sum(len(t) for t in texts),
        "keys": keys,
        "llm_worded": sum(w == "llm" for w in run.wording),
        "worded": len(run.wording),
        "fallbacks": sum(w.startswith("fallback") for w in run.wording),  # checker said no, or the LLM failed
    }


def summarize(runs: list[Run]) -> tuple[dict[str, Any], list[str]]:
    ms = [measure(r) for r in runs if r.sample["customer_turns"]]
    tot = {k: sum(m[k] for m in ms) for k in ("replies", "customer_turns", "unclear", "reasked", "verbatim_repeats",
                                               "repeats", "questions", "questions_ignored", "chars", "llm_worded",
                                               "worded", "fallbacks")}
    convs = max(len(ms), 1)
    replies = max(tot["replies"], 1)
    summary = {
        "conversations": len(ms),
        "replies_per_conversation": tot["replies"] / convs,
        "unclear_rate": tot["unclear"] / replies,
        "convs_with_unclear": sum(m["unclear"] > 0 for m in ms) / convs,
        "reask_rate": tot["reasked"] / replies,
        "verbatim_repeat_rate": tot["verbatim_repeats"] / replies,
        "repeat_rate": tot["repeats"] / replies,
        "questions": tot["questions"],
        "questions_ignored_rate": tot["questions_ignored"] / max(tot["questions"], 1),
        "avg_reply_chars": tot["chars"] / replies,
        "unknown_replies": sum(m["keys"].count("?") for m in ms),
        "llm_worded_rate": tot["llm_worded"] / max(tot["worded"], 1),
        "fallbacks": tot["fallbacks"],
    }
    s = summary
    lines = [
        "",
        "## Conversation quality (rules, no LLM)",
        "",
        f"- Replies per conversation: {s['replies_per_conversation']:.2f} "
        f"(customer turns per conversation: {tot['customer_turns'] / convs:.2f})",
        f"- \"Did not understand\" replies: {s['unclear_rate']:.1%} of replies, in {s['convs_with_unclear']:.1%} of conversations",
        f"- Same question asked twice in a row: {s['reask_rate']:.1%} of replies",
        f"- Same reply sent again (by meaning): {s['repeat_rate']:.1%} of replies; word for word: "
        f"{s['verbatim_repeat_rate']:.1%}",
        f"- Customer questions met with a generic reply: {tot['questions_ignored']}/{tot['questions']} "
        f"({s['questions_ignored_rate']:.1%})",
        f"- Average reply length: {s['avg_reply_chars']:.0f} characters; replies with no known template: "
        f"{s['unknown_replies']}",
    ]
    if tot["worded"]:
        lines.append(f"- Reworded by the LLM: {s['llm_worded_rate']:.1%} of messages (opener included); template sent "
                     f"instead of a rejected or failed rewording: {s['fallbacks']}")
    return summary, lines
