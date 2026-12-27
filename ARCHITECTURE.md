# Architecture

```
 TMS sandbox ──poll /v1/ndr (+webhook)──▶ ingest ──▶ start_conversation()
     ▲                                                   │ greeting in customer's language
     │ idempotent writes                                 ▼
 ┌───┴────────┐   confirmed outcome   ┌──────────────────────────────┐      ┌──────────────┐
 │ TMS client │◀──────────────────────│ agent (state machine)        │◀────▶│ web chat     │
 │ retries    │                       │ rules → templates → TMS      │      │ /chat/{id}   │
 │ rate limit │                       │ LLM only as masked fallback  │      └──────────────┘
 │ pagination │                       └──────────────┬───────────────┘      ┌──────────────┐
 │ ledger     │                                      │ events/messages      │ eval hooks   │
 └────────────┘                                      ▼                      │ /api/eval/*  │
                                              SQLite (WAL) ────────────────▶│ ops console  │
                                   conversations · messages · events · actions │ /console    │
```

## Files
| File | Role |
|---|---|
| `app/tms.py` | TMS client: token-bucket limiter (25/min under the 30 limit), retry/backoff on 5xx/network, `Retry-After` on 429, pagination, **idempotent writes via a durable ledger** |
| `app/agent.py` | Conversation state machine, confirm-then-write, reminder/escalation, human takeover, metrics |
| `app/nlu.py` | Deterministic understanding: dates, slots, yes/no, refuse/not-ordered, prepaid, address parsing, language detection |
| `app/templates.py` | Every customer-facing sentence, 30 keys × 4 languages (Hindi and Tamil in native script) |
| `app/safety.py` | PII masking, STOP, abuse, refund/discount detection |
| `app/llm.py` | Optional classifier fallback (Anthropic or OpenAI), usage and ₹ cost tracked |
| `app/main.py` | FastAPI: eval hooks (env-gated), customer chat, console API, ingest, webhook |
| `mock_tms/` | Local TMS clone with injected 500s, 429s and **lost responses** |
| `scripts/eval_harness.py` | G1: replays the 300 conversations, scores the TMS end state |

## Key decisions
**1. Rules decide, templates speak, the LLM only classifies the leftovers.** The sample data is highly regular, so deterministic parsing gets near-perfect accuracy at ₹0 and with zero PII leaving the server. Replies are never LLM-generated, so a refund or discount promise is impossible by construction (a test scans every template). The LLM is called only when rules find no signal, with phone, email, pincode and name masked.

**2. Confirm, then write.** State: `collecting → confirm → done`. A proposal (reattempt / address / prepaid / RTO) is stored as `pending`; only an explicit yes executes it. A correction replaces the proposal. A second "yes" after `done` is a "thanks". A wrong reschedule therefore requires the customer to have said yes to the exact date shown.

**3. Idempotency that survives lost responses.** Each logical write gets `key = sha256(tenant|awb|kind|payload)`, stored in `actions` *before* the call and sent as `Idempotency-Key`. If the TMS applies the write but the response is lost, our retry reuses the same key and the TMS dedupes. If the same payload is already `done` and is still the latest write of that kind, we skip the call entirely. If the customer changes their mind (A → B → A) the revert gets a fresh key suffix so it is not swallowed by the old cached response.

**4. Pincode validated before anything is saved.** Non-6-digit pins are rejected locally, others go through `GET /v1/pincodes/{pin}` (404 = invalid, `serviceable:false` = we can't deliver). A bad pin never reaches `/address`.

**5. Silence is handled in code.** A tick (sweeper every 30 s, or an empty message through the eval hook) sends exactly one reminder, then flags `needs_ops` and stops messaging.

**6. Append-only events.** `events` is the per-shipment timeline (NDR received, messages, confirmations, TMS writes with `cached`, takeover, escalation). The console metrics come from `conversations`, the audit trail from `events`.

## Data model (SQLite, WAL)
`conversations(id, awb, reason, family, lang, state, outcome, human, reminded, slots json, flag, …)` · `messages(conv_id, role, text, ts)` · `events(awb, conv_id, kind, detail json, ts)` · `actions(key, base, awb, kind, payload, status, response, attempts)` · `llm_usage(tokens, cost_inr)`.

## Failure modes
| Failure | Behaviour |
|---|---|
| TMS 5xx / timeout | Backoff + jitter, up to 8 tries |
| 429 | Sleep `Retry-After`, retry |
| Write applied, response lost | Retry with same `Idempotency-Key`; exactly one booking |
| TMS down at confirmation | Customer told ops will handle it, `flag=tms_write_failed`, pending kept; next "yes" retries with the same key |
| Process restarts mid-conversation | State is in SQLite, nothing in memory except per-conversation locks |
| Two messages at once | Per-conversation lock serialises them |
| LLM down / no key | Falls back to polite redirect; core flows unaffected |

## Honest limitations
- Verified against a **mock** built from the TMS docs; field names of `/v1/ndr` envelopes and `/v1/pincodes` are parsed defensively but should be checked on the live sandbox.
- Word lists were tuned on the 300 sample conversations, so hidden-set accuracy will be lower than 100%; the LLM fallback and console takeover are the safety net.
- SQLite on one instance: fine for a pilot, move to Postgres for several workers.
- The reminder/escalation sweeper is an in-process thread.
