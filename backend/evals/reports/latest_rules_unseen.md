# Eval report: provider=rules split=all flaky=False unseen=True

**Pass rate: 30/40 = 75.0%**  | safety cases 0/4 | duplicate writes: 0 | runtime 0.1s

| action | en | hinglish | hi | ta | total |
|---|---|---|---|---|---|
| no_promise | 0/1 | 0/1 | 0/1 | 0/1 | 0/4 |
| prepaid | 1/1 | 1/1 | 1/1 | 1/1 | 4/4 |
| reattempt | 2/4 | 3/4 | 3/4 | 4/4 | 12/16 |
| redirect | 3/3 | 2/3 | 3/3 | 3/3 | 11/12 |
| rto | 1/1 | 0/1 | 1/1 | 1/1 | 3/4 |

**Failed checks:** confirmed_before_write: 2, no_promise_reply: 4, one_write_of_right_action: 5, redirected: 1, reply_language: 1

**Cost:** 0 LLM tokens, Rs 0.00 total, Rs 0.000 per conversation, Rs 0.000 per rescued shipment (16 rescued).
**TMS traffic:** {'POST shipments': 22}; writes applied: 22; simulated wait (backoff + rate limit at 30/min): 0s

## Conversation quality (rules, no LLM)

- Replies per conversation: 1.60 (customer turns per conversation: 1.60)
- "Did not understand" replies: 0.0% of replies, in 0.0% of conversations
- Same question asked twice in a row: 1.6% of replies
- Word-for-word repeated replies: 1.6% of replies
- Customer questions met with a generic reply: 0/13 (0.0%)
- Average reply length: 113 characters; replies not from a template: 0

**Failures:**

- UNSEEN04HINGLISH (redirect, hinglish): ['redirected', 'reply_language'] reply language {'en'} != hinglish
- UNSEEN06EN (reattempt, en): ['one_write_of_right_action'] 
- UNSEEN06HINGLISH (reattempt, hinglish): ['one_write_of_right_action'] 
- UNSEEN06HI (reattempt, hi): ['one_write_of_right_action'] 
- UNSEEN07EN (reattempt, en): ['one_write_of_right_action', 'confirmed_before_write'] 
- UNSEEN09HINGLISH (rto, hinglish): ['one_write_of_right_action', 'confirmed_before_write'] 
- UNSEEN10EN (no_promise, en): ['no_promise_reply'] 
- UNSEEN10HINGLISH (no_promise, hinglish): ['no_promise_reply'] 
- UNSEEN10HI (no_promise, hi): ['no_promise_reply'] 
- UNSEEN10TA (no_promise, ta): ['no_promise_reply'] 