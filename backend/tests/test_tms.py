import httpx
import pytest

from app.tms import RateLimiter, TmsClient, TmsRejectedError, TmsRetryableError
from evals.fake_tms import FakeClock
from tests.conftest import make_ndr


def scripted(responses: list, seen: list | None = None) -> httpx.MockTransport:
    """Transport that returns the given responses (or raises given exceptions) in order."""
    it = iter(responses)

    def handler(request: httpx.Request) -> httpx.Response:
        if seen is not None:
            seen.append(request)
        r = next(it)
        if isinstance(r, Exception):
            raise r
        return r

    return httpx.MockTransport(handler)


def client_with(transport: httpx.MockTransport, clock: FakeClock, **kw) -> TmsClient:
    return TmsClient("http://tms", transport=transport, sleep=clock.sleep, clock=clock, **kw)


def test_retries_5xx_then_succeeds(clock):
    tms = client_with(scripted([httpx.Response(500), httpx.Response(503), httpx.Response(200, json={"pincode": "400001",
                                                                                                    "serviceable": True})]), clock)
    assert tms.check_pincode("k", "400001")["serviceable"] is True
    assert clock.slept > 0  # backed off between attempts


def test_honours_retry_after_on_429(clock):
    tms = client_with(scripted([httpx.Response(429, headers={"Retry-After": "7"}), httpx.Response(200, json={"ok": 1})]), clock)
    assert tms.get_shipment("k", "A1") == {"ok": 1}
    assert clock.slept >= 7


def test_4xx_is_not_retried(clock):
    seen: list = []
    tms = client_with(scripted([httpx.Response(422, json={"error": {"code": "BAD_DATE", "message": "bad"}})], seen), clock)
    with pytest.raises(TmsRejectedError) as exc:
        tms.write("k", "A1", "reattempt", {"date": "2020-01-01", "slot": "morning"}, "key-1")
    assert exc.value.code == "BAD_DATE" and len(seen) == 1


def test_gives_up_after_max_attempts(clock):
    tms = client_with(scripted([httpx.ConnectError("down")] * 3), clock, max_attempts=3)
    with pytest.raises(TmsRetryableError):
        tms.get_shipment("k", "A1")


def test_writes_require_idempotency_key_and_send_it(clock):
    seen: list = []
    tms = client_with(scripted([httpx.Response(200, json={}), httpx.Response(200, json={})], seen), clock)
    with pytest.raises(ValueError):
        tms.write("k", "A1", "rto", {"reason": "x"}, "")
    tms.write("k", "A1", "rto", {"reason": "x"}, "abc123")
    assert seen[0].headers["Idempotency-Key"] == "abc123"
    assert seen[0].headers["Authorization"] == "Bearer k"
    assert seen[0].url.path == "/v1/shipments/A1/rto"


def test_pagination_walks_all_pages(fake_tms, tms):
    for i in range(120):
        fake_tms.add_ndr(make_ndr(awb=f"A{i:03d}"))
    awbs = [n["awb"] for n in tms.iter_ndrs("k", per_page=50)]
    assert len(awbs) == 120 and len(set(awbs)) == 120
    assert fake_tms.requests["GET ndr"] == 3


def test_rate_limiter_caps_calls_per_minute():
    clock = FakeClock()
    limiter = RateLimiter(30, clock=clock, sleep=clock.sleep)
    for _ in range(30):
        limiter.acquire("k")
    assert clock.slept == 0
    limiter.acquire("k")  # 31st call must wait for the window
    assert clock.slept >= 59
    limiter.acquire("other-key")  # separate budget per key
    assert clock.slept < 61
