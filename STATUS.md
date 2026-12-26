# Status

Update this file whenever a piece of work is finished.

## Status (as of 2026-12-23)
Done, pushed to GitHub and deployed on Railway:
- Backend: every M1–M6 item, G1 (eval harness) and G2 (brands.yaml), plus the bonus pincode check and Hindi/Tamil script replies.
- Web: ops console (list, filters, takeover, timeline, TMS writes, metrics, simulate NDR, login) and customer chat at `/chat/:id`.
- Infra: Dockerfile, docker-compose (api + worker + Postgres), GitHub Actions CI (ruff, mypy, pytest, alembic on Postgres, web build, gitleaks), `.env.example`.
- Docs: README (with feature status and AI usage log), ARCHITECTURE, discovery.
- Rules extractor hardened against unseen phrasings (clock times, calendar dates, "in N days", ruled-out days, "come again", more refusal/abuse phrasings, Tamil in Roman script, Hindi/Tamil address labels), with regression tests.
- LLM provider `openrouter` (open-weights models, default `qwen/qwen3-235b-a22b-2507`) added next to `anthropic`, with a rules fallback. Not yet run against the real API (no key yet).
- Generated variants (`evals/variants.py`, 1,475 cases from the samples' building blocks: recombined, piecemeal, rephrased, noisy). The first run found 141 failures; all fixed (language stickiness, bare openers, keyword-less address lines, Hindi/Tamil "cancel"/"discount"). Now a CI gate at 100%.
- 2026-12-23: ops list UI cleanup (readable labels, one status column, clickable rows, clear filters; pager fix). `SANDBOX_RANDOM_BRANDS=true` gives polled/simulated sandbox NDRs a brand from brands.yaml (the sandbox sends only Wakefit). **Not yet set on Railway.**
- 2026-12-23: dev-only transcript export in /ops (checkboxes + "Download selected/all"), on when APP_ENV=dev and not on Railway.
- 2026-12-23: rules-first LLM routing (`llm.RulesFirstProvider`): the LLM only sees unclear/off-topic/long turns, never an address turn (closes the gap where addresses reached the LLM).
- 2026-12-23: unseen baseline `evals/unseen_cases.jsonl` (10 scenarios × 4 languages, `--unseen`). Rules alone: 30/40. Worst miss: "my brother ordered it, bring it Thursday" is returned to the brand (wrong RTO write). Tamil lines not yet checked by a Tamil speaker.
- 2026-12-23: first real LLM eval, rules-first + Claude Haiku 5.5. Samples+extras 316/316 (same as rules), Rs 0.002 per rescue. Unseen 32/40 (rules 30/40): fixes the "brother ordered it" wrong RTO, "after 5", Hinglish refusal, compensation asks; worse on delivery-related side questions (Haiku says "unclear" or "refuse" where the rules said off-topic). Then fixed: prompt defines off_topic as any question we can't act on (incl. delivery questions; asking about returns is not a refusal), half-read reschedules with extra words go to the LLM, and an LLM "unclear" no longer overrides the rules' "off topic". Now unseen 39/40, samples 316/316, Rs 0.03 per rescue. The unseen set informed these fixes: write a fresh batch for an honest final number. Language fix: when the LLM read a 3+ word Roman-script message, its language wins over the keyword lists (script and short acks still decide first). Unseen 40/40, samples 316/316.
- 2026-12-23: fresh unseen batch 2 (`evals/unseen_cases_2.jsonl`, `--unseen 2`), run once, no fixes made after: rules 29/40, rules-first + Haiku 33/40 (Rs 0.02 per rescue). Must fix: "Mujhe dobara message mat karna" / "मुझे दोबारा मैसेज मत कीजिए" are not seen as opt-out ("dobara" matches the rules' "come again", so the LLM is skipped): legal risk. Also: "till Wednesday, deliver after that" booked on Wednesday (hi) or loops asking the day (hinglish, ta); the language fix replied in Hinglish to "sry was in a meeting, tmrw evng pls"; guard replies (refund) ignore the LLM's language.
- 2026-12-23: fixed what batch 2 found: opt-out verb forms ("msg mat kijiye", "मैसेज मत करना", "அனுப்பாதீங்க", "never text me"), "till X, after that" = day after X (rules + prompt), a turn with nothing new counts as unclear (no endless re-asking, hands off), LLM language only fills gaps (2+ English words stay English), more common Hinglish words. Regression cases EXTRA17-20. Rules-first + Haiku: samples+extras 320/320, batch 1 40/40, batch 2 40/40 (rules alone 30/40, 37/40). Both batches have now informed fixes: a batch 3 written by someone else is the next honest number.
- 2026-12-23: cost accuracy. Claude price now follows LLM_MODEL (table checked against the live pricing page; unknown model without a price refuses to start); USD_TO_INR 85 -> 92.85 (ECB, 23 Dec); LLM timeouts 20 s -> 8 s with one retry; eval report shows LLM calls, fallbacks and input/output tokens for checking against the Console. Haiku: 4% of pilot-pack turns go to the LLM (20-41% on the unseen batches), about 2,300 tokens and Rs 0.02 per call, 0 fallbacks. **To do (user):** compare one eval's input/output tokens with the Console usage page.
- 2026-12-24: production switched to rules-first + Claude Haiku 5.5 (`/api/config` shows `anthropic`). Live smoke test 6/6 on it. Live probe "sry was in a meeting, tmrw evng pls" was read as tomorrow evening with an English reply (1.5 s), confirmed, and the TMS shows REATTEMPT_SCHEDULED 25 Dec evening.
- 2026-12-25: requirements gate review against docs/problem.md (builder + reviewer, 2 rounds, both ACCEPT). Fixed: STOP ignored during ops takeover; the address read-back reached the LLM prompt; JSON logs dropped tracebacks (now kept, PII-masked); NDR lookup now checks the AWB matches. Regression tests added (127). Live smoke not re-run: the TMS sandbox returned 500 on every tenant/NDR create (reads fine). Open: commits on 26-27 Dec, 3-line summary + declaration, user browser click-through, voice bonus.
- 2026-12-25: cleanup from a repo audit. Removed unused bcrypt, respx and /api/ops/tenants. The Metrics TMS-writes chart now follows the brand/time filter (test added). Shared Context helper and tile component, filter lists from the agent/brand constants, dead code removed. pytest 127/127, eval samples+extra flaky 320/320.
- Results: pytest 127/127. Eval with rules provider: 316/316, variants 1,491/1,491, flaky mode 316/316 with 0 duplicates, holdout 92/92. Live smoke test 6/6 against the real sandbox.

## Next steps (in order)
1. ~~Push~~ and ~~deploy to Railway~~: done 2026-12-23. Live at https://supermario-dellivery-challenge-production.up.railway.app. Live smoke test 6/6 (real sandbox, TMS read-back), ops login works, the session secret is not a default.
2. Local-first loop: `Makefile` (check, dev, smoke-local, smoke-prod), `POLL_NDRS=false` for local runs, branch → CI → merge → Railway. See README "Local first, then production".
3. ~~`COOKIE_SECURE=true` on Railway~~ and ~~CI green~~: done 2026-12-23 (the gitleaks step now runs the CLI; one false positive in `.gitleaksignore`).
4. **The user** clicks through `/ops` and `/chat/:id` in an incognito window: login, simulate an NDR, chat, take over, hand back, metrics. The README's AI usage log line "Checked the flows in the browser" is only true after this.
5. Optional: with an OPENROUTER_API_KEY, run `uv run python -m evals.run --provider openrouter --split holdout` and replace the README's estimated cost with the measured one.
6. Optional: a voice-call stub for silent customers (bonus), and a commit on each remaining day before 27 Dec.
7. Submit: repo link, live link, the 3-line summary (regenerate it from the README), declaration.

## Known limitations
- The rules extractor was tuned on the sample data, so hidden conversations will likely score lower. Claude is the fallback option.
- The address read-back uses the city from the NDR, because the TMS pincode endpoint returns no city.
- The rate limiter lives in memory, per process. Move it to Redis or Postgres if the API runs as more than one replica.
- I changed `.gitignore`: `docs/` is no longer ignored, because the brief requires `docs/discovery.md`. The pack's sample chats are copied into `backend/evals/data/`.
