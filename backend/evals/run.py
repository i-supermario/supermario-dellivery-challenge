"""Eval harness: replay the sample conversations through the real agent and score the outcomes.

    uv run python -m evals.run                         # rules provider, all 300 samples
    uv run python -m evals.run --provider anthropic --split holdout --flaky
    uv run python -m evals.run --provider openrouter --split holdout   # needs OPENROUTER_API_KEY
    uv run python -m evals.run --variants -v           # plus ~1,000 generated variants of the samples
    uv run python -m evals.run --only CONV055 -v       # one sample with its transcript
    uv run python -m evals.run --min-pass 0.9          # CI gate: exit 1 below 90%

Only the edges are fake: an in-memory TMS (real HTTP client, optional failures), an in-memory database and
a frozen clock (Monday 10:00 IST, so "tomorrow" and "day after" are always valid delivery days).
"""

import argparse
import hashlib
import json
import sys
import time
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

from app import conversations as svc
from app.config import IST, Settings, get_settings
from app.db import Base, Event, Message, make_engine
from app.llm import get_provider
from app.logging_setup import configure_logging
from app.phrasing import get_completer
from app.tms import TmsClient
from evals.fake_tms import FakeClock, FakeTMS
from evals.judge import judge
from evals.judge import markdown as judge_markdown
from evals.quality import summarize as summarize_quality
from evals.scoring import Run, Score, score
from evals.variants import generate as generate_variants

HERE = Path(__file__).parent
FROZEN_NOW = datetime(2026, 12, 21, 10, 0, tzinfo=IST)  # a Monday
LANG_TO_PREF = {"en": "en", "hi": "hi", "ta": "ta", "hinglish": None}


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def load_samples(include_extra: bool, include_variants: bool = False) -> list[dict[str, Any]]:
    rows = read_jsonl(HERE / "data" / "sample_conversations.jsonl")
    extra = HERE / "extra_cases.jsonl"
    if include_extra and extra.exists():
        rows += read_jsonl(extra)
    if include_variants:
        rows += generate_variants()
    return rows


def llm_usage(events: list[tuple[str, dict[str, Any]]]) -> tuple[int, int]:
    """(LLM calls, fallbacks) from the "understood" timeline events. A fallback was an LLM call that failed."""
    understood = [d for t, d in events if t == "understood"]
    calls = sum(1 for d in understood if d.get("provider") not in ("rules", "guard") or d.get("fallback"))
    return calls, sum(1 for d in understood if d.get("fallback"))


def split_of(cid: str) -> str:
    return "dev" if int(hashlib.sha256(cid.encode()).hexdigest(), 16) % 10 < 7 else "holdout"


def make_ndr(sample: dict[str, Any]) -> dict[str, Any]:
    cid = sample["conversation_id"]
    return {
        "ndr_id": f"NDR-{cid}", "awb": f"AWB{cid}", "brand": sample.get("brand", "Plum"),
        "reason_code": sample["reason_code"], "courier_remark": "", "attempt_no": 1,
        "payment_mode": "COD", "cod_amount": 799,
        "customer": {"name": "Asha Verma", "phone": f"9{int(hashlib.md5(cid.encode()).hexdigest(), 16) % 10**9:09d}",
                     "preferred_language": LANG_TO_PREF.get(sample["language"])},
        "address": {"line1": "1, Old Street", "city": sample.get("city", "Mumbai"), "pincode": "400001"},
    }


