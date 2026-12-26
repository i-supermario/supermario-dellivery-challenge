"""LLM-worded replies: the checker, the privacy rules, and the template fallback."""

import re

import pytest

from app import conversations as svc
from app.config import Settings
from app.db import Event
from app.llm import RulesProvider, Usage, get_provider
from app.phrasing import Facts, check, get_completer, phrase
from tests.conftest import MONDAY_10AM, make_ndr

FACTS = Facts("Plum", 499, "CUSTOMER_NOT_REACHABLE", "1800-419-0000")
REF = "Please confirm: we will deliver on Tue, 22 Dec, evening (4-8pm). Is that correct?"


class FakeLLM:
    """Records every prompt; answers with `reword(reference)`."""

    def __init__(self, reword=lambda ref: f"Sure! {ref}"):  # type: ignore[no-untyped-def]
        self.prompts: list[str] = []
        self.reword = reword

    def complete(self, system: str, user: str) -> tuple[str, Usage]:
        self.prompts.append(user)
        reference = re.search(r"REFERENCE: (.*)$", user, re.S).group(1)  # type: ignore[union-attr]
        return self.reword(reference), Usage(10, 5, 0.01, provider="fake")


@pytest.mark.parametrize("candidate, reason", [
    ("We will deliver on Tue, 23 Dec, evening (4-8pm). Is that correct?", "dropped a number"),
    ("We will deliver on Tue, 22 Dec or Wednesday, evening (4-8pm). Okay?", "added a day or month"),
    ("We will deliver on Tue, 22 Dec, morning (4-8pm). Is that correct?", "changed the time slot"),
    ("We will deliver on Tue, 22 Dec, evening (4-8pm), and you get a discount. Okay?", "promise or link"),
    ("We will deliver on Tue, 22 Dec, evening (4-8pm).", "dropped the question"),
    ("हम Tue, 22 Dec, evening (4-8pm) को डिलीवर करेंगे। ठीक है?", "wrong language"),
    ("REFERENCE says Tue, 22 Dec, evening (4-8pm). Is that correct?", "reasoning leaked"),
    ("Tue, 22 Dec, evening (4-8pm) is what the customer wants. Is that correct?", "reasoning leaked"),
    ("Wait, let me fix that.\nWe will deliver on Tue, 22 Dec, evening (4-8pm). Is that correct?", "reasoning leaked"),
])
def test_check_rejects_unsafe_rewrites(candidate: str, reason: str) -> None:
    assert check(candidate, REF, "en", FACTS) == reason


def test_check_accepts_a_faithful_rewrite() -> None:
    assert check("Got it! So that's Tue, 22 Dec, in the evening (4-8pm). All good?", REF, "en", FACTS) is None


def test_the_name_never_reaches_the_llm_and_comes_back() -> None:
    llm = FakeLLM()
    text, _, detail = phrase(llm, "opener", "Hi Ravi, this is Dellivery about your Plum order. When should we come?",
                             "en", "", "friendly", FACTS, private=["Ravi", "Kumar"], keep=["Plum"])
    assert "Ravi" not in llm.prompts[0] and "[[1]]" in llm.prompts[0]
    assert text.startswith("Sure! Hi Ravi,") and detail["result"] == "llm"


@pytest.mark.parametrize("key, reference, customer_text", [
    ("opt_out_confirm", "Okay, you have been unsubscribed.", "STOP"),  # locked wording
    ("unclear", "Sorry, I did not get that. When should we come?", None),  # address turn
    ("ask_day", "Which day for 400001?", "hmm"),  # anything that looks like a pincode
])
def test_locked_replies_and_address_data_never_reach_the_llm(key: str, reference: str, customer_text: str | None) -> None:
    llm = FakeLLM()
    text, usage, _ = phrase(llm, key, reference, "en", customer_text, "friendly", FACTS)
    assert text == reference and usage is None and llm.prompts == []


def test_bad_rewrites_and_llm_errors_send_the_template() -> None:
    def boom(ref: str) -> str:
        raise TimeoutError("slow")

    for llm in (FakeLLM(lambda ref: "Free delivery for you!"), FakeLLM(boom)):
        text, _, detail = phrase(llm, "ask_day", REF, "en", "when?", "friendly", FACTS)
        assert text == REF and detail["result"] == "fallback"


