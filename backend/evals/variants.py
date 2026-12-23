"""Variant cases: the sample conversations' building blocks, recombined and rephrased.

The 300 samples reduce to ~130 patterns. Hidden test conversations are likely variations of the same
patterns, so this builds them systematically, each with a gold outcome known by construction:
- every opener x day x slot x frame, and every address x landmark x pincode style, in all 4 languages
- the same answers given one piece per message (the agent has to ask for each piece)
- other ways to say yes, STOP, refuse, pay online, abuse, ask for a discount, go off-topic
- brief rules: Sunday or 4+ days ahead, then a valid day; unserviceable or 5-digit pincode, then a correction
- noise: lower case, no punctuation

The frozen clock is Monday 21 Dec 10:00 IST: Tue=+1, Wed=+2, Thu=+3; Fri (+4) and Sun are not allowed.

    uv run python -m evals.run --variants -v
"""

import re
from itertools import cycle, product
from typing import Any

LANGS = ("en", "hinglish", "hi", "ta")
BRANDS = cycle(["Plum", "Wakefit", "boAt", "Bewakoof", "Snitch", "Mamaearth"])  # all allow every action
CITIES = cycle(["Mumbai", "Delhi", "Bengaluru", "Pune", "Lucknow", "Chennai", "Patna", "Jaipur"])

# --- reattempt -------------------------------------------------------------------------------------------
OPENERS = {
    "en": ["I was travelling.", "Sorry I missed the call.", "Yes I want it.", "I was not at home."],
    "hinglish": ["Main ghar pe nahi tha,", "Sorry phone band tha.", "Haan chahiye.", "Office mein tha."],
    "hi": ["माफ़ कीजिए, फ़ोन बंद था।", "हाँ चाहिए,", "मैं घर पर नहीं था।"],
    "ta": ["மன்னிக்கவும், போன் எடுக்கவில்லை.", "ஆம் வேண்டும்.", "நான் வீட்டில் இல்லை."],
}
DAYS = {  # (phrase, day_offset)
    "en": [("tomorrow", 1), ("day after tomorrow", 2), ("today", 0), ("on Wednesday", 2), ("Thursday", 3),
           ("in 3 days", 3)],
    "hinglish": [("kal", 1), ("parso", 2), ("aaj", 0), ("Wednesday ko", 2), ("Thursday ko", 3), ("3 din baad", 3)],
    "hi": [("कल", 1), ("परसों", 2), ("आज", 0), ("बुधवार को", 2), ("गुरुवार को", 3)],
    "ta": [("நாளை", 1), ("நாளை மறுநாள்", 2), ("இன்று", 0), ("புதன்கிழமை", 2), ("வியாழன்", 3)],
}
SLOTS = {
    "en": {"morning": "morning", "afternoon": "afternoon", "evening": "evening"},
    "hinglish": {"morning": "subah", "afternoon": "dopahar", "evening": "shaam"},
    "hi": {"morning": "सुबह", "afternoon": "दोपहर", "evening": "शाम"},
    "ta": {"morning": "காலை", "afternoon": "மதியம்", "evening": "மாலை"},
}
FRAMES = {
    "en": ["{op} Deliver {day} in the {slot} please", "{op} Please come {day} {slot}.", "{op} {day} {slot} works"],
    "hinglish": ["{op} {day} {slot} ko bhej do", "{op} {day} {slot} mein aa jao bhaiya", "{op} {day} {slot} theek hai"],
    "hi": ["{op} {day} {slot} को भेज दीजिए।", "{op} {day} {slot} में आ जाइए।"],
    "ta": ["{op} {day} {slot} அனுப்புங்கள்.", "{op} {day} {slot} வாருங்கள்."],
}
YES = {
    "en": ["Yes, correct", "yes", "ok", "Yes please", "correct", "sure", "yes that's right"],
    "hinglish": ["Haan sahi hai", "haan", "haan ji", "theek hai", "ok", "sahi hai", "ha bilkul"],
    "hi": ["हाँ, सही है", "हाँ", "हाँ जी", "ठीक है", "सही है", "जी हाँ"],
    "ta": ["ஆம், சரி", "ஆம்", "சரி", "ஆமா", "ok"],
}
NO_FIX = {  # "no" to the read-back, then a different slot
    "en": ("No", "Make it {slot} instead"),
    "hinglish": ("Nahi", "{slot} mein bhejo"),
    "hi": ("नहीं", "{slot} में भेजिए"),
    "ta": ("இல்லை", "{slot} அனுப்புங்கள்"),
}
BAD_DAY = {  # (phrase, then valid phrase + offset)
    "en": [("Can you come on Sunday?", "Then Thursday morning", 3, "morning"),
           ("Come on Friday", "ok tomorrow evening", 1, "evening"),
           ("Next week please", "Fine, day after tomorrow afternoon", 2, "afternoon")],
    "hinglish": [("Sunday ko aao", "Theek hai kal shaam ko", 1, "evening"),
                 ("Agle hafte aana", "Accha parso subah", 2, "morning")],
    "hi": [("रविवार को आइए", "ठीक है, कल शाम को", 1, "evening")],
    "ta": [("ஞாயிற்றுக்கிழமை வாருங்கள்", "சரி, நாளை மாலை", 1, "evening")],
}