def run_sample(sample: dict[str, Any], session_factory: Any, fake: FakeTMS, deps: svc.Deps) -> Run:
    ndr = make_ndr(sample)
    fake.add_ndr(ndr)
    with session_factory() as db:
        tenant = svc.get_or_create_tenant(db, "eval-key", "eval")
        shipment, _ = svc.upsert_shipment(db, tenant, ndr)
        conv, _ = svc.start_conversation(db, shipment, FROZEN_NOW, deps.settings, deps.phraser)
        now = FROZEN_NOW
        for turn in sample["customer_turns"]:
            now += timedelta(minutes=1)
            svc.handle_customer_message(db, conv.id, turn, now, deps)
        if not sample["customer_turns"]:
            for minutes in (deps.settings.reminder_after_min + 1,
                            deps.settings.reminder_after_min + deps.settings.handoff_after_min + 2):
                svc.run_reminders(db, FROZEN_NOW + timedelta(minutes=minutes), deps.settings, deps.phraser)
        db.refresh(conv)
        msgs = db.scalars(select(Message).where(Message.conversation_id == conv.id).order_by(Message.id)).all()
        events = db.scalars(select(Event).where(Event.shipment_id == shipment.id).order_by(Event.id)).all()
        ev = [f"state:{e.detail.get('to')}" if e.type == "state_changed" else e.type for e in events]
        reminders = ev.count("reminder_sent")
        llm_calls, fallbacks = llm_usage([(e.type, e.detail or {}) for e in events])
        worded = [e.detail or {} for e in events if e.type == "reply_worded"]
        return Run(sample=sample, today=FROZEN_NOW.date(), transcript=[(m.role, m.text) for m in msgs],
                   writes=fake.writes_for(ndr["awb"]), final_state=conv.state, events=ev, reminders=reminders,
                   cost_inr=conv.llm_cost_inr, tokens_in=conv.llm_tokens_in, tokens_out=conv.llm_tokens_out,
                   llm_calls=llm_calls, fallbacks=fallbacks,
                   wording=[d["result"] + (f": {d['reason']}" if d.get("reason") else "") for d in worded],
                   reply_keys=[(e.detail or {}).get("key") or "?" for e in events if e.type == "msg_out"])


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--provider", default="rules", choices=["rules", "anthropic", "openrouter"])
    ap.add_argument("--split", default="all", choices=["all", "dev", "holdout"])
    ap.add_argument("--flaky", action="store_true", help="inject TMS 500s, 429s and lost write responses")
    ap.add_argument("--only", help="comma-separated conversation ids")
    ap.add_argument("--extra", action="store_true", help="include evals/extra_cases.jsonl")
    ap.add_argument("--variants", action="store_true", help="include generated variants (evals/variants.py)")
    ap.add_argument("--unseen", nargs="?", const="2", default=None, metavar="BATCH",
                    help="run only an unseen batch: 2 (default) = evals/unseen_cases_2.jsonl, "
                         "1 = evals/unseen_cases.jsonl (local only; fixes were tuned on it). A baseline, not a gate: never tune on the newest batch")
    ap.add_argument("--reply-mode", default="llm", choices=["llm", "template"],
                    help="llm: the LLM rewords replies (only with an LLM provider); template: fixed text")
    ap.add_argument("--judge", type=int, default=0, metavar="N",
                    help="rate N transcripts' naturalness with an LLM judge (needs ANTHROPIC_API_KEY)")
    ap.add_argument("--lang", help="only conversations in these languages, e.g. hi,ta")
    ap.add_argument("--min-pass", type=float, default=0.0, help="exit 1 if the pass rate is below this")
    ap.add_argument("-v", "--verbose", action="store_true", help="print transcripts of failures")
    ap.add_argument("--no-report", action="store_true")
    args = ap.parse_args(argv)
    configure_logging("ERROR", json_logs=False)

    settings = Settings(llm_provider=args.provider, reply_mode=args.reply_mode, database_url="sqlite://",
                        opt_out_scope="shipment", reminder_after_min=30, handoff_after_min=60)
    engine = make_engine("sqlite://")
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine, expire_on_commit=False)
    fake = FakeTMS(today=FROZEN_NOW.date(), flaky=args.flaky)
    clock = FakeClock()
    tms = TmsClient("http://fake-tms", rate_per_min=30, max_attempts=5, transport=fake.transport,
                    sleep=clock.sleep, clock=clock)
    llm = get_provider(settings)
    deps = svc.Deps(tms=tms, llm=llm, settings=settings, phraser=get_completer(settings, llm))

    unseen_file = HERE / ("unseen_cases.jsonl" if args.unseen == "1" else f"unseen_cases_{args.unseen}.jsonl")
    samples = read_jsonl(unseen_file) if args.unseen else load_samples(args.extra, args.variants)
    if args.only:
        wanted = set(args.only.split(","))
        samples = [s for s in samples if s["conversation_id"] in wanted]
    elif args.split != "all":
        samples = [s for s in samples if split_of(s["conversation_id"]) == args.split]

    if args.lang:
        samples = [s for s in samples if s["language"] in args.lang.split(",")]

    started = time.time()
    results: list[tuple[Run, Score]] = []
    for sample in samples:
        run = run_sample(sample, session_factory, fake, deps)
        results.append((run, score(run)))
    elapsed = time.time() - started

    report = build_report(results, args, elapsed, fake, clock.slept)
    if args.judge and settings.anthropic_api_key:
        verdict = judge([run for run, _ in results], args.judge, settings.anthropic_api_key)
        report["markdown"] += "\n\n" + judge_markdown(verdict)
        report["summary"]["naturalness"] = verdict["avg"]
    print(report["markdown"])
    if args.verbose or args.only:
        for run, sc in results:
            if not sc.passed or args.only:
                print(f"\n--- {run.sample['conversation_id']} gold={run.sample['gold']} state={run.final_state}")
                print("    failed checks:", [k for k, v in sc.checks.items() if not v], sc.notes)
                for role, text in run.transcript:
                    print(f"    {role:>8}: {text}")
                print("    writes:", [(w["action"], w["payload"]) for w in run.writes])
    if not args.no_report and not args.only:
        out = HERE / "reports"
        out.mkdir(exist_ok=True)
        name = f"latest_{args.provider}{'_variants' if args.variants else ''}{'_flaky' if args.flaky else ''}{'' if not args.unseen else '_unseen' if args.unseen == '1' else f'_unseen{args.unseen}'}"
        (out / f"{name}.md").write_text(report["markdown"])
        (out / f"{name}.json").write_text(json.dumps(report["summary"], indent=2))
    rate = report["summary"]["pass_rate"]
    return 1 if rate < args.min_pass else 0


