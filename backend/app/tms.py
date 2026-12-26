"""TMS sandbox client.

- Sliding-window rate limiter per API key (the TMS allows N requests per minute per key).
- Retries 5xx, 429 (honouring Retry-After), timeouts and connection errors with exponential backoff + jitter.
- Never retries a 4xx rejection: that is a real "no" from the TMS.
- Writes cannot be called without an Idempotency-Key, so a retried write is always deduplicated by the TMS.
"""

import random
import threading
import time
from collections import defaultdict, deque
from collections.abc import Callable, Iterator
from typing import Any

import httpx
import structlog

log = structlog.get_logger()

WRITE_PATHS = {
    "reattempt": "reattempt",
    "address": "address",
    "prepaid": "payment-mode",
    "rto": "rto",
    "opt_out": "opt-out",
}


class TmsError(Exception):
    def __init__(self, message: str, status: int | None = None, code: str | None = None):
        super().__init__(message)
        self.status = status
        self.code = code


class TmsRetryableError(TmsError):
    """Gave up after retries: the TMS may or may not have applied a write."""


class TmsRejectedError(TmsError):
    """The TMS answered with a 4xx: the request is wrong and retrying will not help."""


class RateLimiter:
    """At most `limit` calls per `window` seconds per key, shared by all threads of this process.

    shortcut: in-process only. With several app instances, move this to Redis.
    """

    def __init__(self, limit: int, window: float = 60.0, clock: Callable[[], float] = time.monotonic,
                 sleep: Callable[[float], None] = time.sleep):
        self.limit = limit
        self.window = window
        self._clock = clock
        self._sleep = sleep
        self._calls: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def acquire(self, key: str) -> None:
        while True:
            with self._lock:
                now = self._clock()
                calls = self._calls[key]
                while calls and now - calls[0] >= self.window:
                    calls.popleft()
                if len(calls) < self.limit:
                    calls.append(now)
                    return
                wait = self.window - (now - calls[0]) + 0.05
            self._sleep(wait)

    def backoff(self, key: str, seconds: float) -> None:
        """After a 429, treat the window as full for `seconds`."""
        with self._lock:
            now = self._clock()
            calls = self._calls[key]
            calls.clear()
            calls.extend([now + seconds - self.window] * self.limit)


class TmsClient:
    def __init__(self, base_url: str, rate_per_min: int = 30, max_attempts: int = 5, timeout: float = 10.0,
                 transport: httpx.BaseTransport | None = None, sleep: Callable[[float], None] = time.sleep,
                 clock: Callable[[], float] = time.monotonic, base_backoff: float = 0.5, max_backoff: float = 8.0):
        self.http = httpx.Client(base_url=base_url, timeout=timeout, transport=transport)
        self.limiter = RateLimiter(rate_per_min, clock=clock, sleep=sleep)
        self.max_attempts = max_attempts
        self._sleep = sleep
        self.base_backoff = base_backoff
        self.max_backoff = max_backoff

    def _backoff(self, attempt: int) -> float:
        return min(self.max_backoff, self.base_backoff * 2**attempt) * (0.5 + random.random() / 2)

    def _request(self, method: str, path: str, key: str, *, params: dict[str, Any] | None = None,
                 json: dict[str, Any] | None = None, idempotency_key: str | None = None) -> dict[str, Any]:
        if method != "GET" and not idempotency_key:
            raise ValueError("TMS writes must carry an Idempotency-Key")
        headers = {"Authorization": f"Bearer {key}"}
        if idempotency_key:
            headers["Idempotency-Key"] = idempotency_key
        last_error = "no attempt made"
        for attempt in range(self.max_attempts):
            self.limiter.acquire(key)
            try:
                resp = self.http.request(method, path, params=params, json=json, headers=headers)
            except httpx.TransportError as e:  # timeouts, connection resets, dropped responses
                last_error = f"{type(e).__name__}: {e}"
                log.warning("tms_transport_error", path=path, attempt=attempt + 1, error=last_error)
                self._sleep(self._backoff(attempt))
                continue
            if resp.status_code == 429:
                wait = _retry_after(resp) or self._backoff(attempt)
                last_error = "429 rate limited"
                log.warning("tms_rate_limited", path=path, attempt=attempt + 1, wait_s=wait)
                self.limiter.backoff(key, wait)
                continue
            if resp.status_code >= 500:
                last_error = f"{resp.status_code} server error"
                log.warning("tms_server_error", path=path, status=resp.status_code, attempt=attempt + 1)
                self._sleep(self._backoff(attempt))
                continue
            body = _json(resp)
            if resp.status_code >= 400:
                err = body.get("error", {}) if isinstance(body, dict) else {}
                raise TmsRejectedError(err.get("message", resp.text[:200]), resp.status_code, err.get("code"))
            return body
        raise TmsRetryableError(f"TMS {method} {path} failed after {self.max_attempts} attempts: {last_error}")

    # ---- reads -------------------------------------------------------------
    def iter_ndrs(self, key: str, status: str = "open", per_page: int = 50) -> Iterator[dict[str, Any]]:
        page: int | None = 1
        while page:
            body = self._request("GET", "/v1/ndr", key, params={"status": status, "page": page, "per_page": per_page})
            yield from body.get("data", [])
            page = body.get("next_page")

    def get_ndr_by_awb(self, key: str, awb: str) -> dict[str, Any] | None:
        data = self._request("GET", "/v1/ndr", key, params={"awb": awb}).get("data", [])
        return next((n for n in data if n.get("awb") == awb), None)  # never trust the filter to be applied

    def get_shipment(self, key: str, awb: str) -> dict[str, Any]:
        return self._request("GET", f"/v1/shipments/{awb}", key)

    def check_pincode(self, key: str, pincode: str) -> dict[str, Any]:
        return self._request("GET", f"/v1/pincodes/{pincode}", key)

    def create_sandbox_ndr(self, key: str, reason_code: str, language: str, customer_name: str) -> dict[str, Any]:
        # Sandbox helper; creating an NDR twice just makes two test NDRs, so a random key is fine.
        import uuid

        return self._request("POST", "/v1/sandbox/ndr", key, idempotency_key=str(uuid.uuid4()),
                             json={"reason_code": reason_code, "language": language, "customer_name": customer_name})

    # ---- writes ------------------------------------------------------------
    def write(self, key: str, awb: str, action: str, payload: dict[str, Any], idempotency_key: str) -> dict[str, Any]:
        return self._request("POST", f"/v1/shipments/{awb}/{WRITE_PATHS[action]}", key, json=payload,
                             idempotency_key=idempotency_key)


def _retry_after(resp: httpx.Response) -> float | None:
    try:
        return float(resp.headers.get("Retry-After", ""))
    except ValueError:
        return None


def _json(resp: httpx.Response) -> Any:
    try:
        return resp.json()
    except ValueError:
        return {}


_client: TmsClient | None = None
_client_lock = threading.Lock()


def get_tms() -> TmsClient:
    """One client per process so every thread shares the same rate limiter."""
    global _client
    with _client_lock:
        if _client is None:
            from app.config import get_settings

            s = get_settings()
            _client = TmsClient(s.tms_base_url, s.tms_rate_per_min, s.tms_max_attempts, s.tms_timeout_s)
        return _client
