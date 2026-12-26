"""FastAPI application: API routes + the built React app."""

import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

import structlog
from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text

from app import routes_chat, routes_eval, routes_ops
from app.config import get_settings
from app.db import SessionLocal
from app.llm import anthropic_prices
from app.logging_setup import configure_logging

log = structlog.get_logger()
DEFAULT_SECRETS = {"dev-only-change-me", "change-me-to-a-long-random-string"}
WEB_DIST = Path(__file__).resolve().parents[2] / "web" / "dist"


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    s = get_settings()
    stop = None
    if s.run_worker_in_api:
        from app.worker import start_in_thread

        stop = start_in_thread()
    log.info("api_started", eval_hooks=s.eval_hooks_enabled, llm=s.llm_provider, worker_in_api=s.run_worker_in_api)
    yield
    if stop:
        stop.set()


def create_app() -> FastAPI:
    s = get_settings()
    configure_logging(s.log_level, s.log_json)
    if s.cookie_secure and s.session_secret in DEFAULT_SECRETS:
        raise RuntimeError("SESSION_SECRET must be set to a random value in production (COOKIE_SECURE=true)")
    if s.llm_provider == "anthropic":
        anthropic_prices(s)  # no known price for LLM_MODEL: refuse to start rather than report wrong costs
    app = FastAPI(title="Dellivery NDR Rescue", version="1.0.0", lifespan=lifespan)

    @app.middleware("http")
    async def request_id(request: Request, call_next):  # type: ignore[no-untyped-def]
        rid = request.headers.get("X-Request-ID") or uuid.uuid4().hex[:16]
        structlog.contextvars.clear_contextvars()
        structlog.contextvars.bind_contextvars(request_id=rid, path=request.url.path)
        try:
            response = await call_next(request)
        except Exception:
            log.exception("unhandled_error")
            response = JSONResponse({"detail": "internal error", "request_id": rid}, status_code=500)
        response.headers["X-Request-ID"] = rid
        return response

    @app.get("/healthz", tags=["health"])
    def healthz() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/readyz", tags=["health"])
    def readyz() -> JSONResponse:
        try:
            with SessionLocal() as db:
                db.execute(text("SELECT 1"))
            return JSONResponse({"status": "ready"})
        except Exception as e:
            return JSONResponse({"status": "db unavailable", "error": type(e).__name__}, status_code=503)

    @app.get("/api/config", tags=["health"])
    def public_config() -> dict[str, object]:
        from app.deps import get_deps

        deps = get_deps()  # what actually runs: rules alone when the LLM key is missing
        return {"eval_hooks_enabled": s.eval_hooks_enabled, "llm_provider": deps.llm.name,
                "reply_mode": "llm" if deps.phraser else "template",
                "simulate_enabled": bool(s.tms_api_key), "ops_contact": s.ops_contact, "dev_tools": s.dev_tools}

    if s.eval_hooks_enabled:
        app.include_router(routes_eval.router)
    app.include_router(routes_chat.router)
    app.include_router(routes_ops.auth_router)
    app.include_router(routes_ops.router)

    if WEB_DIST.exists():
        app.mount("/assets", StaticFiles(directory=WEB_DIST / "assets"), name="assets")

        @app.get("/{full_path:path}", include_in_schema=False, response_model=None)
        def spa(full_path: str) -> FileResponse | JSONResponse:
            if full_path.startswith("api/"):
                return JSONResponse({"detail": "Not Found"}, status_code=404)
            candidate = WEB_DIST / full_path
            if full_path and candidate.is_file() and WEB_DIST in candidate.resolve().parents:
                return FileResponse(candidate)
            # Always revalidate the page: a cached copy points at old /assets/*.js names, which 404 -> blank page.
            return FileResponse(WEB_DIST / "index.html", headers={"Cache-Control": "no-cache"})

    return app


app = create_app()
