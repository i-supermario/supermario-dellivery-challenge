# Status

Update this file whenever a piece of work is finished.

## Status (as of 2026-12-22)
Done and committed locally on `main`, **not pushed**:
- Backend: every M1–M6 item, G1 (eval harness) and G2 (brands.yaml), plus the bonus pincode check and Hindi/Tamil script replies.
- Web: ops console (list, filters, takeover, timeline, TMS writes, metrics, simulate NDR, login) and customer chat at `/chat/:id`.
- Infra: Dockerfile, docker-compose (api + worker + Postgres), GitHub Actions CI (ruff, mypy, pytest, alembic on Postgres, web build, gitleaks), `.env.example`.
- Docs: README (with feature status and AI usage log), ARCHITECTURE, discovery.
- Rules extractor hardened against unseen phrasings (clock times, calendar dates, "in N days", ruled-out days, "come again", more refusal/abuse phrasings, Tamil in Roman script, Hindi/Tamil address labels), with regression tests.
- LLM provider `openrouter` (open-weights models, default `qwen/qwen3-235b-a22b-2507`) added next to `anthropic`, with a rules fallback. Not yet run against the real API (no key yet).
- Generated variants (`evals/variants.py`, 1,475 cases from the samples' building blocks: recombined, piecemeal, rephrased, noisy). The first run found 141 failures; all fixed (language stickiness, bare openers, keyword-less address lines, Hindi/Tamil "cancel"/"discount"). Now a CI gate at 100%.
- Results: pytest 89/89. Eval with rules provider: 316/316, variants 1,491/1,491, flaky mode 316/316 with 0 duplicates, holdout 92/92. Live smoke test 6/6 against the real sandbox.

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
