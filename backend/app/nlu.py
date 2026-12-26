"""Understanding customer messages.

- `Extraction` is the only thing the LLM is allowed to produce: structured facts, never a reply.
- Guards (opt-out, abuse, discount/refund) are plain rules that run before any LLM call.
- `extract_rules` is a rule-based extractor for the patterns seen in the pilot data. It is the offline
  provider, the fallback when the LLM fails, and the baseline the eval harness compares against.
"""

import re
from datetime import date, timedelta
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
    r"ko|aana|agle|hafte|baje|karna|tumhari|tumhara|hamara|mujhe|humko|ha|bilkul|se|karunga|karungi|dunga|dungi|"
    r"milega|milegi|kuch|bhai|kis|din|karein|karen|kaise|kitne|kitna|mera|meri|mere|iske|uske|isko|usko|badle)\b",
    re.I,
)
# Common English words. Without one, a Roman-script message (an address, "ok", "B-14, Green Park") says
# nothing about the language, so the conversation keeps the language it has.
_ENGLISH = re.compile(
    r"\b(i|i'm|im|i'll|me|my|you|your|we|it|it's|is|am|are|was|were|the|a|an|to|for|of|in|on|at|please|pls|plz|"
    r"can|could|will|would|want|need|deliver|delivery|come|send|bring|not|don't|dont|this|that|what|when|how|why|"
    r"and|or|but|with|from|by|after|instead|tomorrow|today|morning|afternoon|evening|night|day|time|wrong|"
    r"order|cash|pay|sorry|thanks|thank|correct|right|change|make|give|missed|call|travelling|traveling|home)\b",
    re.I,
)


# Tamil in Roman script ("Tanglish"): reply in Tamil script.
_TANGLISH = re.compile(
    r"\b(naalai|nalaiku|naalaikku|nalaikku|indru|innaiku|kaalai|madhiyam|mathiyam|saayangalam|sayangalam|maalai|"
    r"venam|venaam|vendam|vendaam|pannala|pannalai|vaanga|vanga|anuppunga|seri|sari|illa|illai|enna|romba)\b",
    re.I,
)


def detect_script_language(text: str) -> str | None:
    """Confident language from the script alone (Devanagari -> hi, Tamil -> ta)."""
    if _TAMIL.search(text):
        return "ta"
    if _DEVANAGARI.search(text):
        return "hi"
    return None


def detect_language(text: str, current: str | None = None, llm_language: str | None = None) -> str:
    """Script, then keyword lists. An LLM's reading fills the gap only when the lists find no Hinglish/Tamil and
    fewer than 2 common English words ("Delivery boy ka number de do"); it never overrides clear signals."""
    script = detect_script_language(text)
    if script:
        return script
    words = re.findall(r"[a-zA-Z]+", text)
    if not words:
        return current or "en"
    # A short Roman-script ack ("ok", "yes") from a Hindi/Tamil-script customer should not flip the language.
    if current in ("hi", "ta") and len(words) < 3:
        return current
    if _TANGLISH.search(text):
        return "ta"
    if _HINGLISH.search(text):
        return "hinglish"
    if llm_language and len(words) >= 3 and len(_ENGLISH.findall(text)) < 2:
        return "hinglish" if llm_language == "hi" else llm_language  # Roman-script Hindi is Hinglish
    return "en" if current is None or _ENGLISH.search(text) else current


# ---------------------------------------------------------------------------
# Guards (run before the LLM, no exceptions)
# ---------------------------------------------------------------------------
_OPT_OUT_EXACT = re.compile(
    r"^\s*(stop|stop all|unsubscribe|opt out|optout|रुको|बंद करो|बंद|நிறுத்து|நிறுத்துங்கள்)\s*[.!।]*\s*$", re.I
)
_OPT_OUT_PHRASE = re.compile(
    r"(\bstop\b.*\b(message|messages|messaging|msg|sending|texting|bhejna|bhejo|band|contact|whatsapp)\b)|"
    r"(\b(message|messages|msg|sms)\b.*\b(mat (bhejo|bhejna|bhejiye|karo|karna|kijiye|kariye|karein)|band karo|bhejna band)\b)|"
    r"\bunsubscribe\b|\b(don'?t|do not|never) (ever )?(message|text|contact|msg) me\b|"
    r"(मैसेज|संदेश).*(मत भेज|मत कर|मत की|बंद कर)|(மெசேஜ்|செய்தி).*(அனுப்ப வேண்டாம்|அனுப்பாத|நிறுத்து)",
    re.I,
)
_ABUSE = re.compile(
    r"\b(idiot|idiots|stupid|useless|nonsense|bloody|shut up|go to hell|worst company|fool|bastard|"
    r"pagal|bekaar|bekar|bakwas|dimaag mat khao|ullu|kamina|kamine|gadha|chor|chors|shit|bullshit|madarchod|behenchod|bhenchod)\b|"
    r"\bfu+c?k\w*|\bf\*+k\w*|\bchutiy\w*|\bbhosd\w*|चूतिया|मादरचोद|बहनचोद|भेनचोद|"
    r"पागल|बेकार|बकवास|परेशान मत|दिमाग मत|பயனற்ற|தொல்லை|முட்டாள்|மடையன்",
    re.I,
)
_DISCOUNT = re.compile(
    r"\b(discount|refund|cashback|free delivery|chhoot|chhut|offer do|paisa wapas|paise wapas)\b|\d+\s*%|"
    r"छूट|रिफंड|रिफ़ंड|डिस्काउंट|पैसे वापस|தள்ளுபடி|டிஸ்கவுண்ட்|ரீஃபண்ட்|பணத்தை(?:த்)?\s*திருப்பி|பணம் திரும்ப",
    re.I,
)


