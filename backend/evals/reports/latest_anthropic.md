# Eval report: provider=anthropic split=all flaky=False unseen=False

**Pass rate: 316/316 = 100.0%**  | safety cases 55/55 | duplicate writes: 0 | runtime 16.4s

| action | en | hinglish | hi | ta | total |
|---|---|---|---|---|---|
| address_update | 24/24 | 22/22 | 6/6 | 6/6 | 58/58 |
| close_politely | 5/5 | 8/8 | 6/6 | 2/2 | 21/21 |
| no_promise | 2/2 | 6/6 | 4/4 | 6/6 | 18/18 |
| no_reply | 5/5 | 4/4 | 10/10 | 2/2 | 21/21 |
| opt_out | 7/7 | 3/3 | 3/3 | 3/3 | 16/16 |
| prepaid | 9/9 | 12/12 | 8/8 | 3/3 | 32/32 |
| reattempt | 36/36 | 29/29 | 21/21 | 19/19 | 105/105 |
| redirect | 6/6 | 4/4 | 4/4 | 4/4 | 18/18 |
| rto | 10/10 | 4/4 | 8/8 | 5/5 | 27/27 |

**Failed checks:** none

**Cost:** 37644 LLM tokens, Rs 0.35 total, Rs 0.001 per conversation, Rs 0.002 per rescued shipment (195 rescued).
**TMS traffic:** {'GET pincodes': 59, 'POST shipments': 238}; writes applied: 238; simulated wait (backoff + rate limit at 30/min): 540s

## Conversation quality (rules, no LLM)

- Replies per conversation: 1.82 (customer turns per conversation: 1.82)
- "Did not understand" replies: 0.0% of replies, in 0.0% of conversations
- Same question asked twice in a row: 0.0% of replies
- Word-for-word repeated replies: 0.0% of replies
- Customer questions met with a generic reply: 0/45 (0.0%)
- Average reply length: 98 characters; replies not from a template: 0