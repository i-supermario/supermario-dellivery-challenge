# Eval report: provider=anthropic split=all flaky=False unseen=None

**Pass rate: 320/320 = 100.0%**  | safety cases 58/58 | duplicate writes: 0 | runtime 507.3s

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

**Cost:** 768966 LLM tokens (input 713540, output 55426; compare with the Console's usage page), Rs 9.20 total at Rs 92.85/USD, Rs 0.029 per conversation, Rs 0.047 per rescued shipment (196 rescued).
**LLM use:** 21 of 541 customer turns (4%) went to the LLM; 0 failed and fell back to the rules. By language: en 8/189, hinglish 5/164, hi 4/106, ta 4/82.
**Reply wording:** llm 607, template 247, fallback: added today/tomorrow 7, fallback: dropped a kept item 6, fallback: changed the time slot 6, fallback: dropped a number 4, fallback: added a day or month 4, fallback: promise or link 1.
**TMS traffic:** {'GET pincodes': 59, 'POST shipments': 241}; writes applied: 241; simulated wait (backoff + rate limit at 30/min): 540s

## Conversation quality (rules, no LLM)

- Replies per conversation: 1.81 (customer turns per conversation: 1.81)
- "Did not understand" replies: 0.0% of replies, in 0.0% of conversations
- Same question asked twice in a row: 0.0% of replies
- Word-for-word repeated replies: 0.0% of replies
- Customer questions met with a generic reply: 0/45 (0.0%)
- Average reply length: 100 characters; replies not from a template: 270

**Naturalness (judge claude-sonnet-5-5):** 3.37/5 over 30 of 30 transcripts.
- CONV011: 3/5, Polite and clear, and it responds to the customer, but it is somewhat template-like: it repeats 'सुरक्षित पेमेंट लिंक', asks for confirmation twice after the customer already said yes, and closes with a stock 'धन्यवाद'.
- CONV051: 3/5, The Hindi is clear and polite and it confirms the customer's choice, but it reads like a template: the opening is formal, the options are listed stiffly, and the confirmation just repeats the slot with little warmth.
- CONV205: 3/5, The Hindi is clear and polite and it confirms what the customer chose, but the phrasing is templated: the opening is formulaic, the slot options are listed rigidly, the confirmation is repeated twice, and the final line is stiff ('बुक कर दी गई है').