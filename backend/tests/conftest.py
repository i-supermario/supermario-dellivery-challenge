import os

# Configure before any app module reads settings.
os.environ.update({
    "DATABASE_URL": "sqlite://",
    "EVAL_HOOKS_ENABLED": "true",
    "LLM_PROVIDER": "rules",
    "LOG_JSON": "false",
    "LOG_LEVEL": "ERROR",
    "OPS_USERS": "ops:secret",
    "SESSION_SECRET": "test-secret",
    "TMS_API_KEY": "",
    "OPT_OUT_SCOPE": "phone",
    # Pinned so a developer's backend/.env (e.g. POLL_NDRS=false, fast reminders) cannot change test results.
    "POLL_NDRS": "true",
    "REMINDER_AFTER_MIN": "30",
    "HANDOFF_AFTER_MIN": "60",
    "RUN_WORKER_IN_API": "false",
    "APP_ENV": "dev",
    "RAILWAY_ENVIRONMENT_NAME": "",
})

from collections.abc import Iterator  # noqa: E402
from datetime import datetime  # noqa: E402

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.config import IST, get_settings  # noqa: E402
from app.conversations import Deps  # noqa: E402
from app.db import Base, SessionLocal, engine  # noqa: E402
from app.llm import RulesProvider  # noqa: E402
from app.tms import TmsClient  # noqa: E402
from evals.fake_tms import FakeClock, FakeTMS  # noqa: E402

MONDAY_10AM = datetime(2026, 12, 21, 10, 0, tzinfo=IST)


@pytest.fixture(autouse=True)
def fresh_db() -> Iterator[None]:
    Base.metadata.create_all(engine)
    yield
    Base.metadata.drop_all(engine)


@pytest.fixture
def db() -> Iterator[Session]:
    with SessionLocal() as session:
        yield session


@pytest.fixture
def clock() -> FakeClock:
    return FakeClock()


@pytest.fixture
def fake_tms() -> FakeTMS:
    return FakeTMS(today=MONDAY_10AM.date())


@pytest.fixture
def tms(fake_tms: FakeTMS, clock: FakeClock) -> TmsClient:
    return TmsClient("http://fake-tms", rate_per_min=30, max_attempts=5, transport=fake_tms.transport,
                     sleep=clock.sleep, clock=clock)


@pytest.fixture
def deps(tms: TmsClient) -> Deps:
    return Deps(tms=tms, llm=RulesProvider(), settings=get_settings())


def make_ndr(awb: str = "AWB1", reason: str = "CUSTOMER_NOT_REACHABLE", lang: str | None = "en",
             phone: str = "9876543210", brand: str = "Plum") -> dict:
    return {"ndr_id": f"NDR-{awb}", "awb": awb, "brand": brand, "reason_code": reason, "attempt_no": 1,
            "courier_remark": "test", "payment_mode": "COD", "cod_amount": 499,
            "customer": {"name": "Ravi Kumar", "phone": phone, "preferred_language": lang},
            "address": {"line1": "1, Old Street", "city": "Mumbai", "pincode": "400001"}}


@pytest.fixture
def client(deps: Deps) -> Iterator[TestClient]:
    from app.deps import get_deps
    from app.main import app

    app.dependency_overrides[get_deps] = lambda: deps
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()