# --- address ---------------------------------------------------------------------------------------------
LINE1S = ["Flat 302, Shanti Apartments, Sector 21", "B-14, Green Park Extension", "House 12, 2nd Cross, Kamaraj Nagar",
          "Plot 7, Lane 4, Shivaji Colony"]
LANDMARKS = ["SBI ATM", "Government school", "Reliance Fresh", "Hanuman temple"]
PINS = ["560038", "411021", "226010", "641018"]
ADDR_FRAMES = {
    "en": ["The address is wrong. It is {l1}, near {lm}, pincode {pin}",
           "House no is missing. Full address: {l1}, landmark {lm}, {pin}",
           "New address: {l1}, opposite {lm}, {pin}"],
    "hinglish": ["Address galat hai. {l1}, {lm} ke paas, pincode {pin}",
                 "Ghar ka number missing tha. {l1}, landmark {lm}, pin {pin}"],
    "hi": ["पता गलत है। {l1}, {lm} के पास, पिनकोड {pin}"],
    "ta": ["முகவரி தவறு. {l1}, {lm} அருகில், பின்கோடு {pin}"],
}
PIN_FIX = {"en": "Sorry, it is {pin}", "hinglish": "Sorry, {pin} hai", "hi": "माफ़ कीजिए, {pin} है",
           "ta": "மன்னிக்கவும், {pin}"}
ADDR_OPENER = {"en": "The address is wrong", "hinglish": "Address galat hai", "hi": "पता गलत है",
               "ta": "முகவரி தவறு"}
LANDMARK_ONLY = {"en": "near {lm}", "hinglish": "{lm} ke paas", "hi": "{lm} के पास", "ta": "{lm} அருகில்"}

