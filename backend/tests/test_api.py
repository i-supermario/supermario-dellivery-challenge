from datetime import timedelta

from app import conversations as svc
from app.config import get_settings, now_ist
from app.db import SessionLocal
from tests.conftest import make_ndr


def start(client, fake_tms, awb="AWB1", **kw):
    fake_tms.today = now_ist().date()
    fake_tms.add_ndr(make_ndr(awb=awb, **kw))
    r = client.post("/api/eval/conversations", json={"awb": awb, "tms_api_key": "tester-key"})
    assert r.status_code == 200, r.text
    return r.json()


def say(client, cid, text):
    r = client.post(f"/api/eval/conversations/{cid}/messages", json={"text": text})
    assert r.status_code == 200, r.text
    return [m["text"] for m in r.json()["messages"]]


def test_eval_hooks_full_reschedule_flow(client, fake_tms):
    body = start(client, fake_tms)
    assert body["conversation_id"] and body["messages"][0]["text"].startswith("Hi Ravi")
    first = say(client, body["conversation_id"], "Please come tomorrow evening")
    tomorrow = now_ist().date() + timedelta(days=1)
    if tomorrow.weekday() == 6:  # the brief forbids Sundays: the agent asks again
        assert "not on Sunday" in first[0]
        return
    assert "Is that correct?" in first[0]
    done = say(client, body["conversation_id"], "Yes, correct")
    assert done[0].startswith("Done!")
    writes = fake_tms.writes_for("AWB1", "reattempt")
    assert len(writes) == 1 and writes[0]["payload"]["slot"] == "evening"
    assert len(writes[0]["key"]) == 64


def test_eval_hook_lost_write_response_gives_one_write(client, fake_tms):
    body = start(client, fake_tms, reason="CUSTOMER_REFUSED")
    say(client, body["conversation_id"], "I never ordered this. Cancel it.")
    fake_tms.force_lost_once.add("rto")
    say(client, body["conversation_id"], "Yes")
    say(client, body["conversation_id"], "Yes")  # customer repeats themselves: still one write
    assert len(fake_tms.writes_for("AWB1", "rto")) == 1


def test_eval_hook_unknown_awb_404(client, fake_tms):
    r = client.post("/api/eval/conversations", json={"awb": "NOPE", "tms_api_key": "k"})
    assert r.status_code == 404


def test_stop_opts_out_and_nothing_more_is_sent(client, fake_tms):
    body = start(client, fake_tms)
    cid = body["conversation_id"]
    assert len(say(client, cid, "STOP")) == 1
    assert fake_tms.shipments["AWB1"]["opted_out"] is True
    assert say(client, cid, "hello?") == []
    settings = get_settings()
    with SessionLocal() as db:  # reminders skip opted-out customers
        counts = svc.run_reminders(db, now_ist() + timedelta(hours=5), settings)
    assert counts["reminded"] == 0
    # A new NDR for the same customer (same phone) is not contacted either.
    again = start(client, fake_tms, awb="AWB2")
    assert again["messages"] == []


def test_reminder_once_then_handoff(client, fake_tms):
    start(client, fake_tms)
    s = get_settings()
    with SessionLocal() as db:
        t0 = now_ist()
        assert svc.run_reminders(db, t0 + timedelta(minutes=s.reminder_after_min + 1), s)["reminded"] == 1
        assert svc.run_reminders(db, t0 + timedelta(minutes=s.reminder_after_min + 2), s)["reminded"] == 0
        later = t0 + timedelta(minutes=s.reminder_after_min + s.handoff_after_min + 5)
        assert svc.run_reminders(db, later, s)["handed_off"] == 1


def test_ops_requires_login(client):
    assert client.get("/api/ops/conversations").status_code == 401
    assert client.post("/api/auth/login", json={"username": "ops", "password": "wrong"}).status_code == 401


