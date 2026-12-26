# Dellivery NDR Rescue

When a cash-on-delivery parcel fails (an NDR), an agent chats with the customer within minutes in their language (English, Hinglish, Hindi or Tamil). It fixes what can be fixed (a new slot, a corrected address with a pincode check, a switch to prepaid, or an RTO) and writes the result back to the TMS **exactly once**, even when the TMS fails. The ops desk sees every conversation live, can take over, and sees how many shipments were rescued and what each rescue cost.

- **Live:** https://supermario-dellivery-challenge-production.up.railway.app (ops console at [`/ops`](https://supermario-dellivery-challenge-production.up.railway.app/ops), OpenAPI at [`/docs`](https://supermario-dellivery-challenge-production.up.railway.app/docs))
- **Design:** [ARCHITECTURE.md](ARCHITECTURE.md) · **Discovery note:** [docs/discovery.md](docs/discovery.md)

## Test logins

| User | Password | Role |
|---|---|---|
| `ops` | `ops123` | NDR desk agent |
| `lead` | `lead123` | desk lead |

These are pilot test accounts, set with `OPS_USERS`.

## Test hooks (enabled with `EVAL_HOOKS_ENABLED=true`)

```bash
# 1. a sandbox key + a test NDR in the TMS
TMS=https://d2fx6o52qv8n2b.cloudfront.net
KEY=$(curl -s -X POST $TMS/v1/sandbox/tenants -H 'Content-Type: application/json' -d '{"name":"demo"}' | jq -r .api_key)
AWB=$(curl -s -X POST $TMS/v1/sandbox/ndr -H "Authorization: Bearer $KEY" -H 'Content-Type: application/json' \
      -d '{"reason_code":"CUSTOMER_NOT_REACHABLE","language":"hi","customer_name":"Test"}' | jq -r .awb)

# 2. start the conversation, then reply as the customer
APP=https://supermario-dellivery-challenge-production.up.railway.app
CID=$(curl -s -X POST $APP/api/eval/conversations -H 'Content-Type: application/json' \
      -d "{\"awb\":\"$AWB\",\"tms_api_key\":\"$KEY\"}" | tee /dev/stderr | jq -r .conversation_id)
curl -s -X POST $APP/api/eval/conversations/$CID/messages -H 'Content-Type: application/json' -d '{"text":"kal shaam ko aana"}'
curl -s -X POST $APP/api/eval/conversations/$CID/messages -H 'Content-Type: application/json' -d '{"text":"haan sahi hai"}'
```

The second call returns only after the TMS write has finished (or been safely queued for retry). Each conversation also appears in the ops console. "Open customer chat" there shows the WhatsApp-style page.

`backend/scripts/smoke.py --base-url $APP` runs six scenarios like this against the real sandbox. Each checks that exactly one matching write reached the TMS.

## Run locally

