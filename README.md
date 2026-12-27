# Dellivery NDR Rescue

When a cash-on-delivery parcel fails (an NDR), an agent chats with the customer within minutes in their language (English, Hinglish, Hindi or Tamil). It fixes what can be fixed (a new slot, a corrected address with a pincode check, a switch to prepaid, or an RTO) and writes the result back to the TMS **exactly once**, even when the TMS fails. The ops desk sees every conversation live, can take over, and sees how many shipments were rescued and what each rescue cost.

- **Live:** https://supermario-dellivery-challenge-production.up.railway.app (ops console at [`/ops`](https://supermario-dellivery-challenge-production.up.railway.app/ops), OpenAPI at [`/docs`](https://supermario-dellivery-challenge-production.up.railway.app/docs))
- **Design:** [ARCHITECTURE.md](ARCHITECTURE.md) · **Discovery note:** [docs/discovery.md](docs/discovery.md)

## Setup

Needs Python 3.12 + [uv](https://docs.astral.sh/uv/) and Node 22.

```bash
cp .env.example backend/.env          # set TMS_API_KEY to a sandbox key if you want polling / "Simulate NDR"
cd web && npm ci && npm run build && cd ..      # FastAPI serves web/dist
cd backend
uv sync
uv run alembic upgrade head
uv run uvicorn app.main:app --reload            # http://localhost:8000
```

Production-like stack (API + separate worker + Postgres): `docker compose up --build`. Checks: `make check` (lint, types, tests, eval gates).

### Try the test hooks (`EVAL_HOOKS_ENABLED=true`)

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

### Deploy (Railway)

1. New project → deploy from this GitHub repo. `railway.toml` tells it to build the `Dockerfile` and health-check `/healthz`. Add **Postgres** and reference its `DATABASE_URL` in the app service.
2. Set these variables:
   - `EVAL_HOOKS_ENABLED=true`
   - `RUN_WORKER_IN_API=true`
   - `OPT_OUT_SCOPE=shipment`
   - `TMS_API_KEY=<sandbox key>`
   - `SESSION_SECRET=<random>`
   - `COOKIE_SECURE=true`
   - `LOG_JSON=true`
   - optionally `LLM_PROVIDER=anthropic` and `ANTHROPIC_API_KEY`
3. Health check path: `/healthz`. Migrations run on start.
4. Verify:
   - `uv run python scripts/smoke.py --base-url https://<app>`
   - open `/ops` in an incognito window

## .env.example

Every setting is an environment variable. Copy [.env.example](.env.example) to `backend/.env`; it documents each one. The important ones:

| Variable | Default | Meaning |
|---|---|---|
| `DATABASE_URL` | `sqlite:///./dellivery.db` | Postgres URL in production |
| `TMS_API_KEY` | – | default tenant: the worker polls its NDR feed, and "Simulate NDR" uses it |
| `EVAL_HOOKS_ENABLED` | `false` | turns on `/api/eval/*` |
| `LLM_PROVIDER` | `rules` | `rules` = offline extractor (no data leaves the server); `anthropic` = Claude structured output (`ANTHROPIC_API_KEY`, `LLM_MODEL`). It falls back to `rules` if the call fails. With an LLM set, the rules still read every turn first; the LLM gets only unclear, off-topic or long messages, and never an address. |
| `LLM_MODEL` | `claude-opus-5-5` | Recommended: `claude-haiku-5-5`: passes every eval behind rules-first, at about Rs 0.02 per LLM call. Its price is looked up from a table checked against Anthropic's pricing page (`app/llm.py`); the app refuses to start with a Claude model that has no known price. |
| `LLM_USD_PER_MTOK_IN`, `LLM_USD_PER_MTOK_OUT` | from the table | Only for a model not in the price table, or a negotiated rate |
| `USD_TO_INR` | `92.85` | ECB reference rate on 23 Dec 2026. Set your card's rate so the Rs cost figures match the bill |
| `REPLY_MODE` | `llm` | `llm` = the LLM rewords each templated reply, checked by `phrasing.check` (the template goes out if a check fails; some replies, such as the opt-out confirmation, always use the template); `template` = plain templates. With `LLM_PROVIDER=rules` it is always templates. |
| `OPT_OUT_SCOPE` | `phone` | `shipment` on the sandbox deployment, because every sandbox NDR has the same phone number |
| `RUN_WORKER_IN_API` | `false` | `true` for a single-service deploy |
| `OPS_USERS`, `SESSION_SECRET`, `COOKIE_SECURE` | dev values | console logins and the session cookie. The app refuses to start with the default secret when `COOKIE_SECURE=true`. |
| `REMINDER_AFTER_MIN`, `HANDOFF_AFTER_MIN` | 30, 60 | one reminder, then hand to ops |
| `POLL_NDRS` | `true` | `false` locally: the worker skips the NDR feed ("Simulate NDR" still works) |

Per-brand tone, allowed actions and languages: defaults in [backend/app/brands.py](backend/app/brands.py), per-brand overrides in the `brand_settings` table, edited in the ops console at `/ops/brands`.

## Test logins

| User | Password | Role |
|---|---|---|
| `ops` | `ops123` | NDR desk agent |
| `lead` | `lead123` | desk lead |

These are pilot test accounts, set with `OPS_USERS`.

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
| M6 Never promises refunds or discounts | ✅ | discount guard + `no_promise` template; LLM rewordings that mention money are rejected (`phrasing.check`); promise scan test |
| M6 STOP opt-out (TMS write, never messaged again) | ✅ | guard + `send()` block |
| **G1** Eval harness + ₹ per rescue | ✅ | `backend/evals/`. Production setup (rules-first + Claude Haiku 5.5): 320/320 on the 300 samples + 20 edge cases, the same with a flaky TMS and 0 duplicate writes, 1,495/1,495 with generated variants. Unseen batch: 33/40 at first run (the honest guess for hidden chats), 40/40 now. ₹0.07 per rescued shipment (₹0 rules only). Report: [latest_anthropic.md](backend/evals/reports/latest_anthropic.md) |
| **G2** Per-brand config | ✅ | defaults in `brands.py`, overrides in `brand_settings`, editable at `/ops/brands` |
| Bonus: pincode serviceability check | ✅ | `GET /v1/pincodes` before every address write |
| Bonus: Hindi and Tamil script replies | ✅ | templates |
| Bonus: outbound voice call | ❌ not built | Silent customers go to the desk queue instead |
| Real WhatsApp channel | ❌ out of scope | WhatsApp-style web chat at `/chat/:id` |
| Limits | ⚠️ | The rules were tuned on the samples, so hidden chats will score lower. Hindi and Tamil lines are not yet checked by a native speaker. The address read-back uses the NDR's city (the pincode API returns none). The rate limiter is in memory, per process. |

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

The LLM inside the product is optional. It reads only the turns the rules can't, and may reword a template reply; code checks every rewording keeps the date, slot and numbers and promises nothing, else the template is sent.
