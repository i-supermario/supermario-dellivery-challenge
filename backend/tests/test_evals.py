from evals.run import main


def test_eval_harness_gate_rules_provider():
    """Regression gate: the rule-based agent must keep passing the sample conversations, even with a flaky TMS."""
    assert main(["--min-pass", "0.97", "--no-report", "--extra"]) == 0
    assert main(["--min-pass", "0.97", "--no-report", "--flaky"]) == 0


def test_eval_variants_gate():
    """The generated variants (recombined, piecemeal, rephrased samples) must all pass."""
    assert main(["--min-pass", "1.0", "--no-report", "--extra", "--variants"]) == 0


def test_llm_usage_counts_llm_turns_and_fallbacks():
    """The eval report says how often the LLM really ran, so its cost figure can be checked."""
    from evals.run import llm_usage

    events = [("understood", {"provider": "rules"}), ("understood", {"provider": "anthropic", "fallback": False}),
              ("understood", {"provider": "rules", "fallback": True}), ("understood", {"provider": "guard"}),
              ("msg_in", {"chars": 3})]
    assert llm_usage(events) == (2, 1)  # 2 LLM calls (one failed and fell back to the rules), 1 fallback


def test_every_sent_message_carries_its_template_key():
    """Quality metrics read replies by the key on the timeline, so LLM wording can't hide them. With templates
    only, that key must agree with the text."""
    from sqlalchemy.orm import sessionmaker

    from app import conversations as svc
    from app.config import Settings
    from app.db import Base, make_engine
    from app.llm import RulesProvider
    from app.tms import TmsClient
    from evals.fake_tms import FakeClock, FakeTMS
    from evals.quality import template_key
    from evals.run import FROZEN_NOW, load_samples, run_sample

    engine = make_engine("sqlite://")
    Base.metadata.create_all(engine)
    fake, clock = FakeTMS(today=FROZEN_NOW.date()), FakeClock()
    tms = TmsClient("http://fake-tms", transport=fake.transport, sleep=clock.sleep, clock=clock)
    deps = svc.Deps(tms=tms, llm=RulesProvider(), settings=Settings(reply_mode="template"))
    for sample in load_samples(include_extra=True)[:60]:
        run = run_sample(sample, sessionmaker(bind=engine, expire_on_commit=False), fake, deps)
        sent = [t for r, t in run.transcript if r != "customer"]
        assert run.reply_keys and len(run.reply_keys) == len(sent), sample["conversation_id"]
        for key, text in zip(run.reply_keys, sent, strict=True):
            assert key == "opener" or key == template_key(text), (sample["conversation_id"], key, text)
