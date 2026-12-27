# NDR Rescue: discovery note

Sources: Ritu's client brief, the kick-off call (Ritu / Karan / Fatima), 2,000 NDR events, 300 sample chats, and probing the TMS sandbox.

## Users

| Who | What they need from this |
|---|---|
| **Customer** (COD buyer) | Fix the delivery in their own language, in a minute, without a phone call. Never be spammed after saying STOP. |
| **NDR desk agents** (40 people, Gurugram; lead: Fatima) | See every conversation and jump in when the bot is stuck. Work only on cases that need a human. |
| **Ops head** (Ritu) | Fewer RTOs: how many we rescued, how fast, and the ₹ cost per rescue (finance wants under ₹10). |
| **TMS team** (Karan) | No load spikes (30 req/min per key), no duplicate writes. A double-booked re-attempt penalises the courier. |
| **Brands** (2,000; 8 in the pilot data) | Lower RTO cost, no promises made in their name (refunds, discounts, free delivery). |
| **Legal** | No phone numbers or addresses in third-party AI logs. STOP is honoured for good. |

## Today's process

1. The courier fails a COD delivery and the TMS records an NDR. Pilot mix: not reachable 38%, address issue 23%, future delivery 14%, refused 13%, COD not ready 12%.
2. NDRs land in a spreadsheet. The desk calls customers one by one.
3. They reach about **35%**, usually **after** the courier has already marked the parcel for return.
4. What happens on a call is typed into the TMS by hand. Nothing records what was said or promised.
5. Result: **31% RTO** on pilot brands, at ₹150–200 two-way freight each. Brands are leaving over it.

Language reality (from Fatima, and confirmed in the data): Hinglish in Roman script in the north, Tamil script in Tamil Nadu, Devanagari among older customers in UP/Bihar. Preferred language is set on 69% of NDRs (hi 34%, en 23%, ta 13%) and missing on 31%.

## What we are building

When an NDR arrives, chat with the customer within minutes, in their language, and fix what can be fixed:
- a new slot (today to +3 days, no Sundays, morning/afternoon/evening)
- a corrected address (house/street + landmark + a pincode the TMS serves)
- a switch to prepaid
- or a gentle RTO when they insist they didn't order

Confirm with the customer, write to the TMS exactly once, and show everything to the desk.

## Success metrics

| Metric | Today | Pilot target (4 weeks) | How we measure |
|---|---|---|---|
| RTO rate, pilot brands | 31% | **< 24%** | TMS outcome per shipment |
| Re-attempt success (delivered on the rescheduled run) | unknown | **> 70%** | TMS delivery status after our write |
| Median time to resolve | hours–days | **< 2 h** | first message → confirmed outcome (console metric) |
| Reach: first message within 30 min of the NDR | ~35% reached, late | **> 95%** | NDR attempted_at → first message |
| Rescued % of contacted | – | tracked daily | (re-attempt + address + prepaid written) ÷ contacted |
| ₹ AI cost per rescued shipment | – | **< ₹10** | LLM tokens × price ÷ rescues (console + eval harness) |
| Guard-rails | – | **0** | duplicate TMS writes, messages after STOP, promise words |

## Scope

**In:**
- all 5 failure reasons
- 4 languages (English, Hinglish, Hindi in Devanagari, Tamil in Tamil script)
- a WhatsApp-style web chat
- NDR polling with pagination
- TMS writes: re-attempt, address, prepaid, RTO, opt-out. All idempotent, with retries and rate limiting.
- the pincode serviceability check
- one reminder, then a handoff to the desk
- ops console: live list, filters, transcript, takeover, timeline, metrics
- per-brand tone, actions and languages
- the eval harness on the 300 sample chats

**Out (pilot):**
- real WhatsApp Business API: templates and approval take weeks. The web chat has the same message model, so it is a channel swap.
- the TMS webhook: Karan says it drops events, so we poll instead.
- the payment link itself: the TMS sends it.
- voice calls
- brand self-service config UI: brands do not log in. The desk lead edits per-brand settings at `/ops/brands`.
- multi-region scale-out

## Risks and how we handle them

| Risk | Mitigation |
|---|---|
| **Double-booked re-attempt** (TMS loses the response to a write that succeeded) | A unique key per NDR and action in our DB, sent as `Idempotency-Key`. Every retry reuses it. Read back the shipment before giving up. Tested with a fake TMS that drops responses. |
| TMS outages / 30 req/min limit | Backoff + jitter, honour `Retry-After`, client-side rate limiter, outbox table retried by a worker. The customer is told "being processed" and the desk is alerted if a write keeps failing. |
| PII reaching the AI vendor | Name, phone and email are masked before every LLM call and in logs. The stored address is never sent. Typed street text is needed to extract the address, so it is a declared residual risk: use a zero-retention provider, or the offline rules extractor (the default). |
| The bot promises a discount or refund | The LLM only extracts fields and may reword a template; a code check rejects any rewording that adds money, links, numbers or days. Templates are scanned for promise words in a test, and discount requests get a fixed "can't offer that" reply. |
| Messaging after STOP | Detected before the LLM runs. Opt-out write to the TMS. One confirmation, then the single send function refuses that customer. |
| Wrong language or misread date ("parso", Sunday, 5-digit pincode) | Script detection plus Hinglish markers. Dates and pincodes are validated in code. The outcome is always read back for a "yes" before writing. |
| "Never ordered" (sometimes a relative ordered) | Ask once, then RTO without arguing (per Ritu). |
| Silent customers | One reminder after 30 min, then the desk queue. No spam. |
| LLM outage or bad output | Fall back to the offline rules extractor. Two unclear replies hand off to the desk. |

## Open questions for week 1

- Does a re-attempt count as a success when the second attempt is delivered? Confirm the TMS status we read.
- Opt-out scope: by phone number (legal default) or by shipment?
- Which brands allow prepaid switches? (Configured per brand; Sugar Cosmetics is off in our sample config.)