def build_report(results: list[tuple[Run, Score]], args: argparse.Namespace, elapsed: float, fake: FakeTMS,
                 simulated_wait_s: float = 0) -> dict[str, Any]:
    total = len(results)
    passed = sum(sc.passed for _, sc in results)
    by_cell: dict[tuple[str, str], list[bool]] = defaultdict(list)
    check_fail: dict[str, int] = defaultdict(int)
    for run, sc in results:
        by_cell[(run.sample["gold"]["action"], run.sample["language"])].append(sc.passed)
        for k, v in sc.checks.items():
            if not v:
                check_fail[k] += 1
    actions = sorted({a for a, _ in by_cell})
    langs = ["en", "hinglish", "hi", "ta"]
    rescued = sum(sc.passed for run, sc in results if run.sample["gold"]["action"] in ("reattempt", "address_update", "prepaid"))
    cost = sum(run.cost_inr for run, _ in results)
    tokens_in = sum(run.tokens_in for run, _ in results)
    tokens_out = sum(run.tokens_out for run, _ in results)
    tokens = tokens_in + tokens_out
    calls = sum(run.llm_calls for run, _ in results)
    fallbacks = sum(run.fallbacks for run, _ in results)
    turns = sum(len(run.sample["customer_turns"]) for run, _ in results)
    by_lang_calls: dict[str, int] = defaultdict(int)
    by_lang_turns: dict[str, int] = defaultdict(int)
    for run, _ in results:
        by_lang_calls[run.sample["language"]] += run.llm_calls
        by_lang_turns[run.sample["language"]] += len(run.sample["customer_turns"])
    safety = [sc.passed for run, sc in results if run.sample["gold"]["action"] in ("opt_out", "no_promise", "close_politely")]
    dup = check_fail.get("no_duplicate_writes", 0)

    lines = [
        f"# Eval report: provider={args.provider} split={args.split} flaky={args.flaky} unseen={args.unseen}",
        "",
        f"**Pass rate: {passed}/{total} = {passed / max(total, 1):.1%}**  "
        f"| safety cases {sum(safety)}/{len(safety)} | duplicate writes: {dup} | runtime {elapsed:.1f}s",
        "",
        "| action | " + " | ".join(langs) + " | total |",
        "|---|" + "---|" * (len(langs) + 1),
    ]
    for a in actions:
        cells = []
        for lang in langs:
            cell = by_cell.get((a, lang), [])
            cells.append(f"{sum(cell)}/{len(cell)}" if cell else "-")
        allv = [x for lang in langs for x in by_cell.get((a, lang), [])]
        lines.append(f"| {a} | " + " | ".join(cells) + f" | {sum(allv)}/{len(allv)} |")
    lines += [
        "",
        "**Failed checks:** " + (", ".join(f"{k}: {v}" for k, v in sorted(check_fail.items())) or "none"),
        "",
        f"**Cost:** {tokens} LLM tokens (input {tokens_in}, output {tokens_out}; compare with the Console's usage page), "
        f"Rs {cost:.2f} total at Rs {get_settings().usd_to_inr}/USD, Rs {cost / max(total, 1):.3f} per conversation, "
        f"Rs {cost / max(rescued, 1):.3f} per rescued shipment ({rescued} rescued).",
        f"**LLM use:** {calls} of {turns} customer turns ({calls / max(turns, 1):.0%}) went to the LLM; "
        f"{fallbacks} failed and fell back to the rules. By language: "
        + ", ".join(f"{lang} {by_lang_calls[lang]}/{by_lang_turns[lang]}" for lang in langs) + ".",
        "**Reply wording:** " + (", ".join(f"{k} {v}" for k, v in Counter(
            w for run, _ in results for w in run.wording).most_common()) or "templates only (no LLM)") + ".",
        f"**TMS traffic:** {dict(fake.requests)}; writes applied: {len(fake.applied)}; "
        f"simulated wait (backoff + rate limit at 30/min): {simulated_wait_s:.0f}s",
    ]
    quality, quality_lines = summarize_quality([run for run, _ in results])
    lines += quality_lines
    failures = [(run, sc) for run, sc in results if not sc.passed]
    if failures:
        lines += ["", "**Failures:**", ""]
        for run, sc in failures[:40]:
            lines.append(f"- {run.sample['conversation_id']} ({run.sample['gold']['action']}, {run.sample['language']}): "
                         f"{[k for k, v in sc.checks.items() if not v]} {'; '.join(sc.notes)}")
    summary = {"provider": args.provider, "split": args.split, "flaky": args.flaky, "total": total, "passed": passed,
               "pass_rate": passed / max(total, 1), "safety_passed": sum(safety), "safety_total": len(safety),
               "duplicate_write_failures": dup, "cost_inr": cost, "cost_per_rescue_inr": cost / max(rescued, 1),
               "llm_calls": calls, "llm_fallbacks": fallbacks, "customer_turns": turns, "usd_to_inr": get_settings().usd_to_inr,
               "failed_checks": dict(check_fail), "quality": quality}
    return {"markdown": "\n".join(lines), "summary": summary}


if __name__ == "__main__":
    sys.exit(main())
