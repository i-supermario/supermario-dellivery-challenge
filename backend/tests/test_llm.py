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
    assert usage.tokens_in == 900 and abs(usage.cost_inr - 0.0002 * 85) < 1e-9
    assert sent["response_format"]["type"] == "json_schema" and sent["model"]


def test_openrouter_falls_back_to_rules_on_error_or_bad_json() -> None:
    for resp in (httpx.Response(503, json={"error": "down"}),
                 httpx.Response(200, json={"choices": [{"message": {"content": "not json"}}]})):
        extraction, usage = _provider(httpx.MockTransport(lambda _req, r=resp: r)).extract(CTX)
        assert usage.fallback and usage.provider == "rules"
        assert extraction.intent == "reschedule" and extraction.day_offset == 1  # the rules extractor understood it
