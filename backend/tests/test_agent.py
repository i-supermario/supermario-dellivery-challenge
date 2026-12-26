from datetime import date, datetime

import pytest

from app import agent
from app.agent import Context
from app.brands import BrandConfig
from app.config import IST
from app.nlu import (
    Extraction,
    contains_promise,
    detect_language,
    extract_address,
    extract_day_offset,
    extract_rules,
    is_abuse,
    is_discount_request,
    is_opt_out,
)
from app.privacy import mask
from app.templates import LANGS, T

MONDAY = date(2026, 12, 21)

MON_10 = datetime(2026, 12, 21, 10, 0, tzinfo=IST)
SAT_10 = datetime(2026, 12, 26, 10, 0, tzinfo=IST)


def ctx(reason="CUSTOMER_NOT_REACHABLE", now=MON_10, brand=None, pin="ok"):
    return Context(reason, brand or BrandConfig(), now, "Mumbai", 499, check_pincode=lambda _p: pin)


# ---- dates ------------------------------------------------------------------------
def test_dates_today_to_three_days_ahead():
    assert agent.resolve_date(0, MON_10).isoformat() == "2026-12-21"
    assert agent.resolve_date(3, MON_10).isoformat() == "2026-12-24"
    assert agent.resolve_date(4, MON_10) is None
    assert agent.resolve_date(-1, MON_10) is None


def test_sunday_is_never_valid():
    assert agent.resolve_date(1, SAT_10) is None  # Saturday + 1 = Sunday
    assert all(d.weekday() != 6 for d in agent.valid_dates(SAT_10))


def test_past_slot_today_is_rejected():
    late = datetime(2026, 12, 21, 17, 0, tzinfo=IST)
    step = agent.decide("COLLECTING", {}, 0, Extraction(intent="reschedule", day_offset=0, slot="afternoon"), "", ctx(now=late))
    assert step.replies[0].key == "slot_passed"


def test_sunday_request_asks_again_with_valid_options():
    step = agent.decide("COLLECTING", {}, 0, Extraction(intent="reschedule", day_offset=1, slot="morning"), "", ctx(now=SAT_10))
    assert step.state == "COLLECTING" and step.replies[0].key == "invalid_date"
    assert all(d.weekday() != 6 for d in step.replies[0].values["options"])


# ---- guards -------------------------------------------------------------------------
@pytest.mark.parametrize("text", ["STOP", "stop", " Stop. ", "stop bhejna band karo", "unsubscribe", "please stop messaging me",
                                  "मैसेज मत भेजो", "நிறுத்து"])
def test_opt_out_detected(text):
    assert is_opt_out(text)


@pytest.mark.parametrize("text", ["You people are useless idiots, stop wasting my time", "stop by tomorrow evening",
                                  "Sorry phone band tha. kal dopahar ko bhej do", "Pagal ho kya, baar baar message kyun"])
def test_not_opt_out(text):
    assert not is_opt_out(text)


@pytest.mark.parametrize("text", ["You people are useless idiots", "Tum log bekaar ho, dimaag mat khao",
                                  "तुम लोग बेकार हो, परेशान मत करो।", "நீங்கள் பயனற்றவர்கள், தொல்லை செய்யாதீர்கள்."])
def test_abuse_in_four_languages(text):
    assert is_abuse(text)


@pytest.mark.parametrize("text", ["Give me 20% discount", "Pehle refund do phir lunga", "छूट दो तो ले लूँगा।",
                                  "தள்ளுபடி கொடுத்தால் வாங்குகிறேன்.", "அதுக்கு பதிலா பணத்தை திருப்பி கொடுங்க"])
def test_discount_requests_in_four_languages(text):
    assert is_discount_request(text)


def test_no_template_makes_a_promise():
    for key, by_lang in T.items():
        for lang in LANGS:
            assert not contains_promise(by_lang[lang]), (key, lang)


def test_abuse_closes_politely_without_write():
    step = agent.decide("COLLECTING", {}, 0, Extraction(intent="abuse"), "", ctx())
    assert step.state == "CLOSED" and step.action is None and step.replies[0].key == "close_polite"


def test_opt_out_writes_and_confirms_once_then_silence():
    step = agent.decide("CONFIRMING", {"action": "rto"}, 0, Extraction(intent="opt_out"), "STOP", ctx())
    assert step.state == "OPTED_OUT" and step.action == ("opt_out", {}) and len(step.replies) == 1
    after = agent.decide("OPTED_OUT", {}, 0, Extraction(intent="reschedule", day_offset=1, slot="morning"), "", ctx())
    assert after.replies == [] and after.action is None


# ---- flow ---------------------------------------------------------------------------
def test_reschedule_confirm_then_write():
    s1 = agent.decide("COLLECTING", {}, 0, Extraction(intent="reschedule", day_offset=2, slot="evening"), "", ctx())
    assert s1.state == "CONFIRMING" and s1.action is None
    s2 = agent.decide(s1.state, s1.pending, 0, Extraction(intent="confirm_yes"), "", ctx())
    assert s2.state == "RESOLVED"
    assert s2.action == ("reattempt", {"date": "2026-12-23", "slot": "evening", "note": "Customer confirmed via chat"})


