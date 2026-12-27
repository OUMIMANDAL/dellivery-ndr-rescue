"""Run this against the REAL sandbox once. It prints the raw shapes the TMS returns and runs a
full conversation through the agent, so any mismatch with my assumptions is visible immediately.
    TMS_BASE_URL=https://d2fx6o52qv8n2b.cloudfront.net python -m scripts.smoke_real_tms"""
import datetime as dt
import json
import os
import tempfile

import httpx

from app import agent, config, db, nlu

BASE = config.TMS_BASE.rstrip("/")


def show(label, r):
    body = r.text[:600].replace("\n", " ")
    print(f"\n--- {label}: HTTP {r.status_code}\n{body}")
    return r


def main():
    config.DB_PATH = os.path.join(tempfile.mkdtemp(), "smoke.db")
    db.reset()
    print("TMS:", BASE)
    r = show("create tenant", httpx.post(f"{BASE}/v1/sandbox/tenants", json={"name": "smoke-test"}, timeout=30))
    j = r.json()
    key = next((j[k] for k in ("api_key", "key", "token", "apiKey") if k in j), None) or str(j)
    print("KEY FIELD FOUND:", bool(key), "| top-level keys:", list(j))
    H = {"Authorization": f"Bearer {key}"}

    r = show("create NDR", httpx.post(f"{BASE}/v1/sandbox/ndr", headers=H, timeout=30,
                                     json={"reason_code": "CUSTOMER_NOT_REACHABLE", "language": "hi", "customer_name": "Asha Rao"}))
    ev = r.json()
    ev = ev.get("ndr", ev)
    awb = ev.get("awb")
    print("AWB:", awb, "| top-level keys:", list(r.json()))

    show("GET /v1/ndr?awb=", httpx.get(f"{BASE}/v1/ndr", headers=H, params={"awb": awb}, timeout=30))
    show("GET /v1/ndr?status=open (page 1)", httpx.get(f"{BASE}/v1/ndr", headers=H, params={"status": "open", "page": 1, "per_page": 2}, timeout=30))
    show("GET /v1/shipments/{awb}", httpx.get(f"{BASE}/v1/shipments/{awb}", headers=H, timeout=30))
    for pin in ("411021", "41102", "999999", "000000"):
        show(f"GET /v1/pincodes/{pin}", httpx.get(f"{BASE}/v1/pincodes/{pin}", headers=H, timeout=30))

    today = nlu.today_ist()
    day = next(d for d in nlu.valid_dates(today) if d > today)
    idem = {"Idempotency-Key": "smoke-" + awb, **H}
    a = show("reattempt #1 (idem key)", httpx.post(f"{BASE}/v1/shipments/{awb}/reattempt", headers=idem, timeout=30,
                                                 json={"date": day.isoformat(), "slot": "evening", "note": "smoke"}))
    b = show("reattempt #2 SAME key (must not book twice)", httpx.post(f"{BASE}/v1/shipments/{awb}/reattempt", headers=idem, timeout=30,
                                                                   json={"date": day.isoformat(), "slot": "evening", "note": "smoke"}))
    s = httpx.get(f"{BASE}/v1/shipments/{awb}", headers=H, timeout=30).text
    print("\nIDEMPOTENCY CHECK: occurrences of the date in shipment record =", s.count(day.isoformat()), "(expect 1 booking; inspect above)")

    print("\n=== Full agent run through the app code ===")
    ev2 = httpx.post(f"{BASE}/v1/sandbox/ndr", headers=H, timeout=30,
                     json={"reason_code": "CUSTOMER_NOT_REACHABLE", "language": None, "customer_name": "Ravi Kumar"}).json()
    awb2 = ev2.get("ndr", ev2)["awb"]
    cid, greet = agent.start_conversation(awb2, key)
    print("GREETING:", greet)
    for t in ["Haan chahiye. kal shaam mein aa jao bhaiya", "Haan sahi hai"]:
        print("CUSTOMER:", t, "\nAGENT:   ", agent.handle_message(cid, t))
    print("OUTCOME:", agent.load(cid)["outcome"], "| flag:", agent.load(cid)["flag"])
    show("shipment after write-back", httpx.get(f"{BASE}/v1/shipments/{awb2}", headers=H, timeout=30))
    print("\nPaste this whole output back to Claude if anything above looks wrong or shows an error.")


if __name__ == "__main__":
    main()