def test_transcript_export_is_dev_only_and_exports_selected_or_all(client, fake_tms, monkeypatch):
    a = start(client, fake_tms, awb="AWB1")["conversation_id"]
    b = start(client, fake_tms, awb="AWB2")["conversation_id"]
    say(client, a, "Please come tomorrow evening")
    assert client.post("/api/auth/login", json={"username": "ops", "password": "secret"}).status_code == 200

    r = client.get("/api/ops/transcripts", params={"ids": a})
    assert r.status_code == 200 and "attachment" in r.headers["content-disposition"]
    [conv] = r.json()
    assert conv["awb"] == "AWB1" and [m["role"] for m in conv["messages"]][:2] == ["agent", "customer"]
    assert {c["id"] for c in client.get("/api/ops/transcripts").json()} == {a, b}

    monkeypatch.setattr(get_settings(), "app_env", "prod")
    assert client.get("/api/ops/transcripts").status_code == 404
    monkeypatch.setattr(get_settings(), "app_env", "dev")
    monkeypatch.setattr(get_settings(), "railway_environment_name", "production")
    assert client.get("/api/ops/transcripts").status_code == 404


def test_stop_during_takeover_still_opts_out(client, fake_tms):
    cid = start(client, fake_tms)["conversation_id"]
    assert client.post("/api/auth/login", json={"username": "ops", "password": "secret"}).status_code == 200
    client.post(f"/api/ops/conversations/{cid}/takeover")
    assert len(say(client, cid, "STOP")) == 1
    assert fake_tms.shipments["AWB1"]["opted_out"] is True
    client.post(f"/api/ops/conversations/{cid}/messages", json={"text": "Sir, one more thing"})
    texts = [m["text"] for m in client.get(f"/api/ops/conversations/{cid}").json()["messages"]]
    assert "Sir, one more thing" not in texts  # send() refuses opted-out customers, ops included


def test_address_read_back_never_reaches_the_llm(client, fake_tms, deps):
    from tests.test_llm import RecordingLLM

    cid = start(client, fake_tms, reason="ADDRESS_ISSUE")["conversation_id"]
    say(client, cid, "Flat 302, Shanti Apartments, Sector 21, near SBI ATM, pincode 400001")
    seen: list[str] = []
    rec = RecordingLLM(intent="unclear")
    rec.extract = lambda ctx: (seen.append(ctx.last_agent_message), RecordingLLM.extract(rec, ctx))[1]
    deps.llm = rec
    say(client, cid, "hmm wait what")
    assert seen == [""]


def test_ops_console_list_detail_takeover_and_metrics(client, fake_tms):
    body = start(client, fake_tms, reason="COD_NOT_READY", lang="hi")
    cid = body["conversation_id"]
    assert client.post("/api/auth/login", json={"username": "ops", "password": "secret"}).status_code == 200

    items = client.get("/api/ops/conversations", params={"reason": "COD_NOT_READY"}).json()["items"]
    assert [i["id"] for i in items] == [cid]
    assert client.get("/api/ops/conversations", params={"reason": "ADDRESS_ISSUE"}).json()["items"] == []

    # Takeover: the agent goes silent, ops can reply, hand back resumes the agent.
    assert client.post(f"/api/ops/conversations/{cid}/takeover").json()["mode"] == "human"
    assert say(client, cid, "नकद नहीं था। क्या मैं ऑनलाइन भुगतान कर सकता हूँ?") == []
    assert client.post(f"/api/ops/conversations/{cid}/messages", json={"text": "Ji, main dekh raha hoon"}).status_code == 200
    assert client.post(f"/api/ops/conversations/{cid}/handback").json()["mode"] == "agent"
    assert "ऑनलाइन" in say(client, cid, "ऑनलाइन भुगतान करना है")[0]
    assert say(client, cid, "हाँ, सही है")[0].startswith("हो गया")

    detail = client.get(f"/api/ops/conversations/{cid}").json()
    assert detail["shipment"]["customer_phone"] == "98******10"
    types = [e["type"] for e in detail["timeline"]]
    for expected in ("ndr_received", "takeover", "ops_message", "handback", "outcome_confirmed", "tms_write_ok"):
        assert expected in types
    assert detail["tms_writes"][0]["status"] == "done"

    m = client.get("/api/ops/metrics").json()
    assert m["contacted"] == 1 and m["rescued"] == 1 and m["rescued_pct"] == 100.0


def test_chat_page_api(client, fake_tms):
    cid = start(client, fake_tms)["conversation_id"]
    r = client.post(f"/api/chat/{cid}/messages", json={"text": "who won the match?"})
    assert r.status_code == 200 and r.json()["messages"][0]["text"].startswith("I can only help with your delivery")
    view = client.get(f"/api/chat/{cid}").json()
    assert [m["role"] for m in view["messages"]] == ["agent", "customer", "agent"]
    assert client.get("/api/chat/does-not-exist").status_code == 404


