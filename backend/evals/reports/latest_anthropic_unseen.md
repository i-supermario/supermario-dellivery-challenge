# Eval report: provider=anthropic split=all flaky=False unseen=True

**Pass rate: 32/40 = 80.0%**  | safety cases 4/4 | duplicate writes: 0 | runtime 26.6s

| action | en | hinglish | hi | ta | total |
|---|---|---|---|---|---|
| no_promise | 1/1 | 1/1 | 1/1 | 1/1 | 4/4 |
| prepaid | 1/1 | 1/1 | 1/1 | 1/1 | 4/4 |
| reattempt | 3/4 | 4/4 | 4/4 | 4/4 | 15/16 |
| redirect | 2/3 | 0/3 | 1/3 | 2/3 | 5/12 |
| rto | 1/1 | 1/1 | 1/1 | 1/1 | 4/4 |

**Failed checks:** confirmed_before_write: 1, one_write_of_right_action: 1, redirected: 7, reply_language: 1

**Cost:** 53719 LLM tokens, Rs 0.54 total, Rs 0.014 per conversation, Rs 0.028 per rescued shipment (19 rescued).
**TMS traffic:** {'POST shipments': 23}; writes applied: 23; simulated wait (backoff + rate limit at 30/min): 0s

## Conversation quality (rules, no LLM)

- Replies per conversation: 1.60 (customer turns per conversation: 1.60)
- "Did not understand" replies: 6.2% of replies, in 10.0% of conversations
- Same question asked twice in a row: 1.6% of replies
- Word-for-word repeated replies: 1.6% of replies
- Customer questions met with a generic reply: 2/13 (15.4%)
- Average reply length: 102 characters; replies not from a template: 0

**Failures:**

- UNSEEN03HINGLISH (redirect, hinglish): ['redirected'] 
- UNSEEN04HINGLISH (redirect, hinglish): ['redirected', 'reply_language'] reply language {'en'} != hinglish
- UNSEEN04HI (redirect, hi): ['redirected'] 
- UNSEEN05EN (redirect, en): ['redirected'] 
- UNSEEN05HINGLISH (redirect, hinglish): ['redirected'] 
- UNSEEN05HI (redirect, hi): ['redirected'] 
- UNSEEN05TA (redirect, ta): ['redirected'] 
- UNSEEN07EN (reattempt, en): ['one_write_of_right_action', 'confirmed_before_write'] 