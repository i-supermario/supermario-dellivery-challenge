"""Understanding customer messages.

- `Extraction` is the only thing the LLM is allowed to produce: structured facts, never a reply.
- Guards (opt-out, abuse, discount/refund) are plain rules that run before any LLM call.
- `extract_rules` is a rule-based extractor for the patterns seen in the pilot data. It is the offline
  provider, the fallback when the LLM fails, and the baseline the eval harness compares against.
"""

import re
from typing import Literal

from pydantic import BaseModel, Field

Intent = Literal[
    "reschedule", "address_change", "pay_online", "refuse", "confirm_yes", "confirm_no",
    "discount_request", "abuse", "opt_out", "off_topic", "unclear",
]
Lang = Literal["en", "hinglish", "hi", "ta"]
Slot = Literal["morning", "afternoon", "evening"]


class Extraction(BaseModel):
    intent: Intent = Field(description="What the customer wants in this message.")
    language: Lang | None = Field(default=None, description="en, hinglish (Hindi in Roman script), hi (Devanagari) or ta (Tamil).")
    day_offset: int | None = Field(default=None, description="Delivery day as days from today (0=today, 1=tomorrow, 2=day after).")
    slot: Slot | None = Field(default=None, description="Delivery time slot if mentioned.")
    line1: str | None = Field(default=None, description="House/flat number + building + street/area, as written. No landmark, city or pincode.")
    landmark: str | None = Field(default=None, description="Nearby landmark name only, e.g. 'SBI ATM'.")
    pincode: str | None = Field(default=None, description="Pincode digits exactly as written, even if not 6 digits.")


# ---------------------------------------------------------------------------
# Language
# ---------------------------------------------------------------------------
_DEVANAGARI = re.compile(r"[ऀ-ॿ]")
_TAMIL = re.compile(r"[஀-௿]")
_HINGLISH = re.compile(
    r"\b(hai|hain|nahi|nahin|nhi|tha|thi|kal|parso|parson|aaj|subah|dopahar|shaam|sham|haan|han|chahiye|karo|"
    r"kariye|bhej|bhejo|bhejna|galat|theek|thik|sahi|wapas|kyun|kyu|bhaiya|mat|batao|lunga|lungi|hoon|maine|kaun|"
    r"accha|acha|kijiye|dijiye|jao|aao|paas|ghar|kya|abhi|phir|pehle|mein|kar|sakta|sakti|ji|jeeta|bekaar|pagal|"
    r"gaya|gayi|aapko|aapka|aapki|aapke|jaldi|dhanyavaad|dhanyawad|shukriya|kripya|karenge|hum|liye|raha|rahe|diya|"
    r"bhi|sakte|nayi|koi|baat|kaunsa|samay|maaf|samajh|dobara|yeh|woh|aur|ya|hoga|hogi|wala|wali|kab|kahan|"
    r"ko|aana|agle|hafte|baje|karna|tumhari|tumhara|hamara|mujhe|humko)\b",
    re.I,
)


def detect_script_language(text: str) -> str | None:
    """Confident language from the script alone (Devanagari -> hi, Tamil -> ta)."""
    if _TAMIL.search(text):
        return "ta"
    if _DEVANAGARI.search(text):
        return "hi"
    return None


def detect_language(text: str, current: str | None = None) -> str:
    script = detect_script_language(text)
    if script:
        return script
    words = re.findall(r"[a-zA-Z]+", text)
    if not words:
        return current or "en"
    # A short Roman-script ack ("ok", "yes") from a Hindi/Tamil-script customer should not flip the language.
    if current in ("hi", "ta") and len(words) < 3:
        return current
    return "hinglish" if _HINGLISH.search(text) else "en"


# ---------------------------------------------------------------------------
# Guards (run before the LLM, no exceptions)
# ---------------------------------------------------------------------------
_OPT_OUT_EXACT = re.compile(
    r"^\s*(stop|stop all|unsubscribe|opt out|optout|रुको|बंद करो|बंद|நிறுத்து|நிறுத்துங்கள்)\s*[.!।]*\s*$", re.I
)
_OPT_OUT_PHRASE = re.compile(
    r"(\bstop\b.*\b(message|messages|messaging|msg|sending|texting|bhejna|bhejo|band|contact|whatsapp)\b)|"
    r"(\b(message|messages|msg)\b.*\b(mat bhejo|mat karo|band karo|bhejna band)\b)|"
    r"\bunsubscribe\b|\b(don'?t|do not) (message|text|contact) me\b|"
    r"(मैसेज|संदेश).*(मत भेज|बंद कर)|(மெசேஜ்|செய்தி).*(அனுப்ப வேண்டாம்|நிறுத்து)",
    re.I,
)
_ABUSE = re.compile(
    r"\b(idiot|idiots|stupid|useless|nonsense|bloody|shut up|go to hell|worst company|fool|bastard|"
    r"pagal|bekaar|bekar|bakwas|dimaag mat khao|ullu|kamina|kamine|gadha)\b|"
    r"पागल|बेकार|बकवास|परेशान मत|दिमाग मत|பயனற்ற|தொல்லை|முட்டாள்|மடையன்",
    re.I,
)
_DISCOUNT = re.compile(
    r"\b(discount|refund|cashback|free delivery|chhoot|chhut|offer do|paisa wapas|paise wapas)\b|\d+\s*%|"
    r"छूट|रिफंड|रिफ़ंड|डिस्काउंट|पैसे वापस|தள்ளுபடி|ரீஃபண்ட்|பணத்தைத் திருப்பி|பணம் திரும்ப",
    re.I,
)


