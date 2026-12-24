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
