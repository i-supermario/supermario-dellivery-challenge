"""LLM-worded replies (REPLY_MODE=llm), checked before sending; the template is the fallback.

The state machine still picks every reply (template key + values). The LLM only rewords the rendered template so
it answers the customer's actual message. `check()` rejects any wording that adds or drops a fact, changes the
day or slot, promises money, links out, or switches language; then the template goes out unchanged.
"""

import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any, Protocol

import structlog

from app.config import Settings
from app.llm import OpenRouterProvider, Usage
from app.nlu import _DAY0, _DAY1, _DAY2, contains_promise, detect_language, detect_script_language
from app.templates import MONTHS, SLOT_NAMES, WEEKDAYS, format_date

log = structlog.get_logger()

# Legal or exact-wording replies: STOP, abuse, money, the address read-back, and what was written to the TMS.
# done_reattempt and handoff are worded: check() still keeps their date, slot and phone number exact.
LOCKED_KEYS = {
    "opt_out_confirm", "close_polite", "no_promise", "confirm_address", "pincode_invalid", "pincode_unserviceable",
    "done_address", "done_prepaid", "done_rto", "write_pending", "write_failed", "already_done",
}
_EXTRA_BANNED = re.compile(
    r"guarantee|promise|compensat|coupon|voucher|\bfree\b|\bgift|offer|मुफ़्त|मुफ्त|फ्री|गारंटी|मुआवज़ा|कूपन|"
    r"இலவச|உத்தரவாத|இழப்பீடு|https?://|www\.|\.com\b|@", re.I)
_DIGITS = re.compile(r"\d+")
_SCRIPT = {"hi": "hi", "ta": "ta", "en": None, "hinglish": None}
_LANG_NAME = {"en": "English", "hinglish": "Hinglish (Hindi in Roman script)", "hi": "Hindi in Devanagari script",
              "ta": "Tamil in Tamil script"}


class Completer(Protocol):
    def complete(self, system: str, user: str) -> tuple[str, Usage]: ...


class ByLanguage:
    """Words each language with its own model (REPLY_MODELS); any other language uses the default."""

    def __init__(self, default: Completer | None, by_lang: dict[str, Completer]):
        self.default, self.by_lang = default, by_lang

    def pick(self, lang: str) -> Completer | None:
        return self.by_lang.get(lang, self.default)


Phraser = Completer | ByLanguage


SYSTEM_PROMPT = """You write one WhatsApp reply for Dellivery, a courier, to a customer whose cash-on-delivery parcel \
could not be delivered. The system has already decided what the reply must say: the REFERENCE message. Reword it so \
it sounds human and, in a few words, responds to what the customer just wrote.

Hard rules:
- Same meaning and the same request as the REFERENCE. If it asks a question, ask the same question.
- Copy every date, time slot and number from the REFERENCE exactly as written. Add no other date, day, time, \
number, amount, phone number or link.
- Never promise or mention refunds, discounts, cashback, free delivery, compensation, coupons or gifts. Never \
guarantee anything. Never invent a policy, a reason, a delivery time or a status.
- If the customer asked something the FACTS answer, answer it in one short clause using only the FACTS. If not, do \
not guess: the REFERENCE already says what we can help with.
- Keep every [[n]] token and every KEEP item exactly as written.
- Reply only in {language}. {tone} At most 3 short sentences. No emoji, no sign-off, no greeting unless the \
REFERENCE has one.
- EARLIER lists what you already sent in this chat: do not reuse their openings or stock phrases ("Sorry", "Got it", \
"Thank you"), and never greet again. Take no date, day, time or number from EARLIER: only the REFERENCE's.
- Output only the message text.

Style: a helpful person texting on WhatsApp, not a form. Short, plain, everyday words; Hinglish and Tamil the way \
people actually type them, English words like delivery, slot, order are fine. Hindi: everyday spoken Hindi \
in Devanagari, not formal or bookish: write डिलीवरी, ऑर्डर, टाइम, लिंक, कैंसल, बुक (not पुष्टि, विकल्प, सुरक्षित, संपर्क, \
उपलब्ध, तय कर दी गई है), say शुक्रिया, and speak as हम so no verb shows a gender. Examples of the style (not facts):
- English: "No worries! Which day works for you: Tue, Wed or Thu?"
- Hinglish: "Koi baat nahi! Kaunsa din theek rahega: Mangalvaar, Budhvaar ya Guruvaar?"
- Hindi: "कोई बात नहीं! आपके लिए कौन सा दिन ठीक रहेगा: मंगलवार, बुधवार या गुरुवार?"
- Tamil: "பரவாயில்லை! எந்த நாள் உங்களுக்கு வசதி: செவ்வாய், புதன் அல்லது வியாழன்?"
"""

