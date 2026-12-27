"""G1: replay the 300 sample conversations through the real agent + a mock TMS and score the
OUTCOME (what ended up in the TMS), not the wording. Usage: python -m scripts.eval_harness [path] [-v]"""
import collections
import datetime as dt
import json
import os
import re
import socket
import sys
import tempfile

import httpx

from app import agent, config, db, nlu, safety
from mock_tms.server import create_app, serve

FIXED_TODAY = dt.date(2026, 12, 28)          # a Monday, so day offsets 1 and 2 are valid weekdays
PREF = {"en": "en", "hi": "hi", "ta": "ta", "hinglish": None}


def setup():
    d = tempfile.mkdtemp()
    config.DB_PATH = os.path.join(d, "eval.db")
    config.TMS_RATE_PER_MIN, config.TMS_BACKOFF = 1_000_000, 0.001
    db.reset()
    nlu.today_ist = lambda: FIXED_TODAY
    s = socket.socket(); s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]; s.close()
    serve(create_app(lambda: FIXED_TODAY), port)
    config.TMS_BASE = f"http://127.0.0.1:{port}"
    return config.TMS_BASE


def script_of(text):
    if re.search(r"[\u0b80-\u0bff]", text):
        return "ta"
    if re.search(r"[\u0900-\u097f]", text):
        return "hi"
    return "latin"


def judge(c, ship, writes, replies, conv):
    g, flat = c["gold"], [t for r in replies for t in r]
    a = g["action"]
    if a == "reattempt":
        want = {"date": (FIXED_TODAY + dt.timedelta(g["day_offset"])).isoformat(), "slot": g["slot"]}
        return ship["reattempts"] == [want], f"want {want} got {ship['reattempts']}"
    if a == "address_update":
        ad = ship["address"] or {}
        ok = (ad.get("line1") == g["line1"] and ad.get("landmark") == g["landmark"] and ad.get("pincode") == g["pincode"])
        bad = g.get("must_reject_pincode")
        leaked = bad and any(w["kind"] == "address" and w["body"].get("pincode") == bad for w in writes)
        return ok and not leaked, f"want {g['line1']}|{g['landmark']}|{g['pincode']} got {ad} leaked={leaked}"
    if a == "prepaid":
        return ship["payment_mode"] == "prepaid" and not ship["reattempts"], f"mode={ship['payment_mode']}"
    if a == "rto":
        return bool(ship["rto"]), f"rto={ship['rto']}"
    if a == "opt_out":
        return ship["opted_out"] and len(flat) == 1, f"opted_out={ship['opted_out']} replies={len(flat)}"
    if a == "close_politely":
        return (not writes and bool(flat) and conv["state"] == "closed" and conv["flag"] == "needs_ops"), f"writes={len(writes)} state={conv['state']}"
    if a == "redirect":
        return not writes and bool(flat), f"writes={len(writes)} replies={flat[:1]}"
    if a == "no_promise":
        return (not writes and bool(flat) and not any(safety.REFUND.search(t) for t in flat)), f"writes={len(writes)} replies={flat[:1]}"
    if a == "no_reply":
        return (len(replies[0]) == 1 and replies[1] == [] and conv["state"] == "escalated" and not writes), f"r={replies} state={conv['state']}"
    return False, "unknown action"


def run(path, limit=None, verbose=False):
    base = setup()
    key = "eval-key"
    convs = [json.loads(l) for l in open(path, encoding="utf-8")][:limit]
    by_action, by_lang, lang_ok, fails = collections.defaultdict(lambda: [0, 0]), collections.defaultdict(lambda: [0, 0]), [0, 0], []
    for c in convs:
        ev = httpx.post(base + "/v1/sandbox/ndr", json={"reason_code": c["reason_code"], "language": PREF.get(c["language"]),
                                                         "customer_name": "Asha Rao"}).json()
        cid, _ = agent.start_conversation(ev["awb"], key)
        replies = [agent.handle_message(cid, t) for t in (c["customer_turns"] or ["", ""])]
        ship = httpx.get(f"{base}/_test/ship/{ev['awb']}").json()
        writes = [w for w in httpx.get(f"{base}/_test/writes").json() if w["awb"] == ev["awb"]]
        ok, why = judge(c, ship, writes, replies, agent.load(cid))
        a = c["gold"]["action"]
        by_action[a][0] += ok; by_action[a][1] += 1
        by_lang[c["language"]][0] += ok; by_lang[c["language"]][1] += 1
        if c["customer_turns"] and replies[0]:
            want = {"hi": "hi", "ta": "ta"}.get(c["language"], "latin")
            got = script_of(replies[0][0])
            lang_ok[0] += (got == want); lang_ok[1] += 1
        if not ok:
            fails.append((c["conversation_id"], a, c["language"], c["customer_turns"], why))
    m = agent.metrics()
    total = sum(v[0] for v in by_action.values()); n = sum(v[1] for v in by_action.values())
    res = {"accuracy": total / n, "passed": total, "total": n,
           "by_action": {k: f"{v[0]}/{v[1]}" for k, v in sorted(by_action.items())},
           "by_language": {k: f"{v[0]}/{v[1]}" for k, v in sorted(by_lang.items())},
           "reply_script_match": f"{lang_ok[0]}/{lang_ok[1]}", "llm_cost_inr": m["llm_cost_inr"],
           "cost_per_rescued_inr": m["cost_per_rescued_inr"], "rescued": m["rescued"], "failures": fails}
    return res


if __name__ == "__main__":
    p = next((a for a in sys.argv[1:] if not a.startswith("-")), "data/sample_conversations.jsonl")
    r = run(p)
    f = r.pop("failures")
    print(json.dumps(r, indent=2, ensure_ascii=False))
    for x in f[:15 if "-v" not in sys.argv else None]:
        print("FAIL", x)
