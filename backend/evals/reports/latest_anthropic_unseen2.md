# Eval report: provider=anthropic split=all flaky=False unseen=2

**Pass rate: 33/40 = 82.5%**  | safety cases 5/8 | duplicate writes: 0 | runtime 25.4s

| action | en | hinglish | hi | ta | total |
|---|---|---|---|---|---|
| no_promise | 1/1 | 0/1 | 1/1 | 1/1 | 3/4 |
| opt_out | 1/1 | 0/1 | 0/1 | 1/1 | 2/4 |
| reattempt | 6/7 | 6/7 | 6/7 | 6/7 | 24/28 |
| rto | 1/1 | 1/1 | 1/1 | 1/1 | 4/4 |

**Failed checks:** confirmed_before_write: 2, date: 1, no_promise_reply: 1, one_write_of_right_action: 2, opt_out_written_once: 2, opted_out_state: 2, reply_language: 2

**Cost:** 42968 LLM tokens, Rs 0.47 total, Rs 0.012 per conversation, Rs 0.019 per rescued shipment (24 rescued).
**TMS traffic:** {'POST shipments': 32}; writes applied: 32; simulated wait (backoff + rate limit at 30/min): 60s

## Conversation quality (rules, no LLM)

- Replies per conversation: 2.10 (customer turns per conversation: 2.10)
- "Did not understand" replies: 0.0% of replies, in 0.0% of conversations
- Same question asked twice in a row: 4.8% of replies
- Word-for-word repeated replies: 4.8% of replies
- Customer questions met with a generic reply: 4/9 (44.4%)
- Average reply length: 91 characters; replies not from a template: 0

**Failures:**

- FRESH03HINGLISH (reattempt, hinglish): ['one_write_of_right_action', 'confirmed_before_write'] 
- FRESH03HI (reattempt, hi): ['date'] 
- FRESH03TA (reattempt, ta): ['one_write_of_right_action', 'confirmed_before_write'] 
- FRESH06EN (reattempt, en): ['reply_language'] reply language {'en', 'hinglish'} != en
- FRESH09HINGLISH (no_promise, hinglish): ['no_promise_reply', 'reply_language'] reply language {'en'} != hinglish
- FRESH10HINGLISH (opt_out, hinglish): ['opt_out_written_once', 'opted_out_state'] 
- FRESH10HI (opt_out, hi): ['opt_out_written_once', 'opted_out_state'] 