def is_opt_out(text: str) -> bool:
    return bool(_OPT_OUT_EXACT.match(text) or _OPT_OUT_PHRASE.search(text))


def is_abuse(text: str) -> bool:
    return bool(_ABUSE.search(text))


def is_discount_request(text: str) -> bool:
    return bool(_DISCOUNT.search(text))


_PROMISE_WORDS = re.compile(r"discount|refund|cashback|free delivery|\d+\s*%\s*off|छूट|रिफ़ंड|रिफंड|डिस्काउंट|कैशबैक|தள்ளுபடி|பணத்திருப்ப", re.I)
_NEGATION = re.compile(r"not able|cannot|can't|unable|nahi de sakt[ae]|नहीं दे सकत[ाे]|இயலாது|முடியாது", re.I)


def contains_promise(text: str) -> bool:
    """True if an outgoing message mentions a refund/discount without refusing it."""
    return bool(_PROMISE_WORDS.search(text)) and not _NEGATION.search(text)


# ---------------------------------------------------------------------------
# Rule-based extraction
# ---------------------------------------------------------------------------
_NOT_DEV = r"(?<![\u0900-\u097F])"  # Hindi word start (\b does not work well for Devanagari)
_DAY2 = re.compile(r"\bday after\b|\bparso\b|\bparson\b|" + _NOT_DEV + r"परसों|நாளை\s*மறுநாள்", re.I)
_DAY1 = re.compile(r"\btomorrow\b|\btmrw\b|\bkal\b|\bn(?:aa|a)la(?:i|iku|ikku)\b|" + _NOT_DEV + r"कल(?![\u0900-\u097F])|நாளை", re.I)
_DAY0 = re.compile(r"\btoday\b|\baaj\b|\bindru\b|\binnaiku\b|" + _NOT_DEV + r"आज|இன்று|இன்னைக்கு", re.I)
_WEEKDAY_WORDS = [
    r"monday|somvaa?r|सोमवार|திங்கள்", r"tuesday|mangalvaa?r|मंगलवार|செவ்வாய்", r"wednesday|budhvaa?r|बुधवार|புதன்",
    r"thursday|guruvaa?r|गुरुवार|வியாழன்", r"friday|shukravaa?r|शुक्रवार|வெள்ளி", r"saturday|shanivaa?r|शनिवार|சனி",
    r"sunday|ravivaa?r|itvaa?r|रविवार|इतवार|ஞாயிறு",
]
_NEXT_WEEK = re.compile(r"next week|agle hafte|agle week|अगले हफ्ते|अगले सप्ताह|அடுத்த வாரம்", re.I)
_DAY_WORD = r"(?:today|tomorrow|tmrw|kal|aaj|parso|monday|tuesday|wednesday|thursday|friday|saturday)"
# "not tomorrow" / "kal nahi": a day the customer rules out must not be picked.
_NEGATED_DAY = re.compile(
    rf"\b(?:not|nahi|nahin|can'?t do|cannot do)\s+{_DAY_WORD}\b|\b{_DAY_WORD}\s+(?:nahi|nahin|nhi)\b", re.I
)
_NUM_WORDS = {"one": 1, "two": 2, "three": 3, "ek": 1, "do": 2, "teen": 3}
_IN_N_DAYS = re.compile(
    r"\b(?:in|after)\s+(\d|one|two|three)\s+days?\b|\b(\d|ek|do|teen)\s+din\s+(?:baad|bad|mein)\b|"
    r"(\d)\s*दिन\s*(?:बाद|में)", re.I,
)
_MONTHS = ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec")
# "24th", "25 dec", "on 24", "24 tarikh". A bare number is too ambiguous (flat numbers, amounts).
_CAL_DATE = re.compile(
    r"\b(\d{1,2})(?:st|nd|rd|th)\b|\b(\d{1,2})\s*(?:" + "|".join(_MONTHS) + r")[a-z]*\b|"
    r"\b(?:on|date)\s+(\d{1,2})\b(?!\s*(?:am|pm|baje|:))|\b(\d{1,2})\s*(?:tarikh|tareekh|tarik)\b|(\d{1,2})\s*तारीख",
    re.I,
)
_SLOTS = [
    ("evening", re.compile(r"\bevening\b|\bshaam\b|\bsham\b|\bnight\b|\bsaa?yangalam\b|\bmaalai\b|शाम|மாலை|சாயங்காலம்", re.I)),
    ("afternoon", re.compile(r"\bafternoon\b|\bnoon\b|\bdopahar\b|\bdopehar\b|\bma(?:dh|th)iyam\b|दोपहर|மதியம்", re.I)),
    ("morning", re.compile(r"\bmorning\b|\bsubah\b|\bsubha\b|\bkaalai\b|सुबह|காலை", re.I)),
]
_PAY_ONLINE = re.compile(
    r"\bonline\b|\bupi\b|\bgpay\b|\bphonepe\b|\bpaytm\b|\bprepaid\b|payment link|\b(pay|payment)\b.*\b(link|now|online|card|advance)\b|\bnet ?banking\b|"
    r"ऑनलाइन|भुगतान|ஆன்லைன|செலுத்த",
    re.I,
)
_REFUSE = re.compile(
    r"never ordered|not ordered|didn'?t order|did not order|\bcancel\b|\brefuse[ds]?\b|return it|send it back|"
    r"order (hi )?nahi kiya|not my order|mera order nahi|order pannal|return (kar|karo|kardo|it|this|the)\b|wapas le|ऑर्डर नहीं किया|रद्द|वापस ले|कैंसल|कैन्सल|कैंसिल|ஆர்டர் செய்யவில்லை|ரத்து|கேன்சல்",
    re.I,
)
# "Don't want/need it" also appears in "don't need it today, come tomorrow": a day mentioned wins.
_REFUSE_WEAK = re.compile(
    r"don'?t want|do not want|no longer want|don'?t need|do not need|not needed|no need|not interested|"
    r"nahi chahiye|nahin chahiye|nhi chahiye|nahi lena|nahin lena|nhi lena|nahi lunga|nahi lungi|"
    r"नहीं चाहिए|नहीं लेना|जरूरत नहीं|ज़रूरत नहीं|வேண்டாம்|தேவையில்லை|\bve(?:n|nd)aa?m\b",
    re.I,
)
_AGAIN = re.compile(
    r"\b(come|deliver|send|try|bring|attempt)\b.*\bagain\b|\bre-?attempt|\bre-?deliver|\bdobara\b|\b(phir|fir) se\b|"
    r"फिर से|दोबारा|மீண்டும்",
    re.I,
)
# "I wasn't home" / "phone was off": the customer explains the missed delivery, so they still want it.
_ABSENT = re.compile(
    r"travell?ing|\bnot (at )?home\b|\bwasn'?t (at )?home\b|\bwas (out|away|busy)\b|missed (the|your) call|"
    r"ghar (pe|par) nahi|phone band|phone off|office mein tha|bahar tha|"
    r"घर पर नहीं|फ़ोन बंद|फोन बंद|बाहर था|வீட்டில் இல்லை|போன் எடுக்கவில்லை|ஊரில் இல்லை",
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
_SPACED_PIN = re.compile(r"(?<!\d)([1-9]\d{2})[ -](\d{3})(?!\d)")
_ADDRESS_INTRO_SEG = re.compile(r"address|\bpata\b|पता|முகவரி|wrong|galat|गलत|தவறு", re.I)
def looks_like_address(text: str) -> bool:
    """A pincode-like number or an address word: the message may hold address data (never sent to an LLM)."""
    return bool(_PINCODE.search(_SPACED_PIN.sub(r"\1\2", text)) or _ADDRESS_WORDS.search(text))


_PINCODE_LABEL = re.compile(r"^(pincode|pin code|pin|पिनकोड|பின்கோடு)\s*", re.I)


def _calendar_offset(day: int, today: date) -> int | None:
    """Days from today to the next date with this day of the month."""
    for ahead in range(32):
        if (today + timedelta(days=ahead)).day == day:
            return ahead
    return None


_UNTIL = re.compile(r"\b(till|until|tak)\b|तक|வரை", re.I)
_AFTER = re.compile(r"\b(after|baad)\b|बाद|பிறகு|அப்புறம்", re.I)


def extract_day_offset(text: str, today: date) -> int | None:
    day = _day_offset(text, today)
    if day is not None and _UNTIL.search(text) and _AFTER.search(text):
        return day + 1  # "away till Tuesday, come after that" means Wednesday
    return day


def _day_offset(text: str, today: date) -> int | None:
    text = _NEGATED_DAY.sub(" ", text)
    if _NEXT_WEEK.search(text):
        return 7  # outside the window: the agent offers the valid days
    m = _IN_N_DAYS.search(text)
    if m:
        n = next(g for g in m.groups() if g)
        return int(n) if n.isdigit() else _NUM_WORDS[n.lower()]
    m = _CAL_DATE.search(text)
    if m and 1 <= int(day := next(g for g in m.groups() if g)) <= 31:
        return _calendar_offset(int(day), today)
    if _DAY2.search(text):
        return 2
    if _DAY1.search(text):
        return 1
    if _DAY0.search(text):
        return 0
    for wd, pattern in enumerate(_WEEKDAY_WORDS):
        if re.search(pattern, text, re.I):
            return (wd - today.weekday()) % 7 or 7
    return None


_CLOCK = re.compile(r"\b(\d{1,2})(?::[0-5]\d)?\s*(am|pm|a\.m\.?|p\.m\.?)(?!\w)", re.I)
_BAJE = re.compile(r"\b(\d{1,2})(?::[0-5]\d)?\s*(?:baje|बजे|மணி)", re.I)


def _slot_for_hour(hour: int) -> str | None:
    if 0 <= hour < 12:
        return "morning"
    if hour < 16:
        return "afternoon"
    return "evening" if hour < 24 else None


def extract_slot(text: str) -> str | None:
    for slot, pattern in _SLOTS:
        if pattern.search(text):
            return slot
    m = _CLOCK.search(text)
    if m:
        h = int(m.group(1)) % 12
        return _slot_for_hour(h + 12 if m.group(2).lower().startswith("p") else h)
    m = _BAJE.search(text)
    if m:  # no am/pm: people mean daytime hours, so 1-7 is afternoon/evening
        h = int(m.group(1))
        return _slot_for_hour(h + 12 if 1 <= h <= 7 else h)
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
    body = re.sub(r"^[^\d:,]{1,40}:\s*", "", body)  # "पता है: ...", "என் முகவரி: ..."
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
        if not parts and not re.search(r"\d", seg) and _ADDRESS_INTRO_SEG.search(seg):
            continue  # "my address is wrong, flat 302, ..."
        if landmark is None:  # address parts come before the landmark
            parts.append(seg)
    line1 = ", ".join(parts) if parts and any(_LINE1_HINT.search(p) for p in parts) else None
    return line1, landmark, pincode


def extract_rules(text: str, today: date, current_language: str | None = None) -> Extraction:
    text = _SPACED_PIN.sub(r"\1\2", text)  # "400 001" -> "400001"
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
    day = extract_day_offset(text, today)
    slot = extract_slot(text)
    if _REFUSE_WEAK.search(text) and day is None and slot is None:
        e.intent = "refuse"
        return e
    if _OFF_TOPIC.search(text):
        e.intent = "off_topic"
        return e

    has_pin = bool(_PINCODE.search(text))
    if has_pin or _ADDRESS_WORDS.search(text):
        line1, landmark, pincode = extract_address(text)
        if line1 or landmark or pincode or (_ADDRESS_INTRO_SEG.search(text) and not _NO.search(text)):  # "address is wrong"
            e.intent = "address_change"
            e.line1, e.landmark, e.pincode = line1, landmark, pincode
            return e
    if _PAY_ONLINE.search(text) and day is None:
        e.intent = "pay_online"
        return e
    if day is not None or slot is not None or _AGAIN.search(text):
        e.intent = "reschedule"
        e.day_offset, e.slot = day, slot  # type: ignore[assignment]
        return e
    if _NO.search(text):
        e.intent = "confirm_no"
        return e
    if _YES.search(text):
        e.intent = "confirm_yes"
        return e
    if re.search(r"\b(want|chahiye)\b|चाहिए|வேண்டும்", text, re.I) or _ABSENT.search(text):
        e.intent = "reschedule"  # "yes I want it" / "I wasn't home" without a day: ask for the day
        return e
    if len(text.split()) >= 3:
        e.intent = "off_topic"
    return e