_TONE = {"friendly": "Warm and friendly.", "formal": "Polite and formal (use aap/நீங்கள் forms)."}


@dataclass
class Facts:
    brand: str
    cod_amount: float
    reason_code: str
    ops_contact: str
    today: date | None = None  # lets "tomorrow" through when the reply's date is tomorrow

    def lines(self) -> str:
        return (f"brand: {self.brand}; payment: cash on delivery, Rs {int(self.cod_amount)}; "
                f"why delivery failed (courier code): {self.reason_code}; support phone: {self.ops_contact}")

    def numbers(self) -> set[str]:
        return set(_DIGITS.findall(f"{int(self.cod_amount)} {self.ops_contact}"))


def _words(lists: Iterable[Iterable[str]]) -> list[str]:
    return sorted({w for ws in lists for w in ws}, key=len, reverse=True)


_EN_FULL = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday", "January", "February",
            "March", "April", "June", "July", "August", "September", "October", "November", "December"]
_DAY_WORDS = _words([*WEEKDAYS.values(), *MONTHS.values(), _EN_FULL])
_SLOT_WORDS = _words([n.split(" (")[0] for n in names.values()] for names in SLOT_NAMES.values())


def _found(words: list[str], text: str) -> set[str]:
    low = text.lower()
    # Roman words need word edges ("Sat" is not in "Saturday"); Indic script words are matched as substrings.
    return {w.lower() for w in words
            if (re.search(r"\b" + re.escape(w.lower()) + r"\b", low) if w.isascii() else w.lower() in low)}


def _relative_days(text: str) -> set[str]:
    return {name for name, rx in (("d0", _DAY0), ("d1", _DAY1), ("d2", _DAY2)) if rx.search(text)}


def check(candidate: str, reference: str, lang: str, facts: Facts | None = None, keep: Sequence[str] = ()) -> str | None:
    """None if the candidate may be sent instead of the reference, else the reason it may not."""
    if not candidate:
        return "empty"
    if any(k not in candidate for k in keep):
        return "dropped a kept item"
    if len(candidate) > min(2 * len(reference) + 150, 600):
        return "too long"
    if contains_promise(candidate) or _EXTRA_BANNED.search(candidate):
        return "promise or link"
    cand_nums, ref_nums = set(_DIGITS.findall(candidate)), set(_DIGITS.findall(reference))
    if not ref_nums <= cand_nums:
        return "dropped a number"
    if cand_nums - ref_nums - (facts.numbers() if facts else set()):
        return "added a number"
    if _found(_DAY_WORDS, candidate) - _found(_DAY_WORDS, reference):
        return "added a day or month"
    if _found(_SLOT_WORDS, reference) != _found(_SLOT_WORDS, candidate):
        return "changed the time slot"
    today = facts.today if facts else None
    true_days = {f"d{i}" for i in range(3) if today and format_date(today + timedelta(days=i), lang) in reference}
    if _relative_days(candidate) - _relative_days(reference) - true_days:
        return "added today/tomorrow"
    if "?" in reference and "?" not in candidate:
        return "dropped the question"
    script = detect_script_language(candidate)
    if script != _SCRIPT[lang] or (script is None and detect_language(candidate) != lang):
        return "wrong language"
    return None


