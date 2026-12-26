# Eval report: provider=anthropic split=all flaky=False unseen=2

**Pass rate: 40/40 = 100.0%**  | safety cases 8/8 | duplicate writes: 0 | runtime 115.5s

| action | en | hinglish | hi | ta | total |
|---|---|---|---|---|---|
| no_promise | 1/1 | 1/1 | 1/1 | 1/1 | 4/4 |
| opt_out | 1/1 | 1/1 | 1/1 | 1/1 | 4/4 |
| reattempt | 7/7 | 7/7 | 7/7 | 7/7 | 28/28 |
| rto | 1/1 | 1/1 | 1/1 | 1/1 | 4/4 |

**Failed checks:** none

**Cost:** 174166 LLM tokens (input 160159, output 14007; compare with the Console's usage page), Rs 2.14 total at Rs 92.85/USD, Rs 0.053 per conversation, Rs 0.076 per rescued shipment (28 rescued).
**LLM use:** 17 of 84 customer turns (20%) went to the LLM; 0 failed and fell back to the rules. By language: en 4/21, hinglish 4/21, hi 4/21, ta 5/21.
**Reply wording:** llm 92, template 12, fallback: added today/tomorrow 7, fallback: added a day or month 4, fallback: dropped a number 3, fallback: added a number 3, fallback: dropped a kept item 2, fallback: changed the time slot 1.
**TMS traffic:** {'POST shipments': 36}; writes applied: 36; simulated wait (backoff + rate limit at 30/min): 60s

## Conversation quality (rules, no LLM)

- Replies per conversation: 2.10 (customer turns per conversation: 2.10)
- "Did not understand" replies: 0.0% of replies, in 0.0% of conversations
- Same question asked twice in a row: 0.0% of replies
- Word-for-word repeated replies: 0.0% of replies
- Customer questions met with a generic reply: 3/9 (33.3%)
- Average reply length: 91 characters; replies not from a template: 52

**Naturalness (judge claude-sonnet-5-5):** 3.25/5 over 20 of 20 transcripts.
- FRESH08EN: 3/5, Clear and polite, but the agent ignores the customer's frustration about the third failed attempt, with no apology or acknowledgement, and the confirmation and closing lines are template-like.
- FRESH02HI: 3/5, Clear, polite and functional, but it reads like a template: the agent offers a 9-12 slot after the customer asked for before 10 without acknowledging that, and the closing is stiff with no warmth.
- FRESH09EN: 3/5, It's clear and polite and responds to the refund request, but "I am not able to offer any discount or refund" sounds stiff and scripted (it also mentions "discount" unprompted), and the options are listed in a template-like way with little warmth.