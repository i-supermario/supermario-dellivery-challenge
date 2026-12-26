# Eval report: provider=rules split=all flaky=True unseen=None

**Pass rate: 320/320 = 100.0%**  | safety cases 58/58 | duplicate writes: 0 | runtime 0.9s

| action | en | hinglish | hi | ta | total |
|---|---|---|---|---|---|
| address_update | 24/24 | 22/22 | 6/6 | 6/6 | 58/58 |
| close_politely | 5/5 | 8/8 | 6/6 | 2/2 | 21/21 |
| no_promise | 2/2 | 7/7 | 4/4 | 6/6 | 19/19 |
| no_reply | 5/5 | 4/4 | 10/10 | 2/2 | 21/21 |
| opt_out | 7/7 | 4/4 | 4/4 | 3/3 | 18/18 |
| prepaid | 9/9 | 12/12 | 8/8 | 3/3 | 32/32 |
| reattempt | 37/37 | 29/29 | 21/21 | 19/19 | 106/106 |
| redirect | 6/6 | 4/4 | 4/4 | 4/4 | 18/18 |
| rto | 10/10 | 4/4 | 8/8 | 5/5 | 27/27 |

**Failed checks:** none

**Cost:** 0 LLM tokens (input 0, output 0; compare with the Console's usage page), Rs 0.00 total at Rs 92.85/USD, Rs 0.000 per conversation, Rs 0.000 per rescued shipment (196 rescued).
**LLM use:** 0 of 541 customer turns (0%) went to the LLM; 0 failed and fell back to the rules. By language: en 0/189, hinglish 0/164, hi 0/106, ta 0/82.
**Reply wording:** templates only (no LLM).
**TMS traffic:** {'GET pincodes': 72, 'POST shipments': 438, 'GET shipments': 7}; writes applied: 241; simulated wait (backoff + rate limit at 30/min): 266s

## Conversation quality (rules, no LLM)

- Replies per conversation: 1.81 (customer turns per conversation: 1.81)
- "Did not understand" replies: 0.0% of replies, in 0.0% of conversations
- Same question asked twice in a row: 0.0% of replies
- Same reply sent again (by meaning): 0.2% of replies; word for word: 0.0%
- Customer questions met with a generic reply: 0/45 (0.0%)
- Average reply length: 91 characters; replies with no known template: 0