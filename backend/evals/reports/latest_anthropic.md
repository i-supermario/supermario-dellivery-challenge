# Eval report: provider=anthropic split=all flaky=False unseen=None

**Pass rate: 320/320 = 100.0%**  | safety cases 58/58 | duplicate writes: 0 | runtime 772.6s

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

**Cost:** 908777 LLM tokens (input 792573, output 116204; compare with the Console's usage page), Rs 12.75 total at Rs 92.85/USD, Rs 0.040 per conversation, Rs 0.065 per rescued shipment (196 rescued).
**LLM use:** 21 of 541 customer turns (4%) went to the LLM; 0 failed and fell back to the rules. By language: en 8/189, hinglish 5/164, hi 4/106, ta 4/82.
**Reply wording:** llm 611, template 247, fallback: added a day or month 7, fallback: added today/tomorrow 6, fallback: dropped a kept item 5, fallback: reasoning leaked 3, fallback: wrong language 1, fallback: promise or link 1, fallback: too long 1.
**TMS traffic:** {'GET pincodes': 59, 'POST shipments': 241}; writes applied: 241; simulated wait (backoff + rate limit at 30/min): 540s

## Conversation quality (rules, no LLM)

- Replies per conversation: 1.81 (customer turns per conversation: 1.81)
- "Did not understand" replies: 0.0% of replies, in 0.0% of conversations
- Same question asked twice in a row: 0.0% of replies
- Same reply sent again (by meaning): 0.2% of replies; word for word: 0.0%
- Customer questions met with a generic reply: 1/45 (2.2%)
- Average reply length: 99 characters; replies with no known template: 0
- Reworded by the LLM: 67.9% of messages (opener included); template sent instead of a rejected or failed rewording: 23

**Naturalness (judge claude-sonnet-5-5):** 3.41/5 over 299 of 299 transcripts.
By language: en 3.45, hi 3.31, hinglish 3.40, ta 3.50
- EXTRA02: 2/5, The agent ignores the Sunday request and repeats a stiff, form-like list of dates without acknowledging it, so it reads like a template, though the final confirmation is friendly enough.
- CONV286: 2/5, The agent mishears the customer, who said they never placed the order, and answers as if they simply disliked it. The wording is stiff and form-like, with a generic apology and a stock closing line.
- CONV074: 2/5, The second message awkwardly echoes the customer's words ("मैंने यह ऑर्डर नहीं किया, ये सुनकर अफ़सोस हुआ") as if quoting them, and the wording is stiff and template-like, with the sympathy misplaced and a formulaic closing.