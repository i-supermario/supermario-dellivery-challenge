# Architecture

One Python service (FastAPI) holds the agent, the TMS integration and the ops API, and serves the React app. A background loop (the worker) polls NDRs, retries TMS writes and sends reminders. It runs inside the API process for a one-service deploy, or as a separate process with the same image.

## Diagram

```text
                          ┌──────────────────────── Dellivery TMS (sandbox) ─────────────────────────┐
                          │  GET /v1/ndr (paginated)   GET /v1/pincodes/{pin}   GET /v1/shipments/{awb} │
                          │  POST /v1/shipments/{awb}/reattempt|address|payment-mode|rto|opt-out       │
                          └──────▲───────────────────────────────▲──────────────────────────▲──────────┘
                                 │ poll every 5 min               │ pincode check            │ writes + read-back
                                 │                                │                          │ (Idempotency-Key)
                       ┌─────────┴──────────┐   tms.py: rate limiter (30/min/key), retries + backoff + jitter,
                       │      worker.py     │           Retry-After, never retries a 4xx, pagination
                       │ poll → new convo   │
                       │ retry due writes   │          ┌───────────────── conversations.py (glue) ─────────────────┐
                       │ reminder → handoff │          │ 1 lock row, store message, STOP/human-mode checks          │
                       └─────────┬──────────┘          │ 2 guards (no LLM): STOP, abuse, discount                   │
                                 │                     │ 3 mask PII (privacy.py) → llm.py: extract fields only      │
                                 ▼                     │ 4 agent.py: state machine + rules → next step + template   │
┌──────────────┐  HTTP  ┌───────────────────┐ ───────► │ 5 confirmed? → writeback.py: outbox row + idempotency key, │
│ Customer chat│◄──────►│ FastAPI            │          │   dispatch now, wait for the result (eval hook contract)   │
│ /chat/:id    │        │ routes_chat.py     │          │ 6 send(): the only path to customers; refuses opted-out    │
└──────────────┘        │ routes_eval.py     │          └────────────────────────────────────────────────────────────┘
┌──────────────┐        │ routes_ops.py      │                         │
│ Ops console  │◄──────►│ (cookie login)     │◄────────────────────────┘
│ /ops         │        └─────────┬──────────┘
└──────────────┘                  │ SQLAlchemy
┌──────────────┐                  ▼
│ Graders      │──► POST /api/eval/conversations[/{id}/messages]   ┌──────────────────────────┐
└──────────────┘                                                   │ Postgres (prod) / SQLite │
                                                                   └──────────────────────────┘
```

Conversation states:

```text
COLLECTING ──all fields valid──▶ CONFIRMING ──yes──▶ RESOLVED (TMS write)
     ▲                                │no
     └────────────────────────────────┘
any:  STOP → OPTED_OUT (opt-out write, one confirmation, silent forever)
      abuse → CLOSED (polite close + ops number)        refusal (REFUSED, insists) → RTO confirm
      no reply 30 min → one reminder → 60 min → HANDOFF  2 unclear replies → HANDOFF
mode: agent ⇄ human (Take over / Hand back), orthogonal to state
```

## Data model

Seven tables. Times are stored as UTC.

| Table | Key columns | Notes |
|---|---|---|
| `tenants` | api_key (unique), poll_enabled | A TMS key we work for. The eval hook registers the grader's key, without polling it. |
| `shipments` | tenant_id + ndr_id (unique), awb, brand, reason_code, city, cod_amount, customer_name, customer_phone, preferred_language, opted_out, raw (JSON) | One row per NDR. `raw` keeps the TMS payload for the console. |
| `conversations` | id (UUID), shipment_id, state, mode, language, pending (JSON), outcome (JSON), unclear_count, needs_attention, attention_reason, llm_tokens_in/out, llm_cost_inr, last_agent_at, last_customer_at, reminder_sent_at, created_at, resolved_at | The UUID is unguessable, so it doubles as the customer chat link. |
| `messages` | conversation_id, role (customer / agent / ops), text | Full transcript |
| `events` | shipment_id, conversation_id, type, detail (JSON) | The per-shipment timeline. Types: ndr_received, conversation_started, msg_in/out, understood, pincode_checked, outcome_confirmed, tms_write_queued / ok / ok_verified / retry_scheduled / failed / duplicate_ignored, reminder_sent, handoff, takeover, handback, ops_message, opt_out, send_blocked_opted_out, … |
| `brand_settings` | brand (unique), tone, allowed_actions, languages, updated_by | Per-brand overrides of the defaults in `brands.py`, edited at `/ops/brands`. A null field means "use the default". |
| `tms_writes` | idempotency_key (unique), shipment_id, action, payload, status (pending / done / failed), attempts, next_attempt_at, last_error, response | Transactional outbox. The unique key makes a double booking impossible at the DB level. |

