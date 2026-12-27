"""Optional LLM fallback. Called ONLY when the rules found no signal in a message, and only ever
sees text with phone/email/pincode/name masked. It classifies; it never writes replies or TMS calls."""
import json, logging, re
import httpx
from . import config, db

log = logging.getLogger("llm")
SYSTEM = (
    "You classify ONE customer chat message for a parcel-delivery rescue bot (English, Hindi, Hinglish or Tamil). "
    "Personal data is masked. Reply with ONLY a JSON object: "
    '{"intent":"reschedule|prepaid|refuse_or_not_ordered|offtopic|unclear","date":"YYYY-MM-DD or null",'
    '"slot":"morning|afternoon|evening or null"}. Today is {today} (IST). '
    "Use offtopic for anything unrelated to this delivery (sports, shopping advice, small talk).")


def enabled():
    return config.LLM_PROVIDER in ("anthropic", "openai") and bool(config.LLM_API_KEY)


def _record(conv_id, tin, tout):
    cost = (tin * config.LLM_PRICE_IN_INR_PER_M + tout * config.LLM_PRICE_OUT_INR_PER_M) / 1e6
    db.run("INSERT INTO llm_usage(conv_id,ts,tokens_in,tokens_out,cost_inr) VALUES(?,?,?,?,?)",
           (conv_id, db.now(), tin, tout, cost))


def classify(masked_text, today, conv_id=None):
    if not enabled():
        return None
    system = SYSTEM.replace("{today}", str(today))
    try:
        if config.LLM_PROVIDER == "anthropic":
            r = httpx.post("https://api.anthropic.com/v1/messages", timeout=10, headers={
                "x-api-key": config.LLM_API_KEY, "anthropic-version": "2023-06-01"},
                json={"model": config.LLM_MODEL or "claude-haiku-5-5", "max_tokens": 120, "system": system,
                      "messages": [{"role": "user", "content": masked_text}]})
            r.raise_for_status()
            j = r.json()
            text = "".join(b.get("text", "") for b in j.get("content", []))
            _record(conv_id, j.get("usage", {}).get("input_tokens", 0), j.get("usage", {}).get("output_tokens", 0))
        else:
            r = httpx.post("https://api.openai.com/v1/chat/completions", timeout=10,
                           headers={"Authorization": f"Bearer {config.LLM_API_KEY}"},
                           json={"model": config.LLM_MODEL or "gpt-4o-mini", "max_tokens": 120,
                                 "response_format": {"type": "json_object"},
                                 "messages": [{"role": "system", "content": system},
                                              {"role": "user", "content": masked_text}]})
            r.raise_for_status()
            j = r.json()
            text = j["choices"][0]["message"]["content"]
            _record(conv_id, j.get("usage", {}).get("prompt_tokens", 0), j.get("usage", {}).get("completion_tokens", 0))
        m = re.search(r"\{.*\}", text, re.S)
        return json.loads(m.group(0)) if m else None
    except Exception as e:  # never let the LLM break a conversation
        log.warning("llm fallback failed: %s", type(e).__name__)
        return None
