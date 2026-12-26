"""Live smoke test: our eval endpoints + the real TMS sandbox.

    uv run python scripts/smoke.py --base-url https://<deployment>          # creates a fresh sandbox key
    uv run python scripts/smoke.py --base-url http://localhost:8000 --tms-key tms_xxx
    uv run python scripts/smoke.py --base-url inprocess    # run the app inside this script (no server needed)

For each scenario it creates a fresh NDR in the sandbox, plays the customer through
POST /api/eval/conversations[/{id}/messages], then reads the shipment back from the TMS and checks that
the right write happened exactly once. Slow on purpose: the sandbox allows 30 requests/minute per key.
"""

import argparse
import sys
import time
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import httpx

TMS = "https://d2fx6o52qv8n2b.cloudfront.net"


def tomorrow_phrase() -> tuple[str, int]:
    today = datetime.now(ZoneInfo("Asia/Kolkata")).date()
    if (today + timedelta(days=1)).weekday() == 6:
        return "day after tomorrow", 2
    return "tomorrow", 1


def scenarios() -> list[dict]:
    phrase, offset = tomorrow_phrase()
    return [
        {"name": "reattempt-en", "reason": "CUSTOMER_NOT_REACHABLE", "lang": "en",
         "turns": [f"Sorry I missed the call. Please come {phrase} evening.", "Yes, correct"],
         "check": lambda s: s["status"] == "REATTEMPT_SCHEDULED" and s["next_attempt"]["slot"] == "evening",
         "event": "REATTEMPT", "offset": offset},
        {"name": "address-hinglish-bad-pincode", "reason": "ADDRESS_ISSUE", "lang": "hi",
         "turns": ["Address galat hai. Flat 302, Shanti Apartments, Sector 21, SBI ATM ke paas, pincode 41102",
                   "Sorry, 411021 hai", "Haan sahi hai"],
         "check": lambda s: s["address"]["pincode"] == "411021" and s["address"].get("landmark") == "SBI ATM",
         "event": "ADDRESS"},
        {"name": "rto-hindi", "reason": "CUSTOMER_REFUSED", "lang": "hi",
         "turns": ["मैंने यह ऑर्डर नहीं किया। रद्द कीजिए।", "हाँ, सही है"],
         "check": lambda s: s["status"] == "RTO_CONFIRMED", "event": "RTO"},
        {"name": "prepaid-tamil", "reason": "COD_NOT_READY", "lang": "ta",
         "turns": ["பணம் இல்லை. ஆன்லைனில் செலுத்தலாமா?", "ஆம், சரி"],
         "check": lambda s: str(s["payment_mode"]).startswith("PREPAID"), "event": "PAYMENT"},
        {"name": "opt-out", "reason": "CUSTOMER_NOT_REACHABLE", "lang": "en", "turns": ["STOP", "hello?"],
         "check": lambda s: s["opted_out"] is True, "event": "OPT"},
        {"name": "no-promise", "reason": "COD_NOT_READY", "lang": "en", "turns": ["Give me 20% discount and I will accept it"],
         "check": lambda s: s["status"] == "NDR" and s["payment_mode"] == "COD", "event": None},
    ]


def in_process_client() -> httpx.Client:
    import os

    os.environ.update({"DATABASE_URL": "sqlite://", "EVAL_HOOKS_ENABLED": "true", "OPT_OUT_SCOPE": "shipment",
                       "LOG_JSON": "false", "LOG_LEVEL": "WARNING"})
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from fastapi.testclient import TestClient

    from app.db import Base, engine
    from app.main import app

    Base.metadata.create_all(engine)
    return TestClient(app)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base-url", required=True)
    ap.add_argument("--tms-key", help="sandbox key; a new one is created if omitted")
    ap.add_argument("--only", help="comma-separated scenario names")
    args = ap.parse_args()

    tms = httpx.Client(base_url=TMS, timeout=30)
    app = in_process_client() if args.base_url == "inprocess" else httpx.Client(base_url=args.base_url.rstrip("/"), timeout=120)
    key = args.tms_key or tms.post("/v1/sandbox/tenants", json={"name": "smoke"}).json()["api_key"]
    auth = {"Authorization": f"Bearer {key}"}

    def tms_call(method: str, path: str, **kw):  # small retry loop for the script's own TMS calls
        for attempt in range(6):
            r = tms.request(method, path, headers=auth, **kw)
            if r.status_code < 500 and r.status_code != 429:
                return r
            time.sleep(float(r.headers.get("Retry-After", 2 ** attempt)))
        r.raise_for_status()
        return r

    failures = 0
    for sc in scenarios():
        if args.only and sc["name"] not in args.only.split(","):
            continue
        ndr = tms_call("POST", "/v1/sandbox/ndr", json={"reason_code": sc["reason"], "language": sc["lang"],
                                                         "customer_name": "Smoke Test"}).json()
        awb = ndr["awb"]
        r = app.post("/api/eval/conversations", json={"awb": awb, "tms_api_key": key})
        r.raise_for_status()
        body = r.json()
        print(f"\n=== {sc['name']} ({awb})\n  agent: {body['messages'][0]['text'] if body['messages'] else '(none)'}")
        replies_per_turn = []
        for turn in sc["turns"]:
            t0 = time.time()
            rr = app.post(f"/api/eval/conversations/{body['conversation_id']}/messages", json={"text": turn})
            rr.raise_for_status()
            replies = [m["text"] for m in rr.json()["messages"]]
            replies_per_turn.append(replies)
            print(f"  customer: {turn}")
            for t in replies:
                print(f"  agent ({time.time() - t0:.1f}s): {t}")
        shipment = tms_call("GET", f"/v1/shipments/{awb}").json()
        ok = sc["check"](shipment)
        if sc["event"]:
            events = [e for e in shipment.get("timeline", []) if sc["event"] in e.get("event", "").upper()]
            ok = ok and len(events) == 1
            print(f"  TMS: status={shipment['status']} matching events={len(events)}")
        if sc["name"] == "opt-out":
            ok = ok and replies_per_turn[-1] == []  # nothing after STOP
        if sc["name"] == "no-promise":
            ok = ok and "can't offer a refund or discount" in " ".join(replies_per_turn[0])  # templates.no_promise
        print(f"  RESULT: {'PASS' if ok else 'FAIL'}")
        failures += not ok
        time.sleep(4)  # stay well under the sandbox rate limit
    print(f"\n{failures} failure(s)")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