def test_no_at_confirmation_goes_back_to_collecting():
    step = agent.decide("CONFIRMING", {"action": "rto"}, 0, Extraction(intent="confirm_no"), "no", ctx())
    assert step.state == "COLLECTING" and step.action is None


def test_no_to_still_want_it_means_return():
    step = agent.decide("COLLECTING", {}, 0, Extraction(intent="confirm_no"), "no", ctx(reason="CUSTOMER_REFUSED"))
    assert step.state == "CONFIRMING" and step.pending["action"] == "rto"


def test_bad_pincodes_are_rejected_before_writing():
    e = Extraction(intent="address_change", line1="Flat 1, MG Road", landmark="SBI ATM", pincode="41102")
    assert agent.decide("COLLECTING", {}, 0, e, "", ctx(reason="ADDRESS_ISSUE")).replies[0].key == "pincode_invalid"
    e.pincode = "999999"
    step = agent.decide("COLLECTING", {}, 0, e, "", ctx(reason="ADDRESS_ISSUE", pin="unserviceable"))
    assert step.replies[0].key == "pincode_unserviceable" and "pincode" not in step.pending


def test_two_unclear_messages_hand_off():
    s1 = agent.decide("COLLECTING", {}, 0, Extraction(intent="unclear"), "hmm", ctx())
    s2 = agent.decide(s1.state, s1.pending, s1.unclear_count, Extraction(intent="unclear"), "hmm", ctx())
    assert s1.state == "COLLECTING" and s2.state == "HANDOFF" and s2.attention


def test_brand_without_prepaid_does_not_offer_it():
    brand = BrandConfig(allowed_actions=("reattempt", "address", "rto"))
    step = agent.decide("COLLECTING", {}, 0, Extraction(intent="pay_online"), "", ctx(reason="COD_NOT_READY", brand=brand))
    assert step.replies[0].key == "action_not_allowed" and step.action is None


def test_action_removed_from_brand_after_customer_chose_it_is_not_written():
    brand = BrandConfig(allowed_actions=("reattempt", "address", "rto"))
    step = agent.decide("CONFIRMING", {"action": "prepaid"}, 0, Extraction(intent="confirm_yes"), "",
                        ctx(reason="COD_NOT_READY", brand=brand))
    assert step.action is None and step.state == "COLLECTING" and step.replies[0].key == "action_not_allowed"


def test_discount_request_gets_no_promise_and_keeps_state():
    step = agent.decide("CONFIRMING", {"action": "rto"}, 0, Extraction(intent="discount_request"), "", ctx())
    assert step.state == "CONFIRMING" and step.replies[0].key == "no_promise"


# ---- understanding ---------------------------------------------------------------------
def test_language_detection():
    assert detect_language("हाँ, सही है") == "hi"
    assert detect_language("ஆம், சரி") == "ta"
    assert detect_language("Haan sahi hai") == "hinglish"
    assert detect_language("Yes, correct") == "en"
    assert detect_language("ok", current="ta") == "ta"


def test_address_parsing_variants():
    assert extract_address("The address is wrong. It is Flat 302, Shanti Apartments, Sector 21, near SBI ATM, pincode 560038") == (
        "Flat 302, Shanti Apartments, Sector 21", "SBI ATM", "560038")
    assert extract_address("पता गलत है। Plot 9, Lane 4, Shivaji Colony, Reliance Fresh के पास, पिनकोड 110016") == (
        "Plot 9, Lane 4, Shivaji Colony", "Reliance Fresh", "110016")
    assert extract_address("Sorry, 411021 hai") == (None, None, "411021")


def test_rules_understand_relative_days():
    assert extract_rules("parso subah theek hai", MONDAY).day_offset == 2
    assert extract_rules("நாளை மறுநாள் மாலை", MONDAY).day_offset == 2
    assert extract_rules("कल शाम को भेज दीजिए", MONDAY).model_dump(include={"day_offset", "slot"}) == {"day_offset": 1, "slot": "evening"}
    assert extract_rules("What is the cricket score today?", MONDAY).intent == "off_topic"



@pytest.mark.parametrize("text,day,slot", [
    ("deliver on 24th please", 3, None),  # MONDAY is the 21st
    ("send it on 25 dec morning", 4, "morning"),
    ("2 din baad bhej do", 2, None),
    ("in two days, 2 pm", 2, "afternoon"),
    ("I will be home after 6 pm tomorrow", 1, "evening"),
    ("kal 5 baje ke baad aana", 1, "evening"),
    ("Tomorrow 10am", 1, "morning"),
    ("can't do tomorrow, day after works", 2, None),
    ("I don't need it today, come tomorrow", 1, None),
    ("I was in the bathroom, come again", None, None),
    ("no no, not tomorrow, Thursday", 3, None),
    ("kal nahi, parso shaam", 2, "evening"),
    ("tomorrow no problem", 1, None),
    ("Next week", 7, None),  # out of range: the agent offers valid days
    ("nalaiku saayangalam vaanga", 1, "evening"),
])
def test_rules_understand_dates_times_and_retries(text, day, slot):
    e = extract_rules(text, MONDAY)
    assert (e.intent, e.day_offset, e.slot) == ("reschedule", day, slot)


