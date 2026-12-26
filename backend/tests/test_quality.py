from datetime import date

from app.templates import render
from evals.quality import measure, template_key
from evals.scoring import Run


def _run(transcript: list[tuple[str, str]]) -> Run:
    turns = [t for r, t in transcript if r == "customer"]
    return Run(sample={"customer_turns": turns}, today=date(2026, 12, 21), transcript=transcript, writes=[],
               final_state="COLLECTING", events=[], reminders=0, cost_inr=0, tokens_in=0, tokens_out=0)


def test_template_key_prefers_the_outer_template() -> None:
    ask = render("ask_day", "en", options="Tue or Wed")
    assert template_key(ask) == "ask_day"
    assert template_key(render("unclear", "en", question=ask)) == "unclear"
    assert template_key("free text an LLM wrote") == "?"


def test_measure_counts_stalls_repeats_and_ignored_questions() -> None:
    ask = render("ask_day", "en", options="Tue or Wed")
    m = measure(_run([("agent", "hi"), ("customer", "why is it late?"), ("agent", ask),
                      ("customer", "hmm"), ("agent", render("unclear", "en", question=ask)),
                      ("customer", "dunno"), ("agent", ask)]))
    assert m["replies"] == 3 and m["unclear"] == 1
    assert m["questions"] == 1 and m["questions_ignored"] == 1
    assert m["verbatim_repeats"] == 1


def test_measure_reads_worded_replies_by_their_template_key() -> None:
    run = _run([("agent", "Hi! When should we come?"), ("customer", "why so late?"),
                ("agent", "Sorry about that. Which day suits you, Tue or Wed?"),
                ("customer", "hmm"), ("agent", "Which day works best for you: Tue or Wed?")])
    run.reply_keys = ["opener", "ask_day", "ask_day"]
    run.wording = ["llm", "llm", "fallback: added a day"]
    m = measure(run)
    assert m["keys"] == ["ask_day", "ask_day"]
    assert m["reasked"] == 1 and m["repeats"] == 1 and m["verbatim_repeats"] == 0
    assert m["questions_ignored"] == 1
    assert m["llm_worded"] == 2 and m["fallbacks"] == 1
    run.reply_keys = ["opener"]  # timeline doesn't line up with the transcript: fall back to text matching
    assert measure(run)["keys"] == ["?", "?"]
