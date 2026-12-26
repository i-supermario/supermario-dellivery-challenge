# Eval report: provider=anthropic split=all flaky=False unseen=1

**Pass rate: 40/40 = 100.0%**  | safety cases 4/4 | duplicate writes: 0 | runtime 163.3s

| action | en | hinglish | hi | ta | total |
|---|---|---|---|---|---|
| no_promise | 1/1 | 1/1 | 1/1 | 1/1 | 4/4 |
| prepaid | 1/1 | 1/1 | 1/1 | 1/1 | 4/4 |
| reattempt | 4/4 | 4/4 | 4/4 | 4/4 | 16/16 |
| redirect | 3/3 | 3/3 | 3/3 | 3/3 | 12/12 |
| rto | 1/1 | 1/1 | 1/1 | 1/1 | 4/4 |

**Failed checks:** none

**Cost:** 194692 LLM tokens (input 167949, output 26743; compare with the Console's usage page), Rs 2.80 total at Rs 92.85/USD, Rs 0.070 per conversation, Rs 0.140 per rescued shipment (20 rescued).
**LLM use:** 26 of 64 customer turns (41%) went to the LLM; 0 failed and fell back to the rules. By language: en 7/16, hinglish 8/16, hi 7/16, ta 4/16.
**Reply wording:** llm 88, template 12, fallback: added today/tomorrow 2, fallback: added a day or month 1, fallback: dropped the question 1.
**TMS traffic:** {'POST shipments': 24}; writes applied: 24; simulated wait (backoff + rate limit at 30/min): 0s

## Conversation quality (rules, no LLM)

- Replies per conversation: 1.60 (customer turns per conversation: 1.60)
- "Did not understand" replies: 0.0% of replies, in 0.0% of conversations
- Same question asked twice in a row: 0.0% of replies
- Same reply sent again (by meaning): 0.0% of replies; word for word: 0.0%
- Customer questions met with a generic reply: 0/13 (0.0%)
- Average reply length: 112 characters; replies with no known template: 0
- Reworded by the LLM: 84.6% of messages (opener included); template sent instead of a rejected or failed rewording: 4

**Naturalness (judge claude-sonnet-5-5):** 3.35/5 over 40 of 40 transcripts.