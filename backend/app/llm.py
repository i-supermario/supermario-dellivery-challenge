"""LLM providers. The LLM extracts structured facts (`Extraction`); code decides what to do.
With REPLY_MODE=llm it also rewords the chosen reply (`complete()`, see phrasing.py), checked before sending.

Providers:
- RulesProvider: offline, rule-based (no external call, zero cost).
- AnthropicProvider: Claude with structured output.
- OpenRouterProvider: open-weights models via OpenRouter, JSON-schema output.
Both fall back to rules if the call fails. Add another provider by implementing `extract()`.
"""

from dataclasses import dataclass
from datetime import date
from typing import Any, Protocol

import httpx
import structlog

from app.config import Settings
from app.nlu import Extraction, extract_rules, looks_like_address

log = structlog.get_logger()


@dataclass
class ExtractContext:
    text: str  # already PII-masked
    reason_code: str
    state: str
    pending_action: str | None
    today: date
    last_agent_message: str = ""  # already PII-masked
    current_language: str | None = None
    awaiting: str | None = None  # the address part or detail we asked for, if any


@dataclass
class Usage:
    tokens_in: int = 0
    tokens_out: int = 0
    cost_inr: float = 0.0
    provider: str = "rules"
    fallback: bool = False


class LLMProvider(Protocol):
    name: str

    def extract(self, ctx: ExtractContext) -> tuple[Extraction, Usage]: ...


class RulesProvider:
    name = "rules"

    def extract(self, ctx: ExtractContext) -> tuple[Extraction, Usage]:
        return extract_rules(ctx.text, ctx.today, ctx.current_language), Usage()


SYSTEM_PROMPT = """You read one WhatsApp message from an Indian e-commerce customer whose cash-on-delivery parcel \
could not be delivered. Extract structured facts only. You never write a reply.

The customer may write English, Hinglish (Hindi in Roman script), Hindi (Devanagari) or Tamil.

Intents:
- reschedule: wants delivery on some day/time (includes "yes I want it" with or without a day).
- address_change: gives or corrects an address, landmark or pincode (a bare pincode like "Sorry, 411021 hai" counts).
- pay_online: wants to pay online / UPI / payment link instead of cash.
- refuse: clearly does not want the parcel: did not order it, does not need it, asks to cancel or send it back. \
Asking about the return or refund policy is not a refusal (off_topic). If they first say they did not order it but \
then ask for a delivery day, it is reschedule.
- confirm_yes / confirm_no: answers yes or no to the agent's confirmation question.
- discount_request: asks for a discount, refund, cashback, free delivery or any money benefit.
- abuse: insults or angry abuse.
- opt_out: asks to stop receiving messages (e.g. "STOP", "stop bhejna band karo"). Not "stop wasting my time".
- off_topic: any question or remark we cannot act on, including delivery questions: where the parcel is, the \
courier's phone number, the return or refund policy, who we are, how we got their number, complaints with no \
request (and unrelated chat like a cricket score).
- unclear: you cannot tell what they mean at all (e.g. "hmm", "?", gibberish). Prefer off_topic for a clear question.

Fields:
- day_offset: days from today. today=0, tomorrow/kal/कल/நாளை=1, day after tomorrow/parso/परसों/நாளை மறுநாள்=2. \
"In 2 days"/"2 din baad"=2. "Away till X, come after that" / "X tak bahar hoon, uske baad" means the day after X. \
For a weekday name or a date ("24th", "25 Dec"), count from today's date given \
below. Leave null if no day is mentioned.
- slot: morning (subah/सुबह/காலை, before 12:00), afternoon (dopahar/दोपहर/மதியம், 12:00-16:00), evening \
(shaam/शाम/மாலை, from 16:00). A clock time maps by hour; "5 baje" without am/pm means 5 pm.
- line1: house/flat/plot number + building + street/area exactly as written, joined with ", ". Exclude the \
landmark, city and pincode. Example: "Flat 302, Shanti Apartments, Sector 21".
- landmark: only the landmark name, e.g. "SBI ATM" from "near SBI ATM" / "SBI ATM ke paas" / "SBI ATM के पास".
- pincode: digits exactly as written, even if it has the wrong number of digits.
- language: en, hinglish, hi or ta.
Names and phone numbers appear masked as <NAME> and <PHONE>."""