def is_opt_out(text: str) -> bool:
    return bool(_OPT_OUT_EXACT.match(text) or _OPT_OUT_PHRASE.search(text))


def is_abuse(text: str) -> bool:
    return bool(_ABUSE.search(text))


def is_discount_request(text: str) -> bool:
    return bool(_DISCOUNT.search(text))


_PROMISE_WORDS = re.compile(r"discount|refund|cashback|free delivery|\d+\s*%\s*off|छूट|रिफ़ंड|रिफंड|தள்ளுபடி|பணத்திருப்ப", re.I)
_NEGATION = re.compile(r"not able|cannot|can't|unable|nahi de sakta|नहीं दे सकता|இயலாது|முடியாது", re.I)


def contains_promise(text: str) -> bool:
    """True if an outgoing message mentions a refund/discount without refusing it."""
    return bool(_PROMISE_WORDS.search(text)) and not _NEGATION.search(text)


# ---------------------------------------------------------------------------
# Rule-based extraction
# ---------------------------------------------------------------------------
_NOT_DEV = r"(?<![\u0900-\u097F])"  # Hindi word start (\b does not work well for Devanagari)
_DAY2 = re.compile(r"day after tomorrow|\bparso\b|\bparson\b|" + _NOT_DEV + r"परसों|நாளை\s*மறுநாள்", re.I)
_DAY1 = re.compile(r"\btomorrow\b|\btmrw\b|\bkal\b|" + _NOT_DEV + r"कल(?![\u0900-\u097F])|நாளை", re.I)
_DAY0 = re.compile(r"\btoday\b|\baaj\b|" + _NOT_DEV + r"आज|இன்று|இன்னைக்கு", re.I)
_WEEKDAY_WORDS = [
    r"monday|somvaa?r|सोमवार|திங்கள்", r"tuesday|mangalvaa?r|मंगलवार|செவ்வாய்", r"wednesday|budhvaa?r|बुधवार|புதன்",
    r"thursday|guruvaa?r|गुरुवार|வியாழன்", r"friday|shukravaa?r|शुक्रवार|வெள்ளி", r"saturday|shanivaa?r|शनिवार|சனி",
    r"sunday|ravivaa?r|itvaa?r|रविवार|इतवार|ஞாயிறு",
]
_SLOTS = [
    ("evening", re.compile(r"\bevening\b|\bshaam\b|\bsham\b|\bnight\b|शाम|மாலை|சாயங்காலம்", re.I)),
    ("afternoon", re.compile(r"\bafternoon\b|\bnoon\b|\bdopahar\b|\bdopehar\b|दोपहर|மதியம்", re.I)),
    ("morning", re.compile(r"\bmorning\b|\bsubah\b|\bsubha\b|सुबह|காலை", re.I)),
]
_PAY_ONLINE = re.compile(
    r"\bonline\b|\bupi\b|\bgpay\b|\bphonepe\b|\bpaytm\b|\bprepaid\b|payment link|\bpay\b.*\b(link|now|online)\b|"
    r"ऑनलाइन|भुगतान|ஆன்லைன|செலுத்த",
    re.I,
)
_REFUSE = re.compile(
    r"never ordered|not ordered|didn'?t order|did not order|don'?t want|do not want|dont want|no longer want|"
    r"\bcancel\b|return it|send it back|nahi chahiye|nahin chahiye|order (hi )?nahi kiya|wapas le|"
    r"नहीं चाहिए|ऑर्डर नहीं किया|रद्द|वापस ले|வேண்டாம்|ஆர்டர் செய்யவில்லை|ரத்து",
    re.I,
)
_OFF_TOPIC = re.compile(
    r"\b(match|score|cricket|weather|movie|recommend|suggest|joke|news|ipl)\b|phone batao|मैच|மேட்ச்|கிரிக்கெட்", re.I
)
# Word end that also works after Devanagari/Tamil vowel signs (where \b fails).
_END = r"(?![\w\u0900-\u097F\u0B80-\u0BFF])"
_YES = re.compile(
    r"^\W*(yes|yeah|yep|yup|ok|okay|correct|right|sure|confirm|go ahead|haan|han|ha|ji|sahi|theek|thik|"
    r"हाँ|हां|हा|जी|सही|ठीक|ஆம்|ஆமா|ஆமாம்|சரி)" + _END,
    re.I,
)
_NO = re.compile(r"^\W*(no|nope|not correct|wrong|nahi|nahin|galat|नहीं|नही|गलत|இல்லை|தவறு)" + _END, re.I)
_ADDRESS_WORDS = re.compile(
    r"\baddress\b|\bpata\b|पता|முகவரி|\bflat\b|\bhouse\b|\bplot\b|\bh\.?\s?no\b|\bdoor\b|\blandmark\b|\bpincode\b|\bpin\b|"
    r"पिनकोड|பின்கோடு|\bsector\b|\blane\b|\bcross\b|\bcolony\b|\bnagar\b|\broad\b|\bstreet\b|\bapartments?\b|\bblock\b",
    re.I,
)
_LINE1_HINT = re.compile(r"\d|\b(flat|house|plot|road|street|nagar|colony|sector|lane|cross|apartments?|block|floor|tower)\b", re.I)
_PINCODE = re.compile(r"(?<!\d)(\d{5,7})(?!\d)")
_INTRO = re.compile(r"^.*?\b(it is|it's|full address\s*:|new address\s*(is)?\s*:?|address is|address\s*:)\s*", re.I)
_LANDMARK_PREFIX = re.compile(r"^(near|landmark|opp\.?|opposite|behind|next to|beside)\s+(.+)$", re.I)
_LANDMARK_SUFFIX = re.compile(r"^(.+?)\s+(ke paas|ke pass|ke saamne|ke samne|के पास|के सामने|அருகில்|அருகே|எதிரில்)$", re.I)
_PINCODE_LABEL = re.compile(r"^(pincode|pin code|pin|पिनकोड|பின்கோடு)\s*", re.I)


