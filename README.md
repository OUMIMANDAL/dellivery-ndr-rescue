# Dellivery NDR Rescue
**Live:** https://dellivery-ndr-rescue-hu32.onrender.com (console: `/console`, health: `/healthz`)

An agent that rescues failed cash-on-delivery shipments: it reads NDR events from the TMS, chats with the customer in their language, **confirms** the fix, writes it back idempotently, and gives the ops desk a live console with takeover and metrics.

Docs: [`docs/discovery.md`](docs/discovery.md) · [`ARCHITECTURE.md`](ARCHITECTURE.md)

## Run locally
```bash
pip install -r requirements.txt
export TMS_BASE_URL=https://d2fx6o52qv8n2b.cloudfront.net     # from the pilot pack README
export TMS_API_KEY=$(curl -s -X POST $TMS_BASE_URL/v1/sandbox/tenants -H 'Content-Type: application/json' -d '{"name":"me"}' | python3 -c 'import sys,json;print(json.load(sys.stdin)["api_key"])')
export ENABLE_EVAL_HOOKS=1
uvicorn app.main:app --reload
```
Open `/console`, click **+ Demo NDR**: it creates an NDR in the sandbox and opens the customer chat.

## Environment
| Var | Default | Meaning |
|---|---|---|
| `TMS_BASE_URL` | pilot-pack sandbox | TMS base URL |
| `TMS_API_KEY` | – | Default tenant key for polling and demos |
| `ENABLE_EVAL_HOOKS` | `0` | `1` enables `/api/eval/*` |
| `DB_PATH` | `data/app.db` | SQLite file (use a persistent disk) |
| `LLM_PROVIDER` / `LLM_API_KEY` / `LLM_MODEL` | `none` | Optional fallback classifier: `anthropic` or `openai` |
| `CONSOLE_TOKEN` | – | If set, console APIs need `?token=` or `x-console-token` |
| `REMINDER_AFTER_SECONDS` | `1800` | Silence before the single reminder (escalates after 2×) |
| `TMS_RATE_PER_MIN` | `25` | Client-side limit (TMS allows 30) |
| `AUTO_INGEST` / `INGEST_BATCH` | `0` / `20` | Background polling of open NDRs (off by default), paced per poll. Console has a **Pull 20 open NDRs** button |

## Eval hooks (for the automated tests)
```bash
curl -X POST $HOST/api/eval/conversations -H 'Content-Type: application/json' -d '{"awb":"DLV…","tms_api_key":"…"}'
curl -X POST $HOST/api/eval/conversations/$ID/messages -H 'Content-Type: application/json' -d '{"text":"kal shaam"}'
curl -X POST $HOST/api/eval/conversations/$ID/messages -H 'Content-Type: application/json' -d '{"text":"Haan sahi hai"}'
```
An empty `text` simulates customer silence (1st → reminder, 2nd → hand-off to ops).

## Tests and evaluation
```bash
python -m pytest -q                        # 41 tests, incl. lost-response idempotency
python -m scripts.eval_harness             # G1: outcome accuracy on the 300 sample conversations
```
Current result: 300/300 outcomes correct on the sample set (all four languages), ₹0 LLM cost. These words were tuned on that set, so expect lower on hidden data.

## Deploy
Live on Render (free tier, Docker): https://dellivery-ndr-rescue-hu32.onrender.com. Set `ENABLE_EVAL_HOOKS=1` and `TMS_API_KEY`. A free uptime monitor pings `/healthz` every 5 minutes to keep the service awake. **Trade-off:** free-tier storage is ephemeral, so SQLite history resets on restart. Production would use a persistent disk (`render.yaml` defines one) or Postgres.

## Safety
PII masked in LLM prompts and logs · STOP → TMS opt-out and never message again · replies are fixed templates, so no refund/discount/free-delivery promise can be produced · nothing is written without the customer's explicit yes.

## Feature status
| Item | Status | Notes |
|---|---|---|
| M1 Discovery note | Done | `docs/discovery.md` |
| M2 TMS client | Done | retries + jitter, token bucket, pagination, idempotency ledger; tested with dropped responses |
| M3 Conversation agent | Done | 5 reason codes, 4 languages, confirm-back, one reminder, polite close on refusal/abuse |
| M4 Write-back + timeline | Done | reattempt, address, prepaid, RTO, opt-out; append-only `events` per AWB |
| M5 Ops console | Done | `/console`: live list, filters, conversation view, takeover/release, send, metrics |
| M6 Safety | Done | PII masked for LLM + logs, STOP opt-out, fixed templates (no refund/discount possible) |
| G1 Eval harness | Done | `python -m scripts.eval_harness` (300/300 on sample set), ₹ per rescued shown in console |
| G2 Brand config | Partial | `config/brands.json`: allowed actions and languages enforced; **tone is stored but does not change wording** |
| Bonus: pincode serviceability | Done | checked via `/v1/pincodes` before any address write |
| Bonus: Hindi/Tamil script replies | Done | native script templates |
| Bonus: outbound voice call | Not built | |
| Real WhatsApp/Twilio | Not built | web chat is the channel; adapter boundary is `/api/chat` |

## Per-brand config (G2)
`config/brands.json` ships with no brand overrides. To restrict a brand, add e.g.
`"brands": {"Wakefit": {"tone": "formal", "allowed_actions": ["reattempt","address","rto"], "languages": ["en","hi"]}}`
and restart. `allowed_actions` and `languages` are enforced; `tone` is stored only.

## Access
No login on the customer chat (`/chat/{id}`). Console: open `/console` (add `?token=<CONSOLE_TOKEN>` if you set one).

## AI usage
AI assistance (Claude) was used to draft parts of the code and docs. I reviewed the code, tested it against the real TMS sandbox, and deployed it. The agent itself needs no LLM at runtime; an optional fallback classifier only sees masked text.

## Smoke test against the real sandbox
```bash
TMS_BASE_URL=https://d2fx6o52qv8n2b.cloudfront.net python -m scripts.smoke_real_tms
```
