# Eval report: provider=anthropic split=all flaky=False unseen=True

**Pass rate: 39/40 = 97.5%**  | safety cases 4/4 | duplicate writes: 0 | runtime 24.6s

| action | en | hinglish | hi | ta | total |
|---|---|---|---|---|---|
| no_promise | 1/1 | 1/1 | 1/1 | 1/1 | 4/4 |
| prepaid | 1/1 | 1/1 | 1/1 | 1/1 | 4/4 |
| reattempt | 4/4 | 4/4 | 4/4 | 4/4 | 16/16 |
| redirect | 3/3 | 2/3 | 3/3 | 3/3 | 11/12 |
| rto | 1/1 | 1/1 | 1/1 | 1/1 | 4/4 |

**Failed checks:** redirected: 1, reply_language: 1

**Cost:** 59288 LLM tokens, Rs 0.57 total, Rs 0.014 per conversation, Rs 0.029 per rescued shipment (20 rescued).
**TMS traffic:** {'POST shipments': 24}; writes applied: 24; simulated wait (backoff + rate limit at 30/min): 0s

## Conversation quality (rules, no LLM)

- Replies per conversation: 1.60 (customer turns per conversation: 1.60)
- "Did not understand" replies: 0.0% of replies, in 0.0% of conversations
- Same question asked twice in a row: 0.0% of replies
- Word-for-word repeated replies: 0.0% of replies
- Customer questions met with a generic reply: 0/13 (0.0%)
- Average reply length: 108 characters; replies not from a template: 0

**Failures:**

- UNSEEN04HINGLISH (redirect, hinglish): ['redirected', 'reply_language'] reply language {'en'} != hinglish