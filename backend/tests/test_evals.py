from evals.run import main


def test_eval_harness_gate_rules_provider():
    """Regression gate: the rule-based agent must keep passing the sample conversations, even with a flaky TMS."""
    assert main(["--min-pass", "0.97", "--no-report", "--extra"]) == 0
    assert main(["--min-pass", "0.97", "--no-report", "--flaky"]) == 0


def test_eval_variants_gate():
    """The generated variants (recombined, piecemeal, rephrased samples) must all pass."""
    assert main(["--min-pass", "1.0", "--no-report", "--extra", "--variants"]) == 0