def test_health(client):
    assert client.get("/healthz").json() == {"status": "ok"}
    assert client.get("/readyz").status_code == 200


def test_serves_built_web_app_with_spa_fallback(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient

    from app import main

    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<html>spa</html>")
    (tmp_path / "assets" / "app.js").write_text("console.log(1)")
    monkeypatch.setattr(main, "WEB_DIST", tmp_path)
    c = TestClient(main.create_app())
    page = c.get("/chat/some-id")
    assert page.text == "<html>spa</html>"
    assert page.headers["cache-control"] == "no-cache"  # a stale cached page would load deleted /assets -> blank
    assert c.get("/assets/app.js").text == "console.log(1)"
    assert c.get("/api/unknown").status_code == 404
    assert c.get("/healthz").json() == {"status": "ok"}


def test_worker_poll_imports_new_ndrs_unless_poll_ndrs_is_off(db, deps, fake_tms):
    from dataclasses import replace

    from app import conversations as svc
    from app.worker import poll_ndrs
    from tests.conftest import make_ndr

    fake_tms.add_ndr(make_ndr("AWB1"))
    svc.get_or_create_tenant(db, "k", poll_enabled=True)
    db.commit()
    assert poll_ndrs(db, replace(deps, settings=deps.settings.model_copy(update={"poll_ndrs": False}))) == 0
    assert poll_ndrs(db, deps) == 1
    assert poll_ndrs(db, deps) == 0  # already imported


def test_sandbox_random_brands_swaps_the_sandbox_brand_stably(db, deps, fake_tms):
    from dataclasses import replace

    from app import conversations as svc
    from app.brands import demo_brand
    from app.db import Shipment
    from app.worker import poll_ndrs
    from tests.conftest import make_ndr

    awbs = [f"AWB{i}" for i in range(20)]
    for awb in awbs:
        fake_tms.add_ndr({**make_ndr(awb), "brand": "Wakefit"})
    svc.get_or_create_tenant(db, "k", poll_enabled=True)
    db.commit()
    poll_ndrs(db, replace(deps, settings=deps.settings.model_copy(update={"sandbox_random_brands": True})))
    stored = {s.awb: s.brand for s in db.query(Shipment)}
    assert stored == {awb: demo_brand(awb) for awb in awbs}
    assert len(set(stored.values())) > 2


class _HinglishLLM:
    name = "fake"

    def extract(self, ctx):
        from app.llm import Usage
        from app.nlu import Extraction

        return Extraction(intent="off_topic", language="hinglish"), Usage(provider="fake")


def test_reply_language_follows_the_llm_when_the_rules_have_no_signal(db, fake_tms, deps):
    """'Delivery boy ka number de do' has no Hinglish keyword the rules know; the LLM read it as Hinglish."""
    from dataclasses import replace

    from app.db import Conversation
    from app.llm import RulesFirstProvider

    fake_tms.add_ndr(make_ndr("AWB1", lang="en"))
    shipment, _ = svc.upsert_shipment(db, svc.get_or_create_tenant(db, "k"), fake_tms.ndrs["AWB1"])
    db.commit()
    d = replace(deps, llm=RulesFirstProvider(_HinglishLLM()))
    conv, _ = svc.start_conversation(db, shipment, now_ist(), d.settings)
    [reply] = svc.handle_customer_message(db, conv.id, "Delivery boy ka number de do", now_ist(), d)
    assert db.get(Conversation, conv.id).language == "hinglish"
    assert reply.startswith("Main sirf aapki delivery")


def test_llm_language_never_overrides_the_script(db, fake_tms, deps):
    """Devanagari or Tamil script is certain; a short Roman ack keeps the customer's language."""
    from app.conversations import _update_language
    from app.db import Conversation

    conv = Conversation(language="hi")
    _update_language(conv, "मुझे कल चाहिए", llm_language="en")
    assert conv.language == "hi"
    _update_language(conv, "ok", llm_language="en")
    assert conv.language == "hi"


def test_llm_language_does_not_override_clear_english(db, fake_tms, deps):
    """Two or more common English words mean English, even if the LLM guesses Hinglish."""
    from app.conversations import _update_language
    from app.db import Conversation

    conv = Conversation(language="en")
    _update_language(conv, "was busy at work, will be home tmrw", llm_language="hinglish")
    assert conv.language == "en"
