# Project handoff: Dellivery NDR Rescue (FDE challenge)

Read this first in any new chat. It records what the project is, what has been decided, what is done, and what is left. Update the **Status** and **Next steps** sections whenever you finish a piece of work.

## The task
- Brief: `../docs/problem.md` (outside this repo). Pilot pack: `../dellivery-pack/` (client brief, kick-off transcript, 2,000 NDRs, 300 sample chats).
- Deadline: **Sun 27 Dec 2026, 23:59 IST.** The live link must stay up until 31 Jan 2027.
- Approved plan, including the requirement checklist (§7) and eval design (§6): `~/.claude/plans/there-is-problem-md-eager-castle-of-98faf91c-40fe-4db3-a504-5602b3b47566.md`
- Design: [ARCHITECTURE.md](ARCHITECTURE.md). Setup and feature status: [README.md](README.md). M1: [docs/discovery.md](docs/discovery.md).

## How the user wants to work
- Keep it simple: a flat layout, plain words, no domain-driven design. It should still be production quality.
- Map every requirement in the brief to code. Build continuously, not "one day at a time". Keep going until every requirement is met.
- Stack decided: FastAPI + React (Vite, TS); LLM provider-agnostic (rules default, Claude optional); Railway; Postgres in prod, SQLite locally and in tests.
- Commit after each working step. The commits must spread across 5 days for the submission. Don't push or deploy without asking.

## Environment quirks (Claude Code sandbox)
- Python: `export UV_CACHE_DIR=$TMPDIR/uv-cache`, then `uv run --offline ...` inside `backend/`. Installing new packages needs `allowed_domains` pypi.org and files.pythonhosted.org.
- npm: `export npm_config_cache=$TMPDIR/npm-cache`. Installs need `registry.npmjs.org`.
- TMS sandbox host: `d2fx6o52qv8n2b.cloudfront.net` (add it to `allowed_domains`).
- The sandbox blocks binding to local ports, so `uvicorn` and `vite dev` can't be browsed from here. Use TestClient or `scripts/smoke.py --base-url inprocess`.
- The Docker daemon is not running locally, so the image has not been built yet. There is no `ant` CLI and no ANTHROPIC_API_KEY.

## Commands
```bash
cd backend
uv run pytest -q                                   # 61 tests, includes eval gate (tests/test_evals.py, >=97%)
uv run ruff check . && uv run mypy app evals
uv run python -m evals.run --extra --flaky -v      # eval harness; reports -> evals/reports/
EVAL_HOOKS_ENABLED=true OPT_OUT_SCOPE=shipment DATABASE_URL=sqlite:///$TMPDIR/smoke.db \
  uv run python scripts/smoke.py --base-url inprocess   # live: real TMS sandbox, 6 scenarios
cd ../web && npm run build                         # FastAPI serves web/dist
```

## TMS sandbox facts (learned by probing)
- Auth: `Authorization: Bearer <key>`. Create a key with `POST /v1/sandbox/tenants {"name":..}` → `api_key`.
- Test NDR: `POST /v1/sandbox/ndr {reason_code, language, customer_name}` → `awb`. **Every sandbox NDR has the same phone number** (9167021521) and the brand Wakefit. That is why the deployment uses `OPT_OUT_SCOPE=shipment`.
- List: `{"data":[...], "page", "per_page", "total", "next_page"}`. Shipment: `status` (NDR / REATTEMPT_SCHEDULED / RTO_CONFIRMED), `payment_mode`, `next_attempt{date,slot}`, `opted_out`, `timeline[]`. Pincodes: `{pincode, valid, serviceable}`, with no city.
- 422 codes: `BAD_DATE` (allowed window today..+3), `BAD_PINCODE`, `NOT_SERVICEABLE`, `OPTED_OUT`. 404 `NOT_FOUND`.
- It dedupes on `Idempotency-Key`, but it does **not** block a second re-attempt sent with a different key. Our DB unique key per (tenant, NDR, action) is the real guard.

## Core design (one line each)
- The LLM only extracts fields (`nlu.Extraction`); `agent.decide` is a pure state machine; replies come only from templates (`templates.py`, ×4 languages).
- Guards for STOP, abuse and discount run before the LLM. PII is masked before the LLM and in logs. `conversations.send()` is the only path to a customer and blocks opted-out customers.
- TMS writes go through the outbox `tms_writes`: a unique idempotency key, dispatched inline (the eval hook waits for it), retried by the worker, with a read-back check before giving up.
- The worker (`python -m app.worker`, or `RUN_WORKER_IN_API=true`) polls NDRs, retries writes, and sends reminders → handoff.

## Status (as of 2026-12-22)
Done and committed locally (5 commits on `main`, **not pushed**):
- Backend: every M1–M6 item, G1 (eval harness) and G2 (brands.yaml), plus the bonus pincode check and Hindi/Tamil script replies.
- Web: ops console (list, filters, takeover, timeline, TMS writes, metrics, simulate NDR, login) and customer chat at `/chat/:id`.
- Infra: Dockerfile, docker-compose (api + worker + Postgres), GitHub Actions CI (ruff, mypy, pytest, alembic on Postgres, web build, gitleaks), `.env.example`.
- Docs: README (with feature status and AI usage log), ARCHITECTURE, discovery.
- Results: pytest 61/61. Eval with rules provider: 316/316, flaky mode 316/316 with 0 duplicates, holdout 92/92. Live smoke test 6/6 against the real sandbox.

## Next steps (in order)
1. **The user** creates a public GitHub repo. Then push (ask first). Check that CI is green: the Docker build and the Postgres migration have only been verified in CI.
2. **Deploy to Railway** (the user needs an account). Use the Dockerfile + Postgres plugin with these env vars: `EVAL_HOOKS_ENABLED=true RUN_WORKER_IN_API=true OPT_OUT_SCOPE=shipment TMS_API_KEY=<sandbox key> SESSION_SECRET=<random> COOKIE_SECURE=true LOG_JSON=true`. Health check `/healthz`.
3. Run `scripts/smoke.py --base-url https://<app>`, then open `/ops` and `/chat/:id` in an incognito window and click through: login, simulate an NDR, chat, take over, hand back, metrics.
4. Put the live URL in the README. The user reviews the README's AI usage log (the line "Checked the flows in the browser" is only true after step 3).
5. Optional: with an ANTHROPIC_API_KEY (and the user's approval, since it costs money), run `uv run python -m evals.run --provider anthropic --split holdout --flaky` and replace the README's estimated cost (₹2 per rescue) with the measured figure.
6. Optional: a voice-call stub for silent customers (bonus), and a commit on each remaining day before 27 Dec.
7. Submit: repo link, live link, the 3-line summary (a draft is in the chat history; regenerate it from the README if needed), declaration.

## Known limitations
- The rules extractor was tuned on the sample data, so hidden conversations will likely score lower. Claude is the fallback option.
- The address read-back uses the city from the NDR, because the TMS pincode endpoint returns no city.
- The rate limiter lives in memory, per process. Move it to Redis or Postgres if the API runs as more than one replica.
- I changed `.gitignore`: `docs/` is no longer ignored, because the brief requires `docs/discovery.md`. The pack's sample chats are copied into `backend/evals/data/`.
