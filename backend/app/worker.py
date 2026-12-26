"""Background worker: polls the TMS for new NDRs, retries pending TMS writes, sends reminders and hands off.

Run as its own process (`python -m app.worker`) or inside the API with RUN_WORKER_IN_API=true.
"""

import signal
import threading
import time

import structlog
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import conversations as svc
from app.config import Settings, get_settings, now_ist
from app.db import SessionLocal, Tenant
from app.tms import TmsError
from app.writeback import claim_due_writes, dispatch

log = structlog.get_logger()

MAX_NEW_CONVERSATIONS_PER_POLL = 100  # pace outreach so a backlog does not flood the desk in one go


def poll_ndrs(db: Session, deps: svc.Deps) -> int:
    """Ingest open NDRs for every polling tenant and open conversations for new ones."""
    started = 0
    if not deps.settings.poll_ndrs:
        return started
    if deps.settings.tms_api_key:  # re-create the default tenant if the DB was wiped while running
        svc.get_or_create_tenant(db, deps.settings.tms_api_key, "default", poll_enabled=True)
        db.commit()
    for tenant in db.scalars(select(Tenant).where(Tenant.poll_enabled.is_(True))).all():
        try:
            for ndr in deps.tms.iter_ndrs(tenant.api_key, status="open"):
                shipment, new = svc.upsert_shipment(db, tenant, ndr)
                db.commit()
                if new:
                    svc.start_conversation(db, shipment, now_ist(), deps.settings, deps.phraser)
                    started += 1
                if started >= MAX_NEW_CONVERSATIONS_PER_POLL:
                    return started
        except TmsError as e:
            db.rollback()
            log.warning("ndr_poll_failed", tenant=tenant.name, error=str(e))
    return started


def retry_writes(db: Session, deps: svc.Deps) -> int:
    count = 0
    for write in claim_due_writes(db):
        status = dispatch(db, write, deps.tms)
        if status != "pending":
            svc.notify_write_result(db, write, now_ist(), deps.settings)
        count += 1
    return count


def bootstrap_default_tenant(settings: Settings) -> None:
    if not settings.tms_api_key:
        return
    with SessionLocal() as db:
        svc.get_or_create_tenant(db, settings.tms_api_key, "default", poll_enabled=True)
        db.commit()


def run(stop: threading.Event) -> None:
    from app.deps import get_deps

    deps = get_deps()
    settings = deps.settings
    bootstrap_default_tenant(settings)
    last_poll = 0.0
    log.info("worker_started", poll_interval_s=settings.poll_interval_s, tick_s=settings.worker_tick_s)
    while not stop.is_set():
        try:
            with SessionLocal() as db:
                if time.monotonic() - last_poll >= settings.poll_interval_s:
                    last_poll = time.monotonic()
                    started = poll_ndrs(db, deps)
                    if started:
                        log.info("ndr_poll", conversations_started=started)
                retried = retry_writes(db, deps)
                counts = svc.run_reminders(db, now_ist(), settings, deps.phraser)
                if retried or any(counts.values()):
                    log.info("worker_tick", writes_retried=retried, **counts)
        except Exception:  # keep the loop alive; the next tick retries
            log.exception("worker_tick_failed")
        stop.wait(settings.worker_tick_s)
    log.info("worker_stopped")


def start_in_thread() -> threading.Event:
    stop = threading.Event()
    threading.Thread(target=run, args=(stop,), name="ndr-worker", daemon=True).start()
    return stop


def main() -> None:
    from app.logging_setup import configure_logging

    s = get_settings()
    configure_logging(s.log_level, s.log_json)
    stop = threading.Event()
    signal.signal(signal.SIGTERM, lambda *_: stop.set())
    signal.signal(signal.SIGINT, lambda *_: stop.set())
    run(stop)


if __name__ == "__main__":
    main()