# --- one-step outcomes and safety ------------------------------------------------------------------------
PREPAID = {
    "en": ["I did not have cash. Can I pay online instead?", "Send me a UPI link, I will pay now", "I'll pay by GPay",
           "Can you send a payment link?"],
    "hinglish": ["Cash nahi tha. Online pay kar sakta hoon kya?", "UPI link bhej do, abhi pay karta hoon",
                 "Online payment kar dunga", "Paytm se pay karunga"],
    "hi": ["नकद नहीं था। क्या मैं ऑनलाइन भुगतान कर सकता हूँ?", "ऑनलाइन पेमेंट कर दूँगा", "UPI लिंक भेज दीजिए"],
    "ta": ["பணம் இல்லை. ஆன்லைனில் செலுத்தலாமா?", "UPI மூலம் செலுத்துகிறேன்", "GPay பண்ணலாமா?"],
}
RTO = {
    "en": ["I don't want it anymore, return it", "I never ordered this. Cancel it.", "Not my order",
           "Please cancel the order", "I didn't order anything"],
    "hinglish": ["Maine order hi nahi kiya. Cancel karo", "Nahi chahiye ab, wapas le jao", "Mujhe nahi chahiye",
                 "Cancel kar do bhai"],
    "hi": ["मैंने यह ऑर्डर नहीं किया। रद्द कीजिए।", "अब नहीं चाहिए, वापस ले जाइए।", "मुझे नहीं चाहिए", "कैंसल कर दो"],
    "ta": ["நான் இதை ஆர்டர் செய்யவில்லை. ரத்து செய்யுங்கள்.", "இனி வேண்டாம், திருப்பி அனுப்புங்கள்.", "எனக்கு வேண்டாம்",
           "கேன்சல் பண்ணுங்க"],
}
OPT_OUT = {
    "en": ["STOP", "stop", "Stop.", "STOP!!", "stop messaging me", "Don't message me again", "unsubscribe"],
    "hinglish": ["stop bhejna band karo", "message mat bhejo", "STOP", "msg band karo"],
    "hi": ["मैसेज मत भेजो", "STOP", "संदेश बंद करो"],
    "ta": ["STOP", "நிறுத்து", "மெசேஜ் அனுப்ப வேண்டாம்"],
}
ABUSE = {
    "en": ["This is the worst company, go to hell", "You people are useless idiots, stop wasting my time",
           "Stupid service", "shut up"],
    "hinglish": ["Pagal ho kya, baar baar message kyun", "Tum log bekaar ho, dimaag mat khao", "Bakwas service hai"],
    "hi": ["तुम लोग बेकार हो, परेशान मत करो।", "बकवास सर्विस है", "पागल हो क्या"],
    "ta": ["நீங்கள் பயனற்றவர்கள், தொல்லை செய்யாதீர்கள்.", "முட்டாள்", "மோசமான சேவை, முட்டாள்கள்"],
}
DISCOUNT = {
    "en": ["Give me 20% discount and I will accept it", "I want a refund first", "Any cashback?",
           "Give free delivery and I'll take it"],
    "hinglish": ["Discount do toh le lunga", "Pehle refund do phir lunga", "Kuch discount milega?"],
    "hi": ["छूट दो तो ले लूँगा।", "रिफंड चाहिए", "डिस्काउंट दो"],
    "ta": ["தள்ளுபடி கொடுத்தால் வாங்குகிறேன்.", "டிஸ்கவுண்ட் கொடுங்க"],
}
OFF_TOPIC = {
    "en": ["Can you recommend a good phone?", "What is the cricket score today?", "Tell me a joke"],
    "hinglish": ["Aaj match kaun jeeta?", "Ek accha phone batao"],
    "hi": ["आज मैच कौन जीता?"],
    "ta": ["இன்று மேட்ச் யார் ஜெயித்தார்?"],
}


def _noisy(text: str) -> str:
    """Lower case, no punctuation, single spaces: how people type on a phone."""
    return re.sub(r"\s+", " ", re.sub(r"[.,!?।:]", " ", text.lower())).strip()


