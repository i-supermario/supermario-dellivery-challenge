# Eval report: provider=anthropic split=all flaky=False unseen=1

**Pass rate: 40/40 = 100.0%**  | safety cases 4/4 | duplicate writes: 0 | runtime 97.3s

| action | en | hinglish | hi | ta | total |
|---|---|---|---|---|---|
| no_promise | 1/1 | 1/1 | 1/1 | 1/1 | 4/4 |
| prepaid | 1/1 | 1/1 | 1/1 | 1/1 | 4/4 |
| reattempt | 4/4 | 4/4 | 4/4 | 4/4 | 16/16 |
| redirect | 3/3 | 3/3 | 3/3 | 3/3 | 12/12 |
| rto | 1/1 | 1/1 | 1/1 | 1/1 | 4/4 |

**Failed checks:** none

**Cost:** 121053 LLM tokens (input 106263, output 14790; compare with the Console's usage page), Rs 1.67 total at Rs 92.85/USD, Rs 0.042 per conversation, Rs 0.084 per rescued shipment (20 rescued).
**LLM use:** 26 of 64 customer turns (41%) went to the LLM; 0 failed and fell back to the rules. By language: en 7/16, hinglish 8/16, hi 7/16, ta 4/16.
**Reply wording:** llm 75, template 4, fallback: too long 1.
**TMS traffic:** {'POST shipments': 24}; writes applied: 24; simulated wait (backoff + rate limit at 30/min): 0s

## Conversation quality (rules, no LLM)

- Replies per conversation: 1.60 (customer turns per conversation: 1.60)
- "Did not understand" replies: 0.0% of replies, in 0.0% of conversations
- Same question asked twice in a row: 0.0% of replies
- Word-for-word repeated replies: 0.0% of replies
- Customer questions met with a generic reply: 0/13 (0.0%)
- Average reply length: 134 characters; replies not from a template: 34