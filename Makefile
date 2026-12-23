# Local loop first, production last. Run from the repo root.
#   make setup        once: install backend + web dependencies, create the local DB
#   make dev          app + worker at http://localhost:8000 (rebuilds the web app, reloads on Python changes)
#   make dev-web      web hot reload at http://localhost:5173 (run next to `make dev`)
#   make check        lint, types, tests, eval gates (what CI runs)
#   make eval         eval report with transcripts of any failure
#   make smoke-local  6 live scenarios against the local app and the TMS sandbox (needs `make dev` running)
#   make smoke-prod   the same against production, after a deploy
#   make tms AWB=..   what the TMS sandbox holds for a shipment (key from backend/.env)
#   Manual test plan: docs/manual-tests.md
PROD_URL ?= https://supermario-dellivery-challenge-production.up.railway.app

.PHONY: setup dev dev-web check eval smoke-local smoke-prod tms

setup:
	cd web && npm ci
	cd backend && uv sync && uv run alembic upgrade head

dev:
	cd web && npm run build
	cd backend && uv run alembic upgrade head && uv run uvicorn app.main:app --reload --port 8000

dev-web:
	cd web && npm run dev

check:
	cd backend && uv run ruff check . && uv run mypy app evals && uv run pytest -q
	cd web && npm run build

eval:
	cd backend && uv run python -m evals.run --extra --variants -v

smoke-local:
	cd backend && uv run python scripts/smoke.py --base-url http://localhost:8000

smoke-prod:
	cd backend && uv run python scripts/smoke.py --base-url $(PROD_URL)

tms:
	cd backend && uv run python scripts/tms_show.py $(AWB)