def test_conversation_words_replies_but_not_address_turns(db, fake_tms, deps) -> None:  # type: ignore[no-untyped-def]
    from dataclasses import replace

    llm = FakeLLM()
    d = replace(deps, phraser=llm)
    fake_tms.add_ndr(make_ndr("AWB1", reason="ADDRESS_ISSUE"))
    shipment, _ = svc.upsert_shipment(db, svc.get_or_create_tenant(db, "k"), fake_tms.ndrs["AWB1"])
    db.commit()
    conv, [opener] = svc.start_conversation(db, shipment, MONDAY_10AM, d.settings, llm)
    assert opener.startswith("Sure! Hi Ravi")
    svc.handle_customer_message(db, conv.id, "Flat 302, Shanti Apartments, Sector 21, near SBI ATM, 400001",
                                MONDAY_10AM, d)
    assert len(llm.prompts) == 1  # only the opener: the address turn and its read-back stayed on templates
    assert not any("Shanti" in p or "400001" in p or "Ravi" in p for p in llm.prompts)
    results = [e.detail["result"] for e in db.query(Event).filter(Event.type == "reply_worded")]
    assert results[0] == "llm" and "llm" not in results[1:]


def test_default_provider_falls_back_to_rules_without_a_key() -> None:
    assert isinstance(get_provider(Settings(llm_provider="anthropic", anthropic_api_key="")), RulesProvider)


def test_reply_models_route_each_language_to_its_own_model() -> None:
    from app.phrasing import ByLanguage

    default, tamil = FakeLLM(), FakeLLM()
    router = ByLanguage(default, {"ta": tamil})
    phrase(router, "ask_day", REF, "en", "when?", "friendly", FACTS)
    assert len(default.prompts) == 1 and tamil.prompts == []
    phrase(router, "ask_day", REF, "ta", "எப்போது?", "friendly", FACTS)
    assert len(tamil.prompts) == 1 and len(default.prompts) == 1


def test_reply_models_build_openrouter_clients_only_with_a_key() -> None:
    from app.llm import OpenRouterProvider
    from app.phrasing import ByLanguage

    base = dict(llm_provider="rules", reply_models={"ta": "sarvamai/sarvam-m"})
    router = get_completer(Settings(**base, openrouter_api_key="k"), RulesProvider())
    assert isinstance(router, ByLanguage) and router.default is None
    tamil = router.pick("ta")
    assert isinstance(tamil, OpenRouterProvider) and tamil.model == "sarvamai/sarvam-m"
    assert get_completer(Settings(**base, openrouter_api_key=""), RulesProvider()) is None  # no key: plain default


def test_earlier_messages_reach_the_prompt_without_names_or_address_data() -> None:
    llm = FakeLLM()
    earlier = ["Hi Ravi, this is Dellivery about your Plum order.", "So the new address is Flat 3, 400001. Right?",
               "Which day works for you?"]
    phrase(llm, "ask_slot", "Great, Tue, 22 Dec it is. Morning, afternoon or evening?", "en", "tue", "friendly", FACTS,
           private=["Ravi"], earlier=earlier)
    line = next(ln for ln in llm.prompts[0].splitlines() if ln.startswith("EARLIER:"))
    assert "[name], this is Dellivery" in line and "Which day works" in line
    assert "Ravi" not in line and "400001" not in line


def test_booking_confirmation_is_worded(db, fake_tms, deps) -> None:  # type: ignore[no-untyped-def]
    from dataclasses import replace

    llm = FakeLLM()
    d = replace(deps, phraser=llm)
    fake_tms.add_ndr(make_ndr("AWB1"))
    shipment, _ = svc.upsert_shipment(db, svc.get_or_create_tenant(db, "k"), fake_tms.ndrs["AWB1"])
    db.commit()
    conv, _ = svc.start_conversation(db, shipment, MONDAY_10AM, d.settings, llm)
    svc.handle_customer_message(db, conv.id, "tomorrow evening", MONDAY_10AM, d)
    [done] = svc.handle_customer_message(db, conv.id, "yes", MONDAY_10AM, d)
    assert done.startswith("Sure! Done!") and fake_tms.writes_for("AWB1")
    assert "EARLIER: " in llm.prompts[-1] and "EARLIER: (none)" not in llm.prompts[-1]


def test_tomorrow_is_allowed_only_when_the_date_is_tomorrow() -> None:
    from datetime import date

    facts = Facts("Plum", 499, "CUSTOMER_NOT_REACHABLE", "1800-419-0000", today=date(2026, 12, 21))  # a Monday
    ok = "Done! See you tomorrow, Tue, 22 Dec, evening (4-8pm). Okay?"
    assert check(ok, REF, "en", facts) is None
    facts.today = date(2026, 12, 20)  # then 22 Dec is the day after tomorrow
    assert check(ok, REF, "en", facts) == "added today/tomorrow"


@pytest.mark.parametrize("candidate", ["ग्राहक का सवाल है कि कॉल होगा या नहीं। बुक कर दूँ?",
                                       "வாடிக்கையாளர் கேட்கிறார். புக் பண்ணலாமா?"])
def test_check_rejects_notes_about_the_customer_in_hindi_and_tamil(candidate: str) -> None:
    lang = "hi" if "ग" in candidate else "ta"
    assert check(candidate, "बुक कर दूँ?" if lang == "hi" else "புக் பண்ணலாமா?", lang) == "reasoning leaked"
