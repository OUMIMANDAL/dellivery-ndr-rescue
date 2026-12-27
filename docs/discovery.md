# Discovery note: Dellivery NDR Rescue pilot

## Problem in one line
About 18% of COD shipments fail on the first attempt. Dellivery's 40-person desk phones customers from a spreadsheet, reaches ~35% of them, and usually after the courier has already marked the parcel for return. Each RTO costs the brand ₹150–200 in two-way freight, and brands are leaving over RTO rates.

## Users
| User | Need |
|---|---|
| **Customer** (COD buyer, in English, Hinglish, Hindi or Tamil script) | Fix the delivery in one short chat: new slot, corrected address, pay online, or say "I don't want it". Not be spammed. |
| **NDR desk agent** (Fatima's team) | See every conversation, jump in, trust that nothing was changed wrongly. |
| **Ops head** (Ritu) | One number: how many we rescued, how fast, at what cost. |
| **TMS team** (Karan) | No double-booked re-attempts, no hammering a fragile API. |
| **Brand** | Fewer RTOs; no surprise promises billed back to them. |

## Today's process and where it loses money
1. Courier marks an NDR (5 reasons: not reachable, address issue, future delivery requested, refused, COD not ready).
2. Desk calls from a sheet, mostly after the return decision. ~35% reached.
3. Outcome typed into the TMS by hand. Errors and duplicate re-attempts get couriers penalised.

## What the pilot does
Poll the TMS NDR feed (webhook drops events, so polling is the source of truth) → start a chat in the customer's language → collect one structured outcome → **confirm it back** → idempotent write-back → everything on a per-shipment timeline → ops console with takeover and metrics.

## Success metrics (from the brief, measured how)
| Metric | Target (4 wks) | How we compute it |
|---|---|---|
| RTO rate, pilot brands | 31% → <24% | RTO confirmed by TMS ÷ NDRs, vs. pre-pilot baseline for the same brands |
| Re-attempt success | >70% | Delivered on the re-attempt we scheduled ÷ re-attempts we scheduled (needs TMS delivery status, see risks) |
| Median time to resolve | <2 h | `resolved_at − created` on each conversation (console shows it) |
| Time to first contact | <30 min | Poll interval is 2 min; measured from NDR `attempted_at` |
| ₹ per rescued shipment | <₹10 | LLM spend ÷ rescued. Rules handle the common path at ₹0, the LLM is a fallback only |
| Guardrails | 0 | Double bookings, messages after STOP, promised refunds/discounts, PII in logs |

## Scope (built)
All 5 reason codes · 4 languages with replies in Hindi and Tamil script · slot window rules (today to +3 days, no Sundays) · pincode check before any address write · prepaid switch · RTO on "never ordered / don't want" · one reminder then hand-off to ops · STOP opt-out · abuse closes politely with no write · discount/refund demands get a fixed no-promise reply · ops console, takeover, timeline, metrics · eval harness on the 300 sample conversations.

## Non-scope (deliberately, and why)
- **Real WhatsApp / Twilio.** A web chat proves the agent and the TMS loop; the channel is a thin adapter (`/api/chat`). Needs Meta template approval in a real rollout.
- **Voice calls, payment-link generation.** The TMS sends the payment link; we only flip the mode.
- **Multi-brand tone/config UI.** Config is code-level for now.
- **Learning from outcomes / A/B tests.** Week 1 is about measuring the baseline.
- **Auth beyond a shared console token.** Fine for a pilot, not for 40 desk agents.

## Risks and mitigations
| Risk | Mitigation |
|---|---|
| Duplicate re-attempt when a write succeeds but the response is lost | `Idempotency-Key` from a durable ledger; retries reuse the key; confirmed by a test that drops the response |
| Wrong reschedule from a misread message | Never write before an explicit "yes"; confirmation restates the exact date and slot; correction before confirm just re-proposes |
| TMS 500s / 30 rpm limit | Token bucket (25/min), exponential backoff with jitter, honours `Retry-After`; failure shows up on the console and asks nobody to re-send |
| PII leaking to a third-party LLM | Rules handle the common path locally; the LLM fallback only sees masked text; logs masked; replies are fixed templates, never LLM-written |
| Brand billed for a promise | Replies cannot contain refund/discount wording (tested over every template) |
| Customer annoyance | One reminder only; STOP is honoured before any other logic and never messaged again |
| "I never ordered this" is sometimes the brother | We confirm once, then mark RTO and don't argue (per Ritu) |
| Real-world phrasing beyond the sample | LLM fallback + console takeover; week-1 review of every `redirected_off_topic` event |
| Re-attempt success can't be measured without TMS delivery status | Ask Karan whether delivery outcomes are exposed; otherwise measure on the desk's daily sheet |