def _user_prompt(ctx: ExtractContext) -> str:
    return (
        f"Today is {ctx.today.isoformat()} ({ctx.today.strftime('%A')}), India time.\n"
        f"Failure reason: {ctx.reason_code}. Conversation state: {ctx.state}. "
        f"Outcome being collected: {ctx.pending_action or 'none'}.\n"
        f"Agent's last message: {ctx.last_agent_message[:500]}\n"
        f"Customer message: {ctx.text}"
    )


def _fallback(ctx: ExtractContext, error: Exception) -> tuple[Extraction, Usage]:
    """LLM down or bad output: use the rules extractor, never block the customer."""
    log.warning("llm_extract_failed_fallback_rules", error=str(error)[:300])
    extraction, usage = RulesProvider().extract(ctx)
    usage.fallback = True
    return extraction, usage


# USD per million tokens (input, output), from platform.claude.com/docs/en/about-claude/pricing, checked 2026-12-23.
# shortcut: Haiku 5.5 costs 5x for prompts over 100K tokens; ours are ~1K (message capped at 2,000 chars), never hit.
CLAUDE_USD_PER_MTOK = {
    "claude-haiku-5-5": (0.10, 0.50),
    "claude-sonnet-5-5": (2.0, 10.0),
    "claude-opus-5-5": (4.0, 20.0),
}


def anthropic_prices(settings: Settings) -> tuple[float, float]:
    """The price of LLM_MODEL, so the Rs cost figures stay right when the model changes."""
    if settings.llm_usd_per_mtok_in is not None and settings.llm_usd_per_mtok_out is not None:
        return settings.llm_usd_per_mtok_in, settings.llm_usd_per_mtok_out
    if settings.llm_model not in CLAUDE_USD_PER_MTOK:
        raise ValueError(f"No known price for {settings.llm_model}: set LLM_USD_PER_MTOK_IN and LLM_USD_PER_MTOK_OUT")
    return CLAUDE_USD_PER_MTOK[settings.llm_model]


class AnthropicProvider:
    name = "anthropic"

    def __init__(self, settings: Settings):
        import anthropic

        # A customer is waiting: at most ~16 s (8 s, one retry), then the rules answer instead.
        self.client = anthropic.Anthropic(api_key=settings.anthropic_api_key or None, max_retries=1, timeout=8.0)
        self.model = settings.llm_model
        self.price_in, self.price_out = anthropic_prices(settings)
        self.usd_to_inr = settings.usd_to_inr

    def extract(self, ctx: ExtractContext) -> tuple[Extraction, Usage]:
        try:
            resp = self.client.messages.parse(
                model=self.model,
                max_tokens=4096,  # headroom: thinking is always on for Opus 5.5 and counts toward this
                system=SYSTEM_PROMPT,
                messages=[{"role": "user", "content": _user_prompt(ctx)}],
                output_format=Extraction,
                output_config={"effort": "low"},  # short extraction task: keep thinking (billed as output) small
            )
            parsed = resp.parsed_output
            if parsed is None:
                raise ValueError(f"no parsed output (stop_reason={resp.stop_reason})")
            return parsed, self._usage(resp)
        except Exception as e:
            return _fallback(ctx, e)

    def _usage(self, resp: Any) -> Usage:
        tin, tout = resp.usage.input_tokens, resp.usage.output_tokens
        cost = (tin * self.price_in + tout * self.price_out) / 1_000_000 * self.usd_to_inr
        return Usage(tin, tout, cost, provider=self.name)

    def complete(self, system: str, user: str) -> tuple[str, Usage]:
        """Plain text out. Raises on failure: the caller falls back to the template."""
        # The template is a good answer: one try of 6 s, no retry, so a slow LLM never stalls the customer.
        resp = self.client.with_options(timeout=6.0, max_retries=0).messages.create(
            model=self.model, max_tokens=2048, system=system, messages=[{"role": "user", "content": user}],
            output_config={"effort": "low"},
        )
        text = "".join(b.text for b in resp.content if b.type == "text").strip()
        return text, self._usage(resp)