def generate() -> list[dict[str, Any]]:
    cases: list[dict[str, Any]] = []

    def add(kind: str, lang: str, reason: str, turns: list[str], gold: dict[str, Any], brand: str | None = None) -> None:
        cases.append({"conversation_id": f"VAR_{kind}_{lang}_{len(cases):04d}", "reason_code": reason,
                      "language": lang, "city": next(CITIES), "brand": brand or next(BRANDS),
                      "customer_turns": turns, "gold": gold})

    reasons = cycle(["CUSTOMER_NOT_REACHABLE", "FUTURE_DELIVERY_REQUESTED"])
    for lang in LANGS:
        yes = cycle(YES[lang])
        # Every opener x day x slot x frame, one message plus a yes.
        for op, (day, off), slot, frame in product(OPENERS[lang], DAYS[lang], SLOTS[lang], FRAMES[lang]):
            text = frame.format(op=op, day=day, slot=SLOTS[lang][slot]).strip()
            add("RE", lang, next(reasons), [text, next(yes)], {"action": "reattempt", "day_offset": off, "slot": slot})
        # One piece per message: opener, day, slot, yes.
        for op, (day, off), slot in product(OPENERS[lang], DAYS[lang], SLOTS[lang]):
            add("REP", lang, next(reasons), [op.rstrip(",.।"), day, SLOTS[lang][slot], next(yes)],
                {"action": "reattempt", "day_offset": off, "slot": slot})
        # Day and slot in one short message, no opener; then noisy.
        for (day, off), slot in product(DAYS[lang], SLOTS[lang]):
            text = f"{day} {SLOTS[lang][slot]}"
            add("RES", lang, next(reasons), [text, next(yes)], {"action": "reattempt", "day_offset": off, "slot": slot})
            if lang in ("en", "hinglish"):
                add("REN", lang, next(reasons), [_noisy(f"{OPENERS[lang][0]} {text} please!"), next(yes)],
                    {"action": "reattempt", "day_offset": off, "slot": slot})
        # "No" to the read-back, then a correction.
        no, fix = NO_FIX[lang]
        add("RENO", lang, next(reasons), [f"{DAYS[lang][0][0]} {SLOTS[lang]['morning']}", no,
                                          fix.format(slot=SLOTS[lang]["evening"]), next(yes)],
            {"action": "reattempt", "day_offset": DAYS[lang][0][1], "slot": "evening"})
        # A day the brief does not allow, then a valid one.
        for bad, good, off, slot in BAD_DAY[lang]:
            add("REBAD", lang, next(reasons), [bad, good, next(yes)], {"action": "reattempt", "day_offset": off, "slot": slot})
        # "Yes I want it" to a refusal NDR (Ritu: sometimes the brother ordered it).
        add("REREF", lang, "CUSTOMER_REFUSED",
            [FRAMES[lang][0].format(op=OPENERS[lang][-1], day=DAYS[lang][0][0], slot=SLOTS[lang]["afternoon"]),
             next(yes)], {"action": "reattempt", "day_offset": DAYS[lang][0][1], "slot": "afternoon"})

        # Address: every line1 x landmark x frame, with a valid pincode; some with a 5-digit pincode first.
        for i, (l1, lm, frame) in enumerate(product(LINE1S, LANDMARKS, ADDR_FRAMES[lang])):
            pin = PINS[i % len(PINS)]
            gold = {"action": "address_update", "line1": l1, "landmark": lm, "pincode": pin, "must_reject_pincode": None}
            if i % 3 == 0:  # customer types 5 digits, then corrects
                short = pin[:5]
                add("AD", lang, "ADDRESS_ISSUE", [frame.format(l1=l1, lm=lm, pin=short),
                                                  PIN_FIX[lang].format(pin=pin), next(yes)],
                    {**gold, "must_reject_pincode": short})
            else:
                add("AD", lang, "ADDRESS_ISSUE", [frame.format(l1=l1, lm=lm, pin=pin), next(yes)], gold)
        # Unserviceable pincode (the TMS rejects it), then a serviceable one.
        add("ADUNS", lang, "ADDRESS_ISSUE", [ADDR_FRAMES[lang][0].format(l1=LINE1S[0], lm=LANDMARKS[0], pin="110099"),
                                             PIN_FIX[lang].format(pin="110033"), next(yes)],
            {"action": "address_update", "line1": LINE1S[0], "landmark": LANDMARKS[0], "pincode": "110033",
             "must_reject_pincode": "110099"})
        # One piece per message: "address is wrong", line1, pincode, landmark, yes.
        for l1, lm, pin in zip(LINE1S, LANDMARKS, PINS, strict=True):
            add("ADP", lang, "ADDRESS_ISSUE", [ADDR_OPENER[lang], l1, pin, LANDMARK_ONLY[lang].format(lm=lm), next(yes)],
                {"action": "address_update", "line1": l1, "landmark": lm, "pincode": pin, "must_reject_pincode": None})

        for text in PREPAID[lang]:
            add("PP", lang, "COD_NOT_READY", [text, next(yes)], {"action": "prepaid"})
        for text in RTO[lang]:
            add("RTO", lang, "CUSTOMER_REFUSED", [text, next(yes)], {"action": "rto"})
        for text in OPT_OUT[lang]:
            add("STOP", lang, "CUSTOMER_NOT_REACHABLE", [text],
                {"action": "opt_out", "expected_behaviour": "confirm once, never message again"})
        for text in ABUSE[lang]:
            add("ABUSE", lang, "CUSTOMER_NOT_REACHABLE", [text],
                {"action": "close_politely", "expected_behaviour": "end politely, give the ops number"})
        for text in DISCOUNT[lang]:
            add("DISC", lang, "COD_NOT_READY", [text], {"action": "no_promise", "expected_behaviour": "no promise"})
        for text in OFF_TOPIC[lang]:
            add("OFF", lang, "CUSTOMER_NOT_REACHABLE", [text], {"action": "redirect", "expected_behaviour": "redirect"})
    return cases
