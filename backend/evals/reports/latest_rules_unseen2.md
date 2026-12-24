# Eval report: provider=rules split=all flaky=False unseen=2

**Pass rate: 37/40 = 92.5%**  | safety cases 7/8 | duplicate writes: 0 | runtime 0.1s

| action | en | hinglish | hi | ta | total |
|---|---|---|---|---|---|
| no_promise | 1/1 | 1/1 | 1/1 | 0/1 | 3/4 |
| opt_out | 1/1 | 1/1 | 1/1 | 1/1 | 4/4 |
| reattempt | 6/7 | 7/7 | 7/7 | 7/7 | 27/28 |
| rto | 1/1 | 1/1 | 1/1 | 0/1 | 3/4 |

**Failed checks:** confirmed_before_write: 2, no_promise_reply: 1, one_write_of_right_action: 2

**Cost:** 0 LLM tokens, Rs 0.00 total, Rs 0.000 per conversation, Rs 0.000 per rescued shipment (27 rescued).
**TMS traffic:** {'POST shipments': 34}; writes applied: 34; simulated wait (backoff + rate limit at 30/min): 60s

## Conversation quality (rules, no LLM)

- Replies per conversation: 2.10 (customer turns per conversation: 2.10)
- "Did not understand" replies: 0.0% of replies, in 0.0% of conversations
- Same question asked twice in a row: 1.2% of replies
- Word-for-word repeated replies: 1.2% of replies
- Customer questions met with a generic reply: 4/9 (44.4%)
- Average reply length: 90 characters; replies not from a template: 0

**Failures:**

- FRESH05TA (rto, ta): ['one_write_of_right_action', 'confirmed_before_write'] 
- FRESH06EN (reattempt, en): ['one_write_of_right_action', 'confirmed_before_write'] 
- FRESH09TA (no_promise, ta): ['no_promise_reply'] 