class OpenRouterProvider:
    """Open-weights models (Qwen, Llama, DeepSeek, ...) through OpenRouter's OpenAI-compatible API."""

    name = "openrouter"

    def __init__(self, settings: Settings, model: str | None = None):
        self.client = httpx.Client(
            base_url=settings.openrouter_base_url, timeout=8.0,  # a customer is waiting; the rules answer on timeout
            headers={"Authorization": f"Bearer {settings.openrouter_api_key}"},
        )
        self.model = model or settings.openrouter_model
        self.usd_to_inr = settings.usd_to_inr
        self.schema = Extraction.model_json_schema()

    def extract(self, ctx: ExtractContext) -> tuple[Extraction, Usage]:
        try:
            resp = self.client.post("/chat/completions", json={
                "model": self.model,
                "messages": [{"role": "system", "content": SYSTEM_PROMPT},
                             {"role": "user", "content": _user_prompt(ctx)}],
                "response_format": {"type": "json_schema",
                                    "json_schema": {"name": "extraction", "strict": False, "schema": self.schema}},
                "provider": {"require_parameters": True, "zdr": True},  # only hosts that honour response_format and keep no data
                "temperature": 0,
                "max_tokens": 1024,
            })
            resp.raise_for_status()
            body = resp.json()
            parsed = Extraction.model_validate_json(body["choices"][0]["message"]["content"])
            usage = body.get("usage") or {}
            cost_usd = float(usage.get("cost") or 0)  # OpenRouter reports the actual charge in USD
            return parsed, Usage(usage.get("prompt_tokens", 0), usage.get("completion_tokens", 0),
                                 cost_usd * self.usd_to_inr, provider=self.name)
        except Exception as e:
            return _fallback(ctx, e)

    def complete(self, system: str, user: str) -> tuple[str, Usage]:
        """Plain text out. Raises on failure: the caller falls back to the template."""
        resp = self.client.post("/chat/completions", timeout=6.0, json={
            "model": self.model, "temperature": 0.3, "max_tokens": 512,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
            "provider": {"zdr": True},
        })
        resp.raise_for_status()
        body = resp.json()
        usage = body.get("usage") or {}
        return (body["choices"][0]["message"]["content"] or "").strip(), Usage(
            usage.get("prompt_tokens", 0), usage.get("completion_tokens", 0),
            float(usage.get("cost") or 0) * self.usd_to_inr, provider=self.name)


ADDRESS_PARTS = ("line1", "landmark", "pincode")
LONG_MESSAGE_WORDS = 12  # longer messages mix things ("why didn't he come today, I was home"): let the LLM read them
SHORT_MESSAGE_WORDS = 3  # "Tuesday please": nothing more to read, the agent just asks for the missing half


class RulesFirstProvider:
    """Rules first; the LLM only for turns the rules can't read confidently. Address turns never leave the server.

    Most turns are a plain "yes" or a clear day and slot, which the rules read for free and instantly. Every TMS write
    still needs the customer's "yes" to a confirmation, so a rules misread is caught before anything is written.
    """

    def __init__(self, llm: LLMProvider):
        self.llm = llm
        self.name = llm.name

    def extract(self, ctx: ExtractContext) -> tuple[Extraction, Usage]:
        rules, usage = RulesProvider().extract(ctx)
        if ctx.awaiting in ADDRESS_PARTS or rules.intent == "address_change" or looks_like_address(ctx.text):
            return rules, usage  # legal: no addresses in third-party AI logs
        words = len(ctx.text.split())
        half_read = rules.intent == "reschedule" and (rules.day_offset is None) != (rules.slot is None)
        if rules.intent in ("unclear", "off_topic") or words > LONG_MESSAGE_WORDS or (half_read and words > SHORT_MESSAGE_WORDS):
            llm, llm_usage = self.llm.extract(ctx)
            if rules.intent == "off_topic" and llm.intent == "unclear":
                return rules, llm_usage  # the rules' redirect beats "did not understand"
            return llm, llm_usage
        return rules, usage


def get_provider(settings: Settings) -> LLMProvider:
    """Rules first + an LLM by default; rules alone when no key is set (tests, CI, a fresh checkout)."""
    if settings.llm_provider == "anthropic" and settings.anthropic_api_key:
        return RulesFirstProvider(AnthropicProvider(settings))
    if settings.llm_provider == "openrouter" and settings.openrouter_api_key:
        return RulesFirstProvider(OpenRouterProvider(settings))
    if settings.llm_provider != "rules":
        log.warning("llm_key_missing_using_rules", provider=settings.llm_provider)
    return RulesProvider()