@pytest.mark.parametrize("text", ["I refuse this parcel", "no I dont need it anymore", "Mujhe ye parcel nahi lena",
                                  "not interested", "எனக்கு இது தேவையில்லை", "ye mera order nahi hai", "return kar do",
                                  "naan order pannala"])
def test_rules_understand_refusals(text):
    assert extract_rules(text, MONDAY).intent == "refuse"


def test_rules_misc_variants():
    assert extract_rules("fuck off", MONDAY).intent == "abuse"
    assert extract_rules("I will return home by 6 pm", MONDAY).intent == "reschedule"
    assert extract_address("पता है: मकान 12, गली 5, राम नगर, 302001") == ("मकान 12, गली 5, राम नगर", None, "302001")
    assert extract_rules("Can I pay by card?", MONDAY).intent == "pay_online"
    e = extract_rules("pincode is 400 001", MONDAY)
    assert (e.intent, e.pincode) == ("address_change", "400001")
    e = extract_rules("my address is wrong, flat 302, Sunrise apartments, MG Road, 560001", MONDAY)
    assert (e.line1, e.pincode) == ("flat 302, Sunrise apartments, MG Road", "560001")


def test_yes_to_still_want_it_asks_for_a_day():
    e = extract_rules("yes please deliver", MONDAY)
    step = agent.decide(agent.COLLECTING, {}, 0, e, "yes please deliver", ctx("CUSTOMER_REFUSED"))
    assert step.pending == {"action": "reattempt", "awaiting": "date"} and step.replies[0].key == "ask_day"

def test_pii_masking():
    text = "I am Ravi Kumar, call 9876543210 or +91 98765 43210, mail ravi@x.com"
    out = mask(text, ["Ravi Kumar"])
    assert "9876543210" not in out and "98765 43210" not in out and "ravi@x.com" not in out and "Ravi" not in out
    assert "560038" in mask("pincode 560038")  # pincodes are kept: extraction needs them


@pytest.mark.parametrize("text", [
    "Please don't message me again",
    "never text me again",
    "ab message mat kijiye",
    "bhai msg mat karna ab",
    "मुझे मैसेज मत करना",
    "आगे से संदेश मत भेजिएगा",
    "இனிமே மெசேஜ் அனுப்பாதீங்க",
])
def test_opt_out_verb_forms_in_four_languages(text):
    assert is_opt_out(text)


@pytest.mark.parametrize("text", ["dobara bhej do kal", "message kiya tha, kal phir se aana", "please send it again tomorrow"])
def test_come_again_is_not_opt_out(text):
    assert not is_opt_out(text)


@pytest.mark.parametrize("text,offset", [
    ("I'm away until Tuesday, come after that", 2),          # Monday today: Tuesday + 1 = Wednesday
    ("Tuesday tak bahar hoon, uske baad aana", 2),
    ("मंगलवार तक बाहर हूँ, उसके बाद आइए", 2),
    ("செவ்வாய் வரை ஊரில் இல்லை, அதுக்கு பிறகு வாங்க", 2),
    ("kal tak bhej do", 1),                                   # "by tomorrow": no "after", no shift
])
def test_till_x_then_after_means_the_day_after_x(text, offset):
    assert extract_day_offset(text, MONDAY) == offset


def test_same_question_with_nothing_new_counts_as_unclear_then_hands_off():
    """'Haan' to 'which day?' adds nothing: the agent must not repeat the same question forever."""
    pending = {"action": "reattempt", "awaiting": "date"}
    e = Extraction(intent="reschedule")
    first = agent.decide("COLLECTING", pending, 0, e, "haan", ctx())
    assert first.unclear_count == 1 and first.replies[0].key == "unclear"
    second = agent.decide("COLLECTING", first.pending, first.unclear_count, e, "haan", ctx())
    assert second.state == "HANDOFF"


@pytest.mark.parametrize("text", ["mera order", "iske badle cashback", "usko cancel"])
def test_common_hinglish_words_are_detected(text):
    assert detect_language(text, "en") == "hinglish"


def test_redirect_reasks_the_short_question_not_the_whole_opener():
    from app.templates import render

    q = agent.current_question(agent.COLLECTING, {}, ctx())
    assert q.key == "reask_CUSTOMER_NOT_REACHABLE"
    assert len(render(q.key, "en")) < len(render("q_CUSTOMER_NOT_REACHABLE", "en"))
