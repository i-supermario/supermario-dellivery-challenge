"""Brand settings: defaults in code, per-brand overrides in the DB, edited through the ops API."""

from app.brands import DEFAULT, get_brand_config
from tests.test_api import say, start


def login(client):
    assert client.post("/api/auth/login", json={"username": "ops", "password": "secret"}).status_code == 200


def test_brand_api_needs_login(client):
    assert client.get("/api/ops/brands").status_code == 401
    assert client.put("/api/ops/brands/Plum", json={"tone": "formal"}).status_code == 401


def test_save_list_and_reset_a_brand(client, db):
    login(client)
    assert get_brand_config(db, "Lenskart Lite") == DEFAULT  # not configured: defaults

    r = client.put("/api/ops/brands/Lenskart Lite", json={"tone": "formal", "languages": ["en", "hi", "en"]})
    assert r.status_code == 200, r.text
    saved = r.json()
    assert saved["allowed_actions"] is None and saved["languages"] == ["en", "hi"] and saved["updated_by"] == "ops"
    assert saved["effective"]["allowed_actions"] == list(DEFAULT.allowed_actions)  # null field: default applies

    listed = client.get("/api/ops/brands").json()
    assert [b["brand"] for b in listed["brands"]] == ["Lenskart Lite"]
    assert listed["defaults"]["tone"] == "friendly"
    db.expire_all()
    assert get_brand_config(db, "Lenskart Lite").tone == "formal"

    assert client.delete("/api/ops/brands/Lenskart Lite").status_code == 200
    assert client.get("/api/ops/brands").json()["brands"] == []
    assert client.delete("/api/ops/brands/Lenskart Lite").status_code == 404


def test_bad_brand_settings_are_rejected(client):
    login(client)
    for body in ({"tone": "rude"}, {"allowed_actions": ["refund"]}, {"allowed_actions": []}, {"languages": ["fr"]}):
        assert client.put("/api/ops/brands/Plum", json=body).status_code == 422, body


def test_brand_settings_change_what_the_customer_gets(client, fake_tms):
    """Tone picks the greeting, languages fall back to English, and an edit applies from the next message."""
    login(client)
    client.put("/api/ops/brands/Plum", json={"tone": "formal", "languages": ["en"]})
    body = start(client, fake_tms, lang="hi")  # the customer prefers Hindi, the brand only allows English
    assert body["messages"][0]["text"].startswith("Hello Ravi, this is Dellivery, writing about your Plum order.")

    client.put("/api/ops/brands/Plum", json={"allowed_actions": ["address", "rto"]})  # no more re-attempts
    assert say(client, body["conversation_id"], "Please come tomorrow evening")[0].startswith(
        "Sorry, that option is not available for this order.")


def test_unconfigured_brands_seen_in_shipments_are_listed(client, fake_tms):
    start(client, fake_tms, brand="boAt")
    login(client)
    assert client.get("/api/ops/brands").json()["unconfigured"] == ["boAt"]
