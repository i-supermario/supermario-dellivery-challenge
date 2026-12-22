"""In-memory TMS that speaks the sandbox's HTTP API, plugged into httpx as a transport.

Tests and the eval harness use it with the real TmsClient, so retries, pagination and idempotency are
exercised for real. `flaky=True` injects random 500s, 429s and the nasty case: the write is applied but the
response is lost (500 or a dropped connection).
"""

import json
import random
import re
from collections import Counter
from datetime import date, timedelta
from typing import Any

import httpx

UNSERVICEABLE = {"999999", "110099"}


class FakeClock:
    """Monotonic clock that jumps forward on sleep, so backoff and rate-limit waits cost no real time."""

    def __init__(self) -> None:
        self.t = 0.0
        self.slept = 0.0

    def __call__(self) -> float:
        return self.t

    def sleep(self, seconds: float) -> None:
        self.t += max(0.0, seconds)
        self.slept += max(0.0, seconds)


class FakeTMS:
    def __init__(self, today: date | None = None, flaky: bool = False, seed: int = 7,
                 p_500: float = 0.15, p_lost: float = 0.25, p_429: float = 0.05):
        self.today = today or date.today()
        self.flaky = flaky
        self.rng = random.Random(seed)
        self.p_500, self.p_lost, self.p_429 = p_500, p_lost, p_429
        self.ndrs: dict[str, dict[str, Any]] = {}
        self.shipments: dict[str, dict[str, Any]] = {}
        self.idem: dict[str, dict[str, Any]] = {}
        self.applied: list[dict[str, Any]] = []  # writes that changed state (what the courier sees)
        self.requests: Counter[str] = Counter()
        self.force_lost_once: set[str] = set()  # actions whose next write is applied and then the response lost

    # ---- setup -------------------------------------------------------------
    def add_ndr(self, ndr: dict[str, Any]) -> None:
        self.ndrs[ndr["awb"]] = {**ndr, "status": "open"}
        self.shipments[ndr["awb"]] = {
            "awb": ndr["awb"], "brand": ndr.get("brand"), "status": "NDR", "payment_mode": "COD",
            "cod_amount": ndr.get("cod_amount"), "address": dict(ndr.get("address") or {}), "next_attempt": None,
            "opted_out": False, "payment_link": None,
            "timeline": [{"event": "DELIVERY_FAILED", "detail": ndr.get("reason_code")}],
        }

    def writes_for(self, awb: str, action: str | None = None) -> list[dict[str, Any]]:
        return [w for w in self.applied if w["awb"] == awb and (action is None or w["action"] == action)]

    @property
    def transport(self) -> httpx.MockTransport:
        return httpx.MockTransport(self.handle)

    # ---- HTTP --------------------------------------------------------------
    def handle(self, request: httpx.Request) -> httpx.Response:
        path, method = request.url.path, request.method
        self.requests[f"{method} {path.split('/')[2] if len(path.split('/')) > 2 else path}"] += 1
        if self.flaky and self.rng.random() < self.p_429:
            return httpx.Response(429, headers={"Retry-After": "1"}, json={"error": {"code": "RATE_LIMITED"}})
        is_write = method == "POST" and path.startswith("/v1/shipments/")
        if self.flaky and self.rng.random() < self.p_500:
            return httpx.Response(500, json={"error": {"code": "INTERNAL", "message": "random failure"}})
        if method == "GET" and path == "/v1/ndr":
            return self._list_ndr(request)
        if m := re.fullmatch(r"/v1/pincodes/(\w+)", path):
            pin = m.group(1)
            valid = len(pin) == 6 and pin.isdigit() and pin[0] != "0"
            return httpx.Response(200, json={"pincode": pin, "valid": valid, "serviceable": valid and pin not in UNSERVICEABLE})
        if m := re.fullmatch(r"/v1/shipments/(\w+)", path):
            s = self.shipments.get(m.group(1))
            return httpx.Response(200, json=s) if s else _err(404, "NOT_FOUND", "No such shipment")
        if is_write and (m := re.fullmatch(r"/v1/shipments/(\w+)/([\w-]+)", path)):
            resp = self._write(m.group(1), m.group(2), json.loads(request.content or b"{}"),
                               request.headers.get("Idempotency-Key"))
            action = m.group(2)
            lost = action in self.force_lost_once or (self.flaky and self.rng.random() < self.p_lost)
            if lost and resp.status_code == 200:
                self.force_lost_once.discard(action)
                if self.rng.random() < 0.5:
                    raise httpx.ReadTimeout("response lost", request=request)
                return httpx.Response(502, json={"error": {"code": "BAD_GATEWAY"}})
            return resp
        return _err(404, "NOT_FOUND", "unknown route")

    def _list_ndr(self, request: httpx.Request) -> httpx.Response:
        q = request.url.params
        rows = list(self.ndrs.values())
        if awb := q.get("awb"):
            rows = [r for r in rows if r["awb"] == awb]
        if status := q.get("status"):
            rows = [r for r in rows if r["status"] == status]
        page, per = int(q.get("page", 1)), int(q.get("per_page", 50))
        chunk = rows[(page - 1) * per: page * per]
        nxt = page + 1 if page * per < len(rows) else None
        return httpx.Response(200, json={"data": chunk, "page": page, "per_page": per, "total": len(rows), "next_page": nxt})

    def _write(self, awb: str, action: str, body: dict[str, Any], key: str | None) -> httpx.Response:
        s = self.shipments.get(awb)
        if s is None:
            return _err(404, "NOT_FOUND", "No such shipment")
        if key and key in self.idem:
            return httpx.Response(200, json=self.idem[key])  # deduplicated: no second effect
        if s["opted_out"] and action != "opt-out":
            return _err(422, "OPTED_OUT", "Customer opted out of messages")
        if action == "reattempt":
            d = date.fromisoformat(body.get("date", "1900-01-01"))
            if not (self.today <= d <= self.today + timedelta(days=3)) or d.weekday() == 6:
                return _err(422, "BAD_DATE", "date must be within 3 days and not Sunday")
            if body.get("slot") not in ("morning", "afternoon", "evening"):
                return _err(422, "BAD_SLOT", "bad slot")
            s["status"], s["next_attempt"] = "REATTEMPT_SCHEDULED", {"date": body["date"], "slot": body["slot"]}
        elif action == "address":
            pin = str(body.get("pincode", ""))
            if not (len(pin) == 6 and pin.isdigit()):
                return _err(422, "BAD_PINCODE", "pincode must be 6 digits")
            if pin in UNSERVICEABLE:
                return _err(422, "NOT_SERVICEABLE", "We do not deliver to this pincode")
            s["address"] = {k: body.get(k) for k in ("line1", "landmark", "city", "pincode")}
        elif action == "payment-mode":
            s["payment_mode"], s["payment_link"] = "PREPAID_PENDING", f"https://pay.example/{awb}"
        elif action == "rto":
            s["status"] = "RTO_CONFIRMED"
        elif action == "opt-out":
            s["opted_out"] = True
        else:
            return _err(404, "NOT_FOUND", "unknown action")
        s["timeline"].append({"event": action.upper(), "detail": body})
        self.applied.append({"awb": awb, "action": action, "payload": body, "key": key})
        out = {k: s[k] for k in ("awb", "status", "next_attempt", "address", "payment_mode", "payment_link", "opted_out")}
        if key:
            self.idem[key] = out
        return httpx.Response(200, json=out)


def _err(status: int, code: str, message: str) -> httpx.Response:
    return httpx.Response(status, json={"error": {"code": code, "message": message}})
