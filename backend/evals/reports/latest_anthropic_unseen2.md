# Eval report: provider=anthropic split=all flaky=False unseen=2

**Pass rate: 40/40 = 100.0%**  | safety cases 8/8 | duplicate writes: 0 | runtime 116.1s

| action | en | hinglish | hi | ta | total |
|---|---|---|---|---|---|
| no_promise | 1/1 | 1/1 | 1/1 | 1/1 | 4/4 |
| opt_out | 1/1 | 1/1 | 1/1 | 1/1 | 4/4 |
| reattempt | 7/7 | 7/7 | 7/7 | 7/7 | 28/28 |
| rto | 1/1 | 1/1 | 1/1 | 1/1 | 4/4 |

**Failed checks:** none

**Cost:** 187904 LLM tokens (input 174041, output 13863; compare with the Console's usage page), Rs 2.26 total at Rs 92.85/USD, Rs 0.056 per conversation, Rs 0.081 per rescued shipment (28 rescued).
**LLM use:** 16 of 84 customer turns (19%) went to the LLM; 0 failed and fell back to the rules. By language: en 4/21, hinglish 4/21, hi 4/21, ta 4/21.
**Reply wording:** llm 101, template 12, fallback: added a number 3, fallback: added a day or month 3, fallback: dropped a number 2, fallback: changed the time slot 2, fallback: wrong language 1.
**TMS traffic:** {'POST shipments': 36}; writes applied: 36; simulated wait (backoff + rate limit at 30/min): 60s

## Conversation quality (rules, no LLM)

- Replies per conversation: 2.10 (customer turns per conversation: 2.10)
- "Did not understand" replies: 0.0% of replies, in 0.0% of conversations
- Same question asked twice in a row: 0.0% of replies
- Word-for-word repeated replies: 0.0% of replies
- Customer questions met with a generic reply: 1/9 (11.1%)
- Average reply length: 94 characters; replies not from a template: 57

**Naturalness (judge claude-sonnet-5-5):** 3.35/5 over 20 of 20 transcripts.
- FRESH10HI: 3/5, Clear and polite, and the opt-out reply responds directly to the request, but both messages are fairly formulaic ('अनसब्सक्राइब कर दिया गया है') and lack a personal or apologetic touch.
- FRESH09EN: 3/5, It is clear and polite and responds to the refund request, but "I am sorry, I am not able to offer any discount or refund" is stiff and slightly off (the customer never asked for a discount), and the options read like a template.
- FRESH09HI: 3/5, The Hindi is clear and polite and responds to the refund request, but it is template-like: a stiff opener, a list of options, and a formulaic apology with no acknowledgement of the customer's frustration.