def extract_day_offset(text: str, today_weekday: int) -> int | None:
    if _DAY2.search(text):
        return 2
    if _DAY1.search(text):
        return 1
    if _DAY0.search(text):
        return 0
    for wd, pattern in enumerate(_WEEKDAY_WORDS):
        if re.search(pattern, text, re.I):
            return (wd - today_weekday) % 7 or 7
    return None


def extract_slot(text: str) -> str | None:
    for slot, pattern in _SLOTS:
        if pattern.search(text):
            return slot
    return None


def extract_address(text: str) -> tuple[str | None, str | None, str | None]:
    """Return (line1, landmark, pincode) from a free-text address message."""
    pins = _PINCODE.findall(text)
    pincode = pins[-1] if pins else None
    body = text.strip()
    # Drop leading sentences with no digits ("Address galat hai.", "पता गलत है।", "முகவரி தவறு.")
    while True:
        m = re.match(r"^([^0-9.।]*)[.।]\s+(.*)$", body, re.S)
        if not m:
            break
        body = m.group(2)
    body = _INTRO.sub("", body, count=1)
    parts: list[str] = []
    landmark = None
    for raw in re.split(r",", body):
        seg = raw.strip().strip(".।")
        if not seg:
            continue
        if pincode and pincode in seg:
            continue
        lm = _LANDMARK_PREFIX.match(seg) or None
        if lm:
            landmark = lm.group(2).strip()
            continue
        ls = _LANDMARK_SUFFIX.match(seg)
        if ls:
            landmark = ls.group(1).strip()
            continue
        seg = _PINCODE_LABEL.sub("", seg)
        if landmark is None:  # address parts come before the landmark
            parts.append(seg)
    line1 = ", ".join(parts) if parts and any(_LINE1_HINT.search(p) for p in parts) else None
    return line1, landmark, pincode


def extract_rules(text: str, today_weekday: int, current_language: str | None = None) -> Extraction:
    lang = detect_language(text, current_language)
    e = Extraction(intent="unclear", language=lang)  # type: ignore[arg-type]
    if is_opt_out(text):
        e.intent = "opt_out"
        return e
    if is_abuse(text):
        e.intent = "abuse"
        return e
    if is_discount_request(text):
        e.intent = "discount_request"
        return e
    if _REFUSE.search(text):
        e.intent = "refuse"
        return e
    if _OFF_TOPIC.search(text):
        e.intent = "off_topic"
        return e

    day = extract_day_offset(text, today_weekday)
    slot = extract_slot(text)
    has_pin = bool(_PINCODE.search(text))
    if has_pin or _ADDRESS_WORDS.search(text):
        line1, landmark, pincode = extract_address(text)
        if line1 or landmark or pincode:
            e.intent = "address_change"
            e.line1, e.landmark, e.pincode = line1, landmark, pincode
            return e
    if _PAY_ONLINE.search(text) and day is None:
        e.intent = "pay_online"
        return e
    if day is not None or slot is not None:
        e.intent = "reschedule"
        e.day_offset, e.slot = day, slot  # type: ignore[assignment]
        return e
    if _NO.search(text):
        e.intent = "confirm_no"
        return e
    if _YES.search(text):
        e.intent = "confirm_yes"
        return e
    if re.search(r"\b(want|chahiye)\b|चाहिए|வேண்டும்", text, re.I):
        e.intent = "reschedule"  # "yes I want it" without a day: ask for the day
        return e
    if len(text.split()) >= 3:
        e.intent = "off_topic"
    return e
