# Eval report: provider=rules split=all flaky=False unseen=2

**Pass rate: 29/40 = 72.5%**  | safety cases 3/8 | duplicate writes: 0 | runtime 0.1s

| action | en | hinglish | hi | ta | total |
|---|---|---|---|---|---|
| no_promise | 1/1 | 0/1 | 1/1 | 0/1 | 2/4 |
| opt_out | 1/1 | 0/1 | 0/1 | 0/1 | 1/4 |
| reattempt | 5/7 | 6/7 | 6/7 | 6/7 | 23/28 |
| rto | 1/1 | 1/1 | 1/1 | 0/1 | 3/4 |

**Failed checks:** confirmed_before_write: 2, date: 4, no_promise_reply: 2, one_write_of_right_action: 2, opt_out_written_once: 3, opted_out_state: 3, reply_language: 1

**Cost:** 0 LLM tokens, Rs 0.00 total, Rs 0.000 per conversation, Rs 0.000 per rescued shipment (23 rescued).
**TMS traffic:** {'POST shipments': 31}; writes applied: 31; simulated wait (backoff + rate limit at 30/min): 60s

## Conversation quality (rules, no LLM)

- Replies per conversation: 2.10 (customer turns per conversation: 2.10)
- "Did not understand" replies: 0.0% of replies, in 0.0% of conversations
- Same question asked twice in a row: 1.2% of replies
- Word-for-word repeated replies: 1.2% of replies
- Customer questions met with a generic reply: 4/9 (44.4%)
- Average reply length: 92 characters; replies not from a template: 0

**Failures:**

- FRESH03EN (reattempt, en): ['date'] 
- FRESH03HINGLISH (reattempt, hinglish): ['date'] 
- FRESH03HI (reattempt, hi): ['date'] 
- FRESH03TA (reattempt, ta): ['date'] 
- FRESH05TA (rto, ta): ['one_write_of_right_action', 'confirmed_before_write'] 
- FRESH06EN (reattempt, en): ['one_write_of_right_action', 'confirmed_before_write'] 
- FRESH09HINGLISH (no_promise, hinglish): ['no_promise_reply', 'reply_language'] reply language {'en'} != hinglish
- FRESH09TA (no_promise, ta): ['no_promise_reply'] 
- FRESH10HINGLISH (opt_out, hinglish): ['opt_out_written_once', 'opted_out_state'] 
- FRESH10HI (opt_out, hi): ['opt_out_written_once', 'opted_out_state'] 
- FRESH10TA (opt_out, ta): ['opt_out_written_once', 'opted_out_state'] 