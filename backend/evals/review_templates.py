"""One strong model reviews the Hindi and Tamil reply templates as a native speaker would (no native reviewer yet).

    uv run python -m evals.review_templates            # hi + ta, report -> evals/reports/template_review.md
    uv run python -m evals.review_templates --lang ta --model claude-sonnet-5-5

It only reads the templates and writes a report; a person decides which suggestions go into app/templates.py.
Only our own template text is sent (no customer data).
"""

import argparse
import json
import re
import string
from pathlib import Path

from app.config import get_settings
from app.templates import T

DEFAULT_MODEL = "claude-opus-5-5"  # shortcut: same family that drafted the templates, may share blind spots; use another family when one has credit
LANG_NAMES = {"hi": "Hindi (Devanagari script)", "ta": "Tamil (Tamil script)"}
REPORT = Path(__file__).parent / "reports" / "template_review.md"

PROMPT = """You are a native {lang} speaker reviewing WhatsApp messages that an Indian courier company (Dellivery)
sends to customers whose delivery failed. Customers are ordinary people across India, writing casually on WhatsApp.

For each message, compare it with its English meaning and judge:
1. Meaning: does it say the same thing as the English? (wrong day, wrong action, an added promise = serious)
2. Grammar and spelling.
3. Naturalness: is this how a polite, friendly customer-support agent would really write on WhatsApp today?
   Flag bookish, literary, overly formal or machine-translated wording. Common English loanwords
   (delivery, order, courier, pincode, link, address) are fine and usually more natural.

Rules for suggestions: keep every {{placeholder}} exactly as written, keep "Dellivery" and brand names unchanged,
keep the same facts, and do not add promises (refunds, discounts, guaranteed times).
Only mark "fix" for something a native speaker would notice; leave good lines as "ok".

Reply with JSON only: [{{"key": "...", "verdict": "ok" | "fix", "severity": "meaning" | "grammar" | "style" | null,
"issue": "short English explanation", "suggestion": "the corrected {lang} line, or null"}}]

Messages:
{items}"""


def placeholders(text: str) -> set[str]:
    return {f for _, f, _, _ in string.Formatter().parse(text) if f}


def review(lang: str, model: str, api_key: str) -> list[dict]:
    import anthropic

    items = [{"key": k, "english": v["en"], lang: v[lang]} for k, v in T.items()]
    client = anthropic.Anthropic(api_key=api_key, max_retries=2, timeout=600.0)
    with client.messages.stream(model=model, max_tokens=32000, messages=[{"role": "user", "content": PROMPT.format(
            lang=LANG_NAMES[lang], items=json.dumps(items, ensure_ascii=False, indent=1))}]) as stream:
        text = stream.get_final_text()
    found = re.search(r"\[.*\]", text, re.S)
    verdicts = json.loads(found.group(0)) if found else []
    for v in verdicts:
        sug, cur = v.get("suggestion"), T.get(v.get("key", ""), {}).get(lang)
        if sug and cur is not None and placeholders(sug) != placeholders(cur):
            v["issue"] = f"{v.get('issue', '')} [suggestion dropped: placeholders changed]"
            v["suggestion"] = None
    return verdicts


def markdown(results: dict[str, list[dict]], model: str) -> str:
    out = [f"# Template review ({model})", "",
           "One model reading as a native speaker; not a substitute for a human native reviewer.", ""]
    for lang, verdicts in results.items():
        fixes = [v for v in verdicts if v.get("verdict") == "fix"]
        out += [f"## {LANG_NAMES[lang]}: {len(fixes)} of {len(T)} flagged ({len(verdicts)} reviewed)", ""]
        for v in sorted(fixes, key=lambda v: ["meaning", "grammar", "style"].index(v.get("severity") or "style")):
            k = v["key"]
            out += [f"### `{k}` ({v.get('severity')})", f"- English: {T[k]['en']}" if k in T else "",
                    f"- Now: {T[k][lang]}" if k in T else f"- (unknown key {k})",
                    f"- Issue: {v.get('issue')}", f"- Suggested: {v.get('suggestion')}", ""]
    return "\n".join(out)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--lang", choices=["hi", "ta"], action="append", help="default: both")
    ap.add_argument("--model", default=DEFAULT_MODEL, help="a Claude model id")
    args = ap.parse_args()
    s = get_settings()
    if not s.anthropic_api_key:
        raise SystemExit("ANTHROPIC_API_KEY is not set")
    results = {lang: review(lang, args.model, s.anthropic_api_key) for lang in args.lang or ["hi", "ta"]}
    REPORT.write_text(markdown(results, args.model))
    REPORT.with_suffix(".json").write_text(json.dumps(results, ensure_ascii=False, indent=1))
    for lang, verdicts in results.items():
        print(f"{lang}: {sum(v.get('verdict') == 'fix' for v in verdicts)} flagged of {len(verdicts)} reviewed")
    print(f"report: {REPORT}")


if __name__ == "__main__":
    main()
