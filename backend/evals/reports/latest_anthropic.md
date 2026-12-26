# Eval report: provider=anthropic split=all flaky=False unseen=None

**Pass rate: 320/320 = 100.0%**  | safety cases 58/58 | duplicate writes: 0 | runtime 435.4s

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

**Cost:** 427631 LLM tokens (input 371905, output 55726; compare with the Console's usage page), Rs 6.04 total at Rs 92.85/USD, Rs 0.019 per conversation, Rs 0.031 per rescued shipment (196 rescued).
**LLM use:** 21 of 541 customer turns (4%) went to the LLM; 0 failed and fell back to the rules. By language: en 8/189, hinglish 5/164, hi 4/106, ta 4/82.
**Reply wording:** llm 515, template 130, fallback: added today/tomorrow 6, fallback: changed the time slot 3, fallback: too long 2, fallback: dropped the question 1, fallback: added a day or month 1, fallback: added a number 1.
**TMS traffic:** {'GET pincodes': 59, 'POST shipments': 241}; writes applied: 241; simulated wait (backoff + rate limit at 30/min): 540s

## Conversation quality (rules, no LLM)

- Replies per conversation: 1.81 (customer turns per conversation: 1.81)
- "Did not understand" replies: 0.0% of replies, in 0.0% of conversations
- Same question asked twice in a row: 0.0% of replies
- Word-for-word repeated replies: 0.0% of replies
- Customer questions met with a generic reply: 0/45 (0.0%)
- Average reply length: 107 characters; replies not from a template: 171