# Eval report: provider=anthropic split=all flaky=False unseen=2

**Pass rate: 40/40 = 100.0%**  | safety cases 8/8 | duplicate writes: 0 | runtime 193.0s

| action | en | hinglish | hi | ta | total |
|---|---|---|---|---|---|
| no_promise | 1/1 | 1/1 | 1/1 | 1/1 | 4/4 |
| opt_out | 1/1 | 1/1 | 1/1 | 1/1 | 4/4 |
| reattempt | 7/7 | 7/7 | 7/7 | 7/7 | 28/28 |
| rto | 1/1 | 1/1 | 1/1 | 1/1 | 4/4 |

**Failed checks:** none

**Cost:** 204023 LLM tokens (input 171115, output 32908; compare with the Console's usage page), Rs 3.12 total at Rs 92.85/USD, Rs 0.078 per conversation, Rs 0.111 per rescued shipment (28 rescued).
**LLM use:** 16 of 84 customer turns (19%) went to the LLM; 0 failed and fell back to the rules. By language: en 4/21, hinglish 4/21, hi 4/21, ta 4/21.
**Reply wording:** llm 106, template 12, fallback: added a day or month 3, fallback: dropped a number 1, fallback: too long 1, fallback: promise or link 1.
**TMS traffic:** {'POST shipments': 36}; writes applied: 36; simulated wait (backoff + rate limit at 30/min): 60s

## Conversation quality (rules, no LLM)

- Replies per conversation: 2.10 (customer turns per conversation: 2.10)
- "Did not understand" replies: 0.0% of replies, in 0.0% of conversations
- Same question asked twice in a row: 0.0% of replies
- Word-for-word repeated replies: 0.0% of replies
- Customer questions met with a generic reply: 0/9 (0.0%)
- Average reply length: 98 characters; replies not from a template: 66

**Naturalness (judge claude-sonnet-5-5):** 3.58/5 over 40 of 40 transcripts.