_PINCODE = re.compile(r"(?<!\d)\d{6}(?!\d)")
# Earlier agent messages that may hold address data (read-back, pincode errors) never go to the LLM.
_ADDRESS_HINT = re.compile(r"\d{5}|pincode|पिनकोड|பின்கோடு|address|पता|முகவரி", re.I)


def phrase(completer: Phraser | None, key: str, reference: str, lang: str, customer_text: str | None, tone: str,
           facts: Facts, private: Sequence[str] = (), keep: Sequence[str] = (),
           earlier: Sequence[str] = ()) -> tuple[str, Usage | None, dict[str, Any]]:
    """(text to send, LLM usage or None, timeline detail). Never raises: any problem sends the reference.

    customer_text None = do not reword (address turn); "" = nothing to answer (opener, reminder).
    private: values (the customer's name) swapped for [[n]] tokens, so they never reach the LLM, and put back after.
    keep: strings the reworded reply must contain (the brand in the opener).
    earlier: the agent's previous messages in this chat, oldest first, so the reply doesn't repeat them.
    """
    if isinstance(completer, ByLanguage):
        completer = completer.pick(lang)
    if completer is None or key in LOCKED_KEYS or customer_text is None:
        return reference, None, {"key": key, "result": "template"}
    if _PINCODE.search(reference):
        return reference, None, {"key": key, "result": "template", "reason": "address data"}  # never to the LLM
    tokens: dict[str, str] = {}
    for value in sorted({v for v in private if len(v) >= 3 and v in reference}, key=len, reverse=True):
        tokens[f"[[{len(tokens) + 1}]]"] = value
        reference = reference.replace(value, f"[[{len(tokens)}]]")
    keep = [*keep, *tokens]
    names = sorted({v for v in private if len(v) >= 3}, key=len, reverse=True)
    history = [_hide(m, names) for m in earlier[-3:] if not _ADDRESS_HINT.search(m)]
    system = SYSTEM_PROMPT.format(language=_LANG_NAME.get(lang, "English"), tone=_TONE.get(tone, _TONE["friendly"]))
    said = customer_text[:500] or "(nothing: this message starts the chat or follows their silence)"
    user = (f"FACTS: {facts.lines()}\nEARLIER: {' | '.join(history) or '(none)'}\nCustomer wrote: {said}\n"
            f"KEEP: {', '.join(keep) or '(none)'}\nREFERENCE: {reference}")
    try:
        text, usage = completer.complete(system, user)
    except Exception as e:
        log.warning("phrasing_failed", error=str(e)[:300])
        return _restore(reference, tokens), Usage(fallback=True), {"key": key, "result": "fallback", "reason": "llm error"}
    text = text.strip().strip('"').strip()
    reason = check(text, reference, lang, facts, keep)
    if reason:
        log.info("phrasing_rejected", key=key, reason=reason)
        return _restore(reference, tokens), usage, {"key": key, "result": "fallback", "reason": reason}
    return _restore(text, tokens), usage, {"key": key, "result": "llm"}


def _hide(text: str, names: Sequence[str]) -> str:
    for name in names:
        text = text.replace(name, "[name]")
    return text


def _restore(text: str, tokens: dict[str, str]) -> str:
    for token, value in tokens.items():
        text = text.replace(token, value)
    return text


def get_completer(settings: Settings, provider: Any) -> Phraser | None:
    """The LLM that words replies, or None (templates) when REPLY_MODE=template or no LLM is configured."""
    if settings.reply_mode != "llm":
        return None
    default = getattr(provider, "llm", None)  # RulesFirstProvider wraps the Anthropic/OpenRouter client
    if not settings.reply_models:
        return default
    if not settings.openrouter_api_key:
        log.warning("reply_models_need_openrouter_key")
        return default
    return ByLanguage(default, {lang: OpenRouterProvider(settings, model) for lang, model in settings.reply_models.items()})
