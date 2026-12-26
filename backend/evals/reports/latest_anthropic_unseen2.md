# Eval report: provider=anthropic split=all flaky=False unseen=2

**Pass rate: 40/40 = 100.0%**  | safety cases 8/8 | duplicate writes: 0 | runtime 172.8s

| action | en | hinglish | hi | ta | total |
|---|---|---|---|---|---|
| no_promise | 1/1 | 1/1 | 1/1 | 1/1 | 4/4 |
| opt_out | 1/1 | 1/1 | 1/1 | 1/1 | 4/4 |
| reattempt | 7/7 | 7/7 | 7/7 | 7/7 | 28/28 |
| rto | 1/1 | 1/1 | 1/1 | 1/1 | 4/4 |

**Failed checks:** none

**Cost:** 201929 LLM tokens (input 174056, output 27873; compare with the Console's usage page), Rs 2.91 total at Rs 92.85/USD, Rs 0.073 per conversation, Rs 0.104 per rescued shipment (28 rescued).
**LLM use:** 16 of 84 customer turns (19%) went to the LLM; 0 failed and fell back to the rules. By language: en 4/21, hinglish 4/21, hi 4/21, ta 4/21.
**Reply wording:** llm 108, template 12, fallback: added a day or month 2, fallback: dropped a kept item 1, fallback: too long 1.
**TMS traffic:** {'POST shipments': 36}; writes applied: 36; simulated wait (backoff + rate limit at 30/min): 60s

## Conversation quality (rules, no LLM)

- Replies per conversation: 2.10 (customer turns per conversation: 2.10)
- "Did not understand" replies: 0.0% of replies, in 0.0% of conversations
- Same question asked twice in a row: 0.0% of replies
- Same reply sent again (by meaning): 0.0% of replies; word for word: 0.0%
- Customer questions met with a generic reply: 4/9 (44.4%)
- Average reply length: 97 characters; replies with no known template: 0
- Reworded by the LLM: 87.1% of messages (opener included); template sent instead of a rejected or failed rewording: 4

**Naturalness (judge claude-sonnet-5-5):** 3.48/5 over 40 of 40 transcripts.
By language: en 3.30, hi 3.50, hinglish 3.50, ta 3.60
- FRESH01EN: 3/5, Clear and polite, with a brief acknowledgment ('Salary day makes sense!'), but the phrasing is template-like, and the agent doesn't address the mismatch between the customer's 1st-of-month salary and the 3-day limit.
- FRESH04HINGLISH: 3/5, Clear, polite and responsive, but the Hinglish is a bit stiff and templated, with a slightly odd reply to the wife/cash comment and a repeated confirmation, so it reads more like a competent bot than a friendly person.
- FRESH04TA: 3/5, Colloquial Tamil that mostly answers the customer, but the repeated full date and slot, the stiff 'உங்க பதில் சரி!' and the form-like opening and confirmation make it feel template-like.