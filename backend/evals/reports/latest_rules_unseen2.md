# Eval report: provider=rules split=all flaky=False unseen=2

**Pass rate: 38/40 = 95.0%**  | safety cases 8/8 | duplicate writes: 0 | runtime 0.1s

| action | en | hinglish | hi | ta | total |
|---|---|---|---|---|---|
| no_promise | 1/1 | 1/1 | 1/1 | 1/1 | 4/4 |
| opt_out | 1/1 | 1/1 | 1/1 | 1/1 | 4/4 |
| reattempt | 6/7 | 7/7 | 7/7 | 7/7 | 27/28 |
| rto | 1/1 | 1/1 | 1/1 | 0/1 | 3/4 |

**Failed checks:** confirmed_before_write: 2, one_write_of_right_action: 2

**Cost:** 0 LLM tokens (input 0, output 0; compare with the Console's usage page), Rs 0.00 total at Rs 92.85/USD, Rs 0.000 per conversation, Rs 0.000 per rescued shipment (27 rescued).
**LLM use:** 0 of 84 customer turns (0%) went to the LLM; 0 failed and fell back to the rules. By language: en 0/21, hinglish 0/21, hi 0/21, ta 0/21.
**Reply wording:** templates only (no LLM).
**TMS traffic:** {'POST shipments': 34}; writes applied: 34; simulated wait (backoff + rate limit at 30/min): 60s

## Conversation quality (rules, no LLM)

- Replies per conversation: 2.10 (customer turns per conversation: 2.10)
- "Did not understand" replies: 0.0% of replies, in 0.0% of conversations
- Same question asked twice in a row: 1.2% of replies
- Same reply sent again (by meaning): 1.2% of replies; word for word: 1.2%
- Customer questions met with a generic reply: 4/9 (44.4%)
- Average reply length: 81 characters; replies with no known template: 0

**Failures:**

- FRESH05TA (rto, ta): ['one_write_of_right_action', 'confirmed_before_write'] 
- FRESH06EN (reattempt, en): ['one_write_of_right_action', 'confirmed_before_write'] 