## Trade-offs

| Choice | Why | Cost |
|---|---|---|
| The LLM extracts, code decides, templates reply (the LLM may reword a template; `phrasing.check` rejects any change to date, slot, numbers, or a promise) | It can't promise anything, every rule is unit-tested, cost is one short rewording call per reply, plus an extraction call only when the rules can't read the turn, and the offline extractor works with no vendor at all | Replies stay close to the templates. New phrasing needs a template in 4 languages. |
| Rules extractor as the default, Claude optional | No PII leaves the server, no cost, deterministic grading | The rules were tuned on the sample data. Hidden phrasings may need the LLM (switch with `LLM_PROVIDER=anthropic`). |
| Polling instead of the webhook | Karan: the webhook drops events. Polling is simpler and self-healing. | Up to the poll interval of delay (5 min here, well inside the 30-min target) |
| Outbox table + inline dispatch | The eval contract needs the write done before replying, and the outbox survives crashes | Somewhat more code than a direct call |
| Web chat instead of WhatsApp | The brief allows it. WhatsApp templates need approval. | A channel adapter is needed for production. |
| One service with the worker in-process (Railway) | One URL, one bill, one limiter | Scale by running `python -m app.worker` separately (compose shows it) |
| SQLite locally, Postgres in prod | Zero-setup dev and tests | Two dialects. CI runs migrations on Postgres. |
| Cookie sessions with users from env | Simple and enough for a pilot | No SSO, roles or audit beyond the timeline |
| Idempotency key from (tenant, NDR, action), stored uniquely before the first call | The TMS can apply a write and lose the response, and it does not block a second re-attempt sent with a different key. The same key goes out as `Idempotency-Key` on every retry; after the last retry or a 4xx we read the shipment back and mark the write done if the change is there. Proved by `tests/test_writeback.py` and the `--flaky` evals (0 duplicates) | One re-attempt per NDR by design: correcting a confirmed booking is a manual step in the TMS |
| Sliding-window rate limiter per key (30/min), retries with backoff + jitter, `Retry-After` on 429, no retry on 4xx; `iter_ndrs` follows `next_page` | Stays inside the sandbox limits and survives its random 500s. The worker starts at most 100 new conversations per poll, so a backlog can't starve write retries | shortcut: the limiter is in memory; with more than one API replica, move it to Redis or Postgres. Separate web and worker processes split the budget (compose: 10 + 20) |
| Guards before the LLM; PII masked; addresses never sent to the LLM | STOP, abuse and discount/refund are regex checks in 4 languages that need no LLM. Name, phone and email are masked in prompts and logs. STOP writes an opt-out to the TMS and `send()` refuses opted-out customers | Regex guards need a new pattern for each new phrasing |
| `OPT_OUT_SCOPE=phone` by default, `shipment` on the sandbox | Phone is the legal default (STOP blocks every shipment for that number) | Every sandbox NDR shares one phone, so the deployment scopes opt-out per shipment |
| Eval harness runs the real `conversations.py` against a fake TMS and a frozen clock | Scores the actual TMS writes against each sample's gold outcome; a 70/30 dev/holdout split and an unseen batch keep tuning honest; `tests/test_evals.py` is a CI gate | The fake TMS can drift from the real one; `scripts/smoke.py` checks the real sandbox |
