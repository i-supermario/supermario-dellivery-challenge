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

## One message, end to end

1. **Lock.** `handle_customer_message` locks the conversation row (`SELECT … FOR UPDATE`), so two fast messages can't both confirm.
2. **Record.** The message and a timeline event are stored.
3. **Silence checks.** Opted out → silence. Human mode → silence (ops is typing).
4. **Guards.** Regex checks for STOP, abuse and discount/refund run first in 4 languages and need no LLM. "stop wasting my time" counts as abuse, not opt-out.
5. **Extract.** Otherwise the text, with name, phone and email masked, goes to the extractor. It returns a Pydantic `Extraction`: intent, language, day_offset, slot, line1, landmark, pincode. With an LLM configured, `RulesFirstProvider` runs the rules first and calls the LLM only when they return unclear or off-topic, or the message is long (over 12 words). Address turns (we asked for an address part, or the message holds a pincode-like number or an address word) are always read by the rules: addresses never reach a third-party AI.
   - Providers: `rules` (offline, default) or `anthropic` (Claude structured output).
   - If Claude fails, the rules extractor runs instead.
6. **Decide.** `agent.decide` is a pure function of state, pending fields, extraction and context. It validates the date (0..3 days, no Sunday, the slot hasn't passed), the 6-digit pincode, serviceability via the TMS, and the brand's allowed actions. It returns the next state plus reply **template keys**. It never returns free text.
7. **Write.** On "yes" in CONFIRMING:
   - In one transaction: store the outcome and insert a `tms_writes` row whose idempotency key is `sha256(tenant:ndr:action)`.
   - Then dispatch inline, so the eval hook returns only after the write.
   - Outcomes: done → "rescheduled" reply. Still failing → "being processed" reply; the worker keeps retrying and ops are flagged. Rejected → handoff.
8. **Send.** `send()` stores and returns the reply. It is the only path to a customer and refuses opted-out customers.

## Conversation states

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

## How the hard parts are handled

**Idempotency under lost responses.** The TMS can apply a write and then return a 500 or time out. We:
1. derive the key from (tenant, NDR, action), never from time or a random value, and store it uniquely before the first call
2. send it as `Idempotency-Key` on every retry, from the request path or the worker
3. if retries run out or the TMS says 4xx, read the shipment back (`GET /v1/shipments/{awb}`); if the change is visible, mark the write done (`tms_write_ok_verified`)

The sandbox does **not** stop a second re-attempt sent with a *different* key (we checked), so the DB unique key is the real guard.

Proved by:
- `tests/test_writeback.py` (lost response → exactly one applied write)
- the eval harness in `--flaky` mode: 316 conversations with random 500s, 429s and lost responses, and 0 duplicates

**Rate limit.** A sliding-window limiter per key, 30/min by default. The client sleeps until a slot frees. 429 honours `Retry-After`. If web and worker run as separate processes they split the budget (compose uses 10 + 20).

shortcut: in-memory limiter. With more than one API replica, move it to Redis or Postgres.

**Pagination.** `iter_ndrs` walks `page` until `next_page` is null. The worker caps new conversations per poll at 100, so one huge backlog doesn't starve write retries.

**Safety.**
- PII masking runs on LLM input, and a structlog processor masks log fields. Address turns never go to the LLM at all (`llm.RulesFirstProvider`).
- Replies come only from templates, and a test scans all templates in all 4 languages for promise words.
- STOP is checked before the LLM, triggers a TMS opt-out write and is enforced in `send()`.
- `OPT_OUT_SCOPE=phone` blocks every shipment for that phone (legal default). `shipment` exists because every sandbox NDR shares one phone number.

**Multilingual.** Language detection:
- Devanagari → `hi`, Tamil script → `ta`
- Roman script with Hinglish markers → `hinglish`, otherwise `en`
- short Roman replies like "ok" keep the current language

The language sticks to the conversation. Templates exist in all four. Date words are understood in each: kal, parso, कल, परसों, நாளை, weekday names (Monday, somvar, திங்கள்…).

**Per-brand config**: tone (friendly or formal greeting), allowed actions (e.g. no prepaid for one brand), languages offered. The defaults are in code (`backend/app/brands.py`). A brand's overrides are a row in `brand_settings` (a null field means "use the default"), edited in the ops console under Brands (`GET/PUT/DELETE /api/ops/brands`). The config is read from the DB on every use, with no cache, so an edit applies from the customer's next message in the API and the worker alike. The migration seeds the brands that used to be in `brands.yaml`.

## Eval harness (`backend/evals`)

- It replays the 300 sample conversations, plus 16 hand-written edge cases, through the **real** `conversations.py`.
- `--variants` adds 1,475 cases generated from the samples' building blocks (`evals/variants.py`): every opener × day × slot and address × landmark × pincode style, the same answers given one piece per message, other ways to say yes/STOP/cancel/pay online, disallowed days and bad pincodes followed by a correction, and noisy typing. The gold outcome is known by construction.
- Only the edges are fake: an in-memory TMS reached by the real HTTP client (with optional 500s, 429s and lost responses), in-memory SQLite, and a frozen clock (Monday 10:00 IST).
- Scoring checks the actual TMS writes against each sample's gold outcome, plus global checks: reply language, no promise words, no duplicate writes, writes only after confirmation.
- A fixed 70/30 dev/holdout split by hash keeps tuning honest.
- `tests/test_evals.py` runs it as a CI gate (samples ≥97%, variants 100%).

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

## Walkthrough notes

**"You rescheduled my customer to the wrong day" (role-play with Ritu).**
1. Open the shipment in the console. The timeline shows each piece of evidence with a timestamp:
   - what the customer typed (`msg_in`)
   - what we understood (`understood`: intent, and whether the rules or the LLM read it)
   - whether the LLM reworded the reply, and whether `check()` let it through (`reply_worded`)
   - the exact read-back we sent ("So that's Thu, 24 Dec, morning. Shall I book it?")
   - the customer's "yes", then `outcome_confirmed` with the date and slot we booked
   - the TMS write: payload, idempotency key, attempts
2. Two possible outcomes:
   - The customer confirmed the wrong date: own it anyway. The read-back shows the weekday **and** the date. The desk re-books in the TMS: our key is one per NDR and action, so our system will not send a second re-attempt by design. A "correct booking" button in the console is the first thing to add.
   - We wrote something other than what was confirmed: that's a bug. Add the phrase to `extra_cases.jsonl`, fix it, and the eval gate stops a regression.
3. Either way, no double booking happened: one key per NDR.

**Week-1 measures:**
- reach rate within 30 min
- reply rate
- rescued % by reason × language × brand
- re-attempt delivery success (from the TMS)
- wrong-write rate (ops corrections ÷ writes)
- opt-out rate
- handoff rate and desk time per handoff
- TMS write latency and retries
- ₹ LLM cost per rescue
- a sample of 50 transcripts reviewed by Fatima's team