Needs Python 3.12 + [uv](https://docs.astral.sh/uv/) and Node 22.

```bash
cp .env.example backend/.env          # set TMS_API_KEY to a sandbox key if you want polling / "Simulate NDR"
cd web && npm ci && npm run build && cd ..      # FastAPI serves web/dist
cd backend
uv sync
uv run alembic upgrade head
uv run uvicorn app.main:app --reload            # http://localhost:8000
# frontend dev with hot reload instead: (cd web && npm run dev)  → http://localhost:5173, proxies /api
```

Production-like stack (API + separate worker + Postgres): `docker compose up --build`.

### Local first, then production

Production (Railway) redeploys on every push to `main`, so changes are proven locally first, on a branch.

| Step | Command | What it proves |
|---|---|---|
| 1. Change on a branch | `git switch -c fix/<name>` | `main` = what graders see |
| 2. Fast checks | `make check` | lint, types, 127 tests, eval gates (samples, flaky TMS, 1,475 variants) |
| 3. Run it | `make dev` → http://localhost:8000/ops | the real app and worker against the TMS sandbox |
| 4. Live scenarios | `make smoke-local` (with `make dev` running) | 6 conversations through the eval hooks, each checked by reading the TMS back |
| 5. Click through | [docs/manual-tests.md](docs/manual-tests.md): 24 cases, Simulate NDR → chat → `make tms AWB=..` | the agent resolves (or safely refuses) each case, and the TMS holds exactly what was confirmed |
| 6. CI | `git push -u origin fix/<name>` | the same checks plus the Postgres migration and the secrets scan |
| 7. Release | merge into `main` | Railway deploys |
| 8. Verify production | `make smoke-prod` | the same 6 scenarios against the live URL |

Local `backend/.env` for this loop:
- `TMS_API_KEY`: a sandbox key **different from production's**, so local tests never show up in the production console.
- `POLL_NDRS=false`: the worker does not import the sandbox's 2,000 seeded NDRs. Use "Simulate NDR" to create one at a time.
- `REMINDER_AFTER_MIN=2`, `HANDOFF_AFTER_MIN=4`: the reminder and the handoff happen within minutes.
- `EVAL_HOOKS_ENABLED=true`, `OPT_OUT_SCOPE=shipment`: same as production.

Checks:

```bash
cd backend
uv run pytest -q              # 127 tests, including the eval-harness gates
uv run ruff check . && uv run mypy app evals
uv run python -m evals.run --extra --flaky -v   # full eval report with transcripts of failures
```

## Configuration

All settings are environment variables; see [.env.example](.env.example). The important ones:

| Variable | Default | Meaning |
|---|---|---|
| `DATABASE_URL` | `sqlite:///./dellivery.db` | Postgres URL in production |
| `TMS_API_KEY` | – | default tenant: the worker polls its NDR feed, and "Simulate NDR" uses it |
| `EVAL_HOOKS_ENABLED` | `false` | turns on `/api/eval/*` |
| `LLM_PROVIDER` | `rules` | `rules` = offline extractor (no data leaves the server); `anthropic` = Claude structured output (`ANTHROPIC_API_KEY`, `LLM_MODEL`); `openrouter` = open-weights model via OpenRouter (`OPENROUTER_API_KEY`, `OPENROUTER_MODEL`, default `qwen/qwen3-235b-a22b-2507`). Both fall back to `rules` if the call fails. With an LLM set, the rules still read every turn first; the LLM gets only unclear, off-topic or long messages, and never an address. |
| `REPLY_MODELS` | `{}` | Optional per-language reply model, as JSON of OpenRouter model ids, e.g. `{"ta": "sarvamai/sarvam-m"}`. Listed languages are worded by that model, the rest by the main LLM. Needs `OPENROUTER_API_KEY`; ignored without it. |
| `LLM_MODEL` | `claude-opus-5-5` | Recommended: `claude-haiku-5-5`: passes every eval behind rules-first, at about Rs 0.02 per LLM call. Its price is looked up from a table checked against Anthropic's pricing page (`app/llm.py`); the app refuses to start with a Claude model that has no known price. |
| `LLM_USD_PER_MTOK_IN`, `LLM_USD_PER_MTOK_OUT` | from the table | Only for a model not in the price table, or a negotiated rate |
| `USD_TO_INR` | `92.85` | ECB reference rate on 23 Dec 2026. Set your card's rate so the Rs cost figures match the bill |
| `OPT_OUT_SCOPE` | `phone` | `shipment` on the sandbox deployment, because every sandbox NDR has the same phone number |
| `SANDBOX_RANDOM_BRANDS` | `false` | `true` on the sandbox deployment: every sandbox NDR is Wakefit, so polled and simulated NDRs get a configured brand from the Brands page (stable per AWB). Never on a real TMS |
| `APP_ENV` | `dev` | `dev` turns on local-only tools in `/ops` (download transcripts of all or selected conversations). Off when `prod`, and always off on Railway (detected from `RAILWAY_ENVIRONMENT_NAME`) |
| `RUN_WORKER_IN_API` | `false` | `true` for a single-service deploy |
| `OPS_USERS`, `SESSION_SECRET`, `COOKIE_SECURE` | dev values | console logins and the session cookie. The app refuses to start with the default secret when `COOKIE_SECURE=true`. |
| `REMINDER_AFTER_MIN`, `HANDOFF_AFTER_MIN` | 30, 60 | one reminder, then hand to ops |
| `POLL_NDRS` | `true` | `false` locally: the worker skips the NDR feed ("Simulate NDR" still works) |

Per-brand tone, allowed actions and languages: defaults in [backend/app/brands.py](backend/app/brands.py), per-brand overrides in the `brand_settings` table, edited in the ops console at `/ops/brands`.

## Deploy (Railway)

1. New project → deploy from this GitHub repo. `railway.toml` tells it to build the `Dockerfile` and health-check `/healthz`. Add **Postgres** and reference its `DATABASE_URL` in the app service.
2. Set these variables:
   - `EVAL_HOOKS_ENABLED=true`
   - `RUN_WORKER_IN_API=true`
   - `OPT_OUT_SCOPE=shipment`
   - `SANDBOX_RANDOM_BRANDS=true`
   - `TMS_API_KEY=<sandbox key>`
   - `SESSION_SECRET=<random>`
   - `COOKIE_SECURE=true`
   - `LOG_JSON=true`
   - optionally `LLM_PROVIDER=anthropic` and `ANTHROPIC_API_KEY`, or `LLM_PROVIDER=openrouter` and `OPENROUTER_API_KEY`
3. Health check path: `/healthz`. Migrations run on start.
4. Verify:
   - `uv run python scripts/smoke.py --base-url https://<app>`
   - open `/ops` in an incognito window

## Feature status

| Requirement | Status | Where |
|---|---|---|
| Test hooks, exact contract, env flag | ✅ | `app/routes_eval.py`, `tests/test_api.py` |
| **M1** Discovery note | ✅ | `docs/discovery.md` |
| **M2** Retries + backoff + jitter, Retry-After, no retry on 4xx | ✅ | `app/tms.py`, `tests/test_tms.py` |
| M2 Rate limiting (30/min/key) | ✅ | `RateLimiter` in `app/tms.py` |
| M2 Pagination | ✅ | `TmsClient.iter_ndrs` |
| M2 Idempotent write-backs, including a lost response | ✅ | `app/writeback.py` (outbox, unique key, `Idempotency-Key`, read-back), `tests/test_writeback.py`, eval `--flaky` |
| **M3** Opening per failure reason | ✅ | `templates.py` `q_<REASON>` |
| M3 Customer's language (en / Hinglish / Hindi script / Tamil script) | ✅ | `nlu.detect_language`, templates ×4 |
| M3 Structured outcome: slot, address + pincode check, landmark, prepaid | ✅ | `agent.py` |
| M3 Confirm the outcome before writing | ✅ | CONFIRMING state |
| M3 One reminder on no reply, then ops | ✅ | `conversations.run_reminders` (worker) |
| M3 Polite close on refusal or abuse | ✅ | guards + CLOSED / RTO flow |
| **M4** TMS updates: re-attempt, address, RTO (+ prepaid, opt-out) | ✅ | `tms.WRITE_PATHS` |
| M4 Per-shipment timeline | ✅ | `events` table, console timeline |
| **M5** Live list + filters (state, reason, brand, language, mode, attention, AWB search) | ✅ | `/ops` |
| M5 Conversation view, human takeover / hand back | ✅ | `/ops/c/:id` |
| M5 Metrics: contacted, resolved, rescued %, median time to resolve, ₹ per rescue | ✅ | `/ops/metrics`, `app/metrics.py` |
| **M6** PII masked in LLM prompts and logs | ✅ | `app/privacy.py`, structlog processor |
| M6 Never promises refunds or discounts | ✅ | template-only replies + promise scan test |
| M6 STOP opt-out (TMS write, never messaged again) | ✅ | guard + `send()` block |
| **G1** Eval harness + ₹ per rescue | ✅ | `backend/evals/`, reports in `backend/evals/reports/` |
| **G2** Per-brand config | ✅ | defaults in `brands.py`, overrides in `brand_settings`, editable at `/ops/brands` |
| Bonus: pincode serviceability check | ✅ | `GET /v1/pincodes` before every address write |
| Bonus: Hindi and Tamil script replies | ✅ | templates |
| Bonus: outbound voice call | ❌ not built | Silent customers go to the desk queue instead |
| Real WhatsApp channel | ❌ out of scope | WhatsApp-style web chat at `/chat/:id` |

## Eval results

Frozen clock, fake TMS. Production runs rules-first + Claude Haiku 5.5: the rules answer most turns, and the LLM only sees unclear or off-topic ones (never an address). The production run's report (accuracy per action and language, ₹ per rescue) is [backend/evals/reports/latest_anthropic.md](backend/evals/reports/latest_anthropic.md). The rules-only column reruns in about a second with `uv run python -m evals.run --extra`, and CI checks it on every push.

| Run | Rules only | Rules-first + Haiku |
|---|---|---|
| 300 samples + 20 hand-written edge cases | **320 / 320** | **320 / 320** |
| Same, flaky TMS (random 500s, 429s, lost write responses) | **320 / 320**, 0 duplicate writes | **320 / 320**, 0 duplicate writes |
| Plus 1,475 generated variants (recombined, one piece per message, rephrased, no punctuation, 4 languages) | **1,495 / 1,495** | **1,495 / 1,495** |
| Unseen batch 2: 40 fresh cases, run once before any fix | 29 / 40 at first run, **38 / 40** now | 33 / 40 at first run, **40 / 40** now |

Honest caveat: the rules were built while looking at the samples, and batch 2 has since informed fixes too, so the "first run" numbers are the best guess for hidden conversations. Naturalness with Haiku rewording (Claude Sonnet as judge, 1-5): 3.41 on the samples (en 3.45, hinglish 3.40, hi 3.31, ta 3.50), 3.48 on batch 2. Judge it with `--judge N`, per language with `--lang hi,ta`.

**₹ per rescued shipment** (measured, Rs 92.85/USD):
- Rules only: **₹0**.
- Rules-first + Haiku: **₹0.07** on the samples (₹0.10 on the harder unseen batch). About 4% of sample turns reach the LLM.
- The ops console's metrics page shows the live figure.

## Known limitations

- Hidden conversations will score lower than the tuned evals (see the first-run numbers above).
- Hindi and Tamil lines were reviewed by an LLM (Claude Opus), not yet by a native speaker.
- The address read-back uses the city from the NDR, because the TMS pincode endpoint returns no city.
- The rate limiter lives in memory, per process. Move it to Redis or Postgres if the API runs as more than one replica.
- No outbound voice call: silent customers get one reminder, then go to the ops desk.

## Repository layout

```
backend/app/        FastAPI app: tms.py, writeback.py, agent.py, nlu.py, llm.py, templates.py, conversations.py, worker.py, routes_*.py
backend/evals/      eval harness: run.py, fake_tms.py, scoring.py, quality.py, judge.py, extra_cases.jsonl, unseen_cases_2.jsonl, variants.py, data/, reports/
backend/tests/      pytest suite
backend/scripts/    smoke.py (live check against the real sandbox)
backend/migrations/ Alembic
web/                React + Vite: ops console and customer chat
docs/discovery.md   M1
```

## AI usage log

Built with **Claude Code** (Claude Opus 5.5) as a pair programmer, in one continuous session.

| Step | What AI did | What I did / checked |
|---|---|---|
| Planning | Read the brief, pack and transcript; drafted the plan, the state machine and the requirement checklist | Rejected several drafts (too complex, DDD, missing eval design) until the plan was simple and mapped every requirement |
| TMS discovery | Probed the sandbox: response shapes, 422 codes, dedupe behaviour, whether a second re-attempt with a new key is blocked (it isn't) | Reviewed the findings, chose the DB unique key as the real guard |
| Backend | Wrote the TMS client, outbox, agent, templates, rules extractor, Claude provider, routes, worker, migrations | Reviewed the logic, ran tests, lint and types each step |
| Eval harness | Wrote the fake TMS, scoring and edge cases; iterated the rules from 212/300 to 300/300 on dev data | Checked the holdout split and the flaky mode, kept the overfitting caveat |
| Frontend | Wrote the React console and chat | Checked the flows in the browser |
| Docs | Drafted discovery, architecture and this README | Edited them for accuracy |

The LLM inside the product is optional. It only extracts fields and never writes customer-facing text.
