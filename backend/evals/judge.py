"""Naturalness score: an LLM judge rates finished transcripts 1-5 (`evals.run --judge N`). It only reads; it never
plays the customer. The transcripts here are synthetic eval chats (no real customer data)."""

import json
import re
from typing import Any

from evals.scoring import Run

JUDGE_MODEL = "claude-sonnet-5-5"
PROMPT = """Rate how natural the AGENT's messages sound in this WhatsApp chat between a courier's delivery assistant \
and a customer (languages: English, Hinglish, Hindi or Tamil). Judge only the wording: does it sound like a helpful \
person texting, does it respond to what the customer said, does it avoid stiff, repeated or form-like phrasing? \
Ignore whether the decisions are right.
1 = robotic form letters, 3 = clear but template-like, 5 = sounds like a friendly, attentive person.
Answer only JSON: {"score": <1-5>, "why": "<one short sentence>"}

"""


def judge(runs: list[Run], n: int, api_key: str) -> dict[str, Any]:
    """Average score over n transcripts spread evenly over the runs, and the three lowest with the judge's reason."""
    import anthropic

    client = anthropic.Anthropic(api_key=api_key, max_retries=2, timeout=60.0)
    chats = [r for r in runs if r.sample.get("customer_turns")]
    picked = chats[:: max(len(chats) // max(n, 1), 1)][:n]
    scored: list[tuple[int, str, str]] = []
    by_lang: dict[str, list[int]] = {}
    for run in picked:
        chat = "\n".join(f"{role.upper()}: {text}" for role, text in run.transcript)
        resp = client.messages.create(model=JUDGE_MODEL, max_tokens=300, messages=[{"role": "user", "content": PROMPT + chat}])
        text = "".join(b.text for b in resp.content if b.type == "text")
        found = re.search(r"\{.*\}", text, re.S)
        try:
            verdict = json.loads(found.group(0)) if found else {}
            scored.append((int(verdict["score"]), str(verdict.get("why", "")), run.sample["conversation_id"]))
            by_lang.setdefault(run.sample["language"], []).append(int(verdict["score"]))
        except (ValueError, KeyError, TypeError):
            continue  # unparseable verdict: left out of the average, counted below
    avg = sum(s for s, _, _ in scored) / len(scored) if scored else 0.0
    langs = {lang: sum(v) / len(v) for lang, v in sorted(by_lang.items())}
    return {"judged": len(scored), "asked": len(picked), "avg": avg, "by_lang": langs, "lowest": sorted(scored)[:3]}


def markdown(result: dict[str, Any]) -> str:
    lines = [f"**Naturalness (judge {JUDGE_MODEL}):** {result['avg']:.2f}/5 over {result['judged']} of "
             f"{result['asked']} transcripts."]
    if result.get("by_lang"):
        lines.append("By language: " + ", ".join(f"{k} {v:.2f}" for k, v in result["by_lang"].items()))
    lines += [f"- {cid}: {score}/5, {why}" for score, why, cid in result["lowest"]]
    return "\n".join(lines)
