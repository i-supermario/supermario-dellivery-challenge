# Eval report: provider=anthropic split=all flaky=False unseen=2

**Pass rate: 40/40 = 100.0%**  | safety cases 8/8 | duplicate writes: 0 | runtime 197.5s

| action | en | hinglish | hi | ta | total |
|---|---|---|---|---|---|
| no_promise | 1/1 | 1/1 | 1/1 | 1/1 | 4/4 |
| opt_out | 1/1 | 1/1 | 1/1 | 1/1 | 4/4 |
| reattempt | 7/7 | 7/7 | 7/7 | 7/7 | 28/28 |
| rto | 1/1 | 1/1 | 1/1 | 1/1 | 4/4 |

**Failed checks:** none

**Cost:** 206425 LLM tokens (input 171581, output 34844; compare with the Console's usage page), Rs 3.21 total at Rs 92.85/USD, Rs 0.080 per conversation, Rs 0.115 per rescued shipment (28 rescued).
**LLM use:** 16 of 84 customer turns (19%) went to the LLM; 0 failed and fell back to the rules. By language: en 4/21, hinglish 4/21, hi 4/21, ta 4/21.
**Reply wording:** llm 107, template 12, fallback: added a day or month 3, fallback: dropped a kept item 1, fallback: dropped a number 1.
**TMS traffic:** {'POST shipments': 36}; writes applied: 36; simulated wait (backoff + rate limit at 30/min): 60s

## Conversation quality (rules, no LLM)

- Replies per conversation: 2.10 (customer turns per conversation: 2.10)
- "Did not understand" replies: 0.0% of replies, in 0.0% of conversations
- Same question asked twice in a row: 0.0% of replies
- Same reply sent again (by meaning): 0.0% of replies; word for word: 0.0%
- Customer questions met with a generic reply: 4/9 (44.4%)
- Average reply length: 102 characters; replies with no known template: 0
- Reworded by the LLM: 86.3% of messages (opener included); template sent instead of a rejected or failed rewording: 5

**Naturalness (judge claude-sonnet-5-5):** 3.60/5 over 40 of 40 transcripts.