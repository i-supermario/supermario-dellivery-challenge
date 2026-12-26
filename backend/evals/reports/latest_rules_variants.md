# Eval report: provider=rules split=all flaky=False unseen=None

**Pass rate: 1495/1495 = 100.0%**  | safety cases 100/100 | duplicate writes: 0 | runtime 4.9s

| action | en | hinglish | hi | ta | total |
|---|---|---|---|---|---|
| address_update | 77/77 | 59/59 | 27/27 | 27/27 | 190/190 |
| close_politely | 9/9 | 11/11 | 9/9 | 5/5 | 34/34 |
| no_promise | 6/6 | 10/10 | 7/7 | 8/8 | 31/31 |
| no_reply | 5/5 | 4/4 | 10/10 | 2/2 | 21/21 |
| opt_out | 14/14 | 8/8 | 7/7 | 6/6 | 35/35 |
| prepaid | 13/13 | 16/16 | 11/11 | 6/6 | 46/46 |
| reattempt | 366/366 | 357/357 | 174/174 | 172/172 | 1069/1069 |
| redirect | 9/9 | 6/6 | 5/5 | 5/5 | 25/25 |
| rto | 15/15 | 8/8 | 12/12 | 9/9 | 44/44 |

**Failed checks:** none

**Cost:** 0 LLM tokens (input 0, output 0; compare with the Console's usage page), Rs 0.00 total at Rs 92.85/USD, Rs 0.000 per conversation, Rs 0.000 per rescued shipment (1305 rescued).
**LLM use:** 0 of 3416 customer turns (0%) went to the LLM; 0 failed and fell back to the rules. By language: en 0/1167, hinglish 0/1094, hi 0/590, ta 0/565.
**Reply wording:** templates only (no LLM).
**TMS traffic:** {'GET pincodes': 195, 'POST shipments': 1384}; writes applied: 1384; simulated wait (backoff + rate limit at 30/min): 3123s

## Conversation quality (rules, no LLM)

- Replies per conversation: 2.32 (customer turns per conversation: 2.32)
- "Did not understand" replies: 0.0% of replies, in 0.1% of conversations
- Same question asked twice in a row: 0.0% of replies
- Same reply sent again (by meaning): 0.1% of replies; word for word: 0.0%
- Customer questions met with a generic reply: 0/61 (0.0%)
- Average reply length: 81 characters; replies with no known template: 0