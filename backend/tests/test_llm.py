import json
from datetime import date

import httpx

from app.config import Settings
from app.llm import ExtractContext, OpenRouterProvider

CTX = ExtractContext(text="kal shaam ko bhej do", reason_code="CUSTOMER_NOT_REACHABLE", state="COLLECTING",
                     pending_action=None, today=date(2026, 12, 21))


def _provider(handler: httpx.MockTransport) -> OpenRouterProvider:
    p = OpenRouterProvider(Settings(openrouter_api_key="k"))
    p.client = httpx.Client(base_url="https://or.test", transport=handler)
    return p


def test_openrouter_parses_schema_output_and_cost() -> None:
    sent: dict = {}

    def handle(req: httpx.Request) -> httpx.Response:
        sent.update(json.loads(req.content))
        content = json.dumps({"intent": "reschedule", "language": "hinglish", "day_offset": 1, "slot": "evening"})
        return httpx.Response(200, json={"choices": [{"message": {"content": content}}],
                                         "usage": {"prompt_tokens": 900, "completion_tokens": 40, "cost": 0.0002}})

    extraction, usage = _provider(httpx.MockTransport(handle)).extract(CTX)
    assert (extraction.intent, extraction.day_offset, extraction.slot) == ("reschedule", 1, "evening")
    assert usage.provider == "openrouter" and not usage.fallback
    assert usage.tokens_in == 900 and abs(usage.cost_inr - 0.0002 * Settings().usd_to_inr) < 1e-9
    assert sent["response_format"]["type"] == "json_schema" and sent["model"]


def test_openrouter_falls_back_to_rules_on_error_or_bad_json() -> None:
    for resp in (httpx.Response(503, json={"error": "down"}),
                 httpx.Response(200, json={"choices": [{"message": {"content": "not json"}}]})):
        extraction, usage = _provider(httpx.MockTransport(lambda _req, r=resp: r)).extract(CTX)
        assert usage.fallback and usage.provider == "rules"
        assert extraction.intent == "reschedule" and extraction.day_offset == 1  # the rules extractor understood it


class RecordingLLM:
    """Stands in for a paid LLM: records what it was sent, answers with a fixed extraction."""

    name = "fake"

    def __init__(self, intent: str = "refuse") -> None:
        self.seen: list[str] = []
        self.intent = intent

    def extract(self, ctx: ExtractContext):  # type: ignore[no-untyped-def]
        from app.llm import Usage
        from app.nlu import Extraction

        self.seen.append(ctx.text)
        return Extraction(intent=self.intent), Usage(provider="fake", cost_inr=0.01)  # type: ignore[arg-type]


def _ctx(text: str, awaiting: str | None = None) -> ExtractContext:
    return ExtractContext(text=text, reason_code="ADDRESS_ISSUE", state="COLLECTING", pending_action=None,
                          today=date(2026, 12, 21), awaiting=awaiting)


def test_address_turns_never_reach_the_llm() -> None:
    from app.llm import RulesFirstProvider

    llm = RecordingLLM()
    p = RulesFirstProvider(llm)
    e, usage = p.extract(_ctx("The address is wrong. Flat 302, Shanti Apartments, Sector 21, near SBI ATM, pincode 560038"))
    assert e.intent == "address_change" and e.pincode == "560038" and usage.provider == "rules"
    # A bare reply while we wait for an address part is address data too, even if the rules cannot read it.
    for awaiting, text in (("pincode", "its 56OO38 i think"), ("landmark", "the big blue temple, you cannot miss it")):
        p.extract(_ctx(text, awaiting))
    assert llm.seen == []


def test_confident_rules_turns_skip_the_llm() -> None:
    from app.llm import RulesFirstProvider

    llm = RecordingLLM()
    for text in ("Yes, correct", "kal shaam ko bhej do", "STOP"):
        RulesFirstProvider(llm).extract(_ctx(text))
    assert llm.seen == []


def test_unclear_off_topic_or_long_turns_go_to_the_llm() -> None:
    from app.llm import RulesFirstProvider

    llm = RecordingLLM()
    p = RulesFirstProvider(llm)
    e, usage = p.extract(_ctx("What is the cricket score today?"))
    assert (e.intent, usage.provider) == ("refuse", "fake")
    p.extract(_ctx("hmm"))
    p.extract(_ctx("why did your guy not come today, I was sitting at home the whole day waiting for him honestly"))
    assert len(llm.seen) == 3


def test_get_provider_wraps_every_real_llm_in_rules_first() -> None:
    from app.llm import RulesFirstProvider, RulesProvider, get_provider

    assert isinstance(get_provider(Settings(llm_provider="openrouter", openrouter_api_key="k")), RulesFirstProvider)
    assert isinstance(get_provider(Settings(llm_provider="rules")), RulesProvider)


def test_half_read_reschedule_with_more_words_goes_to_the_llm() -> None:
    from app.llm import RulesFirstProvider

    llm = RecordingLLM()
    p = RulesFirstProvider(llm)
    p.extract(_ctx("Not today, I'm at work. Tomorrow after 5 is fine."))  # rules get the day, miss "after 5"
    assert len(llm.seen) == 1
    for short in ("Tuesday please", "kal", "evening"):  # nothing more to read: the agent just asks for the rest
        p.extract(_ctx(short))
    assert len(llm.seen) == 1


def test_llm_unclear_does_not_override_rules_off_topic() -> None:
    from app.llm import RulesFirstProvider

    e, usage = RulesFirstProvider(RecordingLLM(intent="unclear")).extract(_ctx("Where is my parcel right now?"))
    assert e.intent == "off_topic"
    assert usage.provider == "fake" and usage.cost_inr == 0.01  # the call still counts toward cost


def _no_env_settings(**kw: object) -> Settings:
    """Settings that ignore a developer's backend/.env (it may set prices that would change the result)."""
    return Settings(_env_file=None, **kw)  # type: ignore[call-arg, arg-type]


def test_claude_price_follows_the_model() -> None:
    """Changing LLM_MODEL alone must not leave another model's price in place (a 40x error for Haiku vs Opus)."""
    from app.llm import anthropic_prices

    assert anthropic_prices(_no_env_settings(llm_model="claude-haiku-5-5")) == (0.10, 0.50)
    assert anthropic_prices(_no_env_settings(llm_model="claude-sonnet-5-5")) == (2.0, 10.0)
    assert anthropic_prices(_no_env_settings(llm_model="claude-opus-5-5")) == (4.0, 20.0)
    # An explicit price (a negotiated rate, a new model) wins over the table.
    assert anthropic_prices(_no_env_settings(llm_model="claude-haiku-5-5", llm_usd_per_mtok_in=0.08,
                                     llm_usd_per_mtok_out=0.40)) == (0.08, 0.40)


def test_unknown_claude_model_without_a_price_is_refused() -> None:
    import pytest

    from app.llm import anthropic_prices

    with pytest.raises(ValueError, match="LLM_USD_PER_MTOK"):
        anthropic_prices(_no_env_settings(llm_model="claude-new-model-9"))
