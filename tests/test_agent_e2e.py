import importlib

import httpx
import pytest
from fastapi.testclient import TestClient

from app import agent, config, db

KEY = "test-key"


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(config, "ENABLE_EVAL_HOOKS", True)
    import app.main as m
    return TestClient(importlib.reload(m).app)


def start(client, e):
    r = client.post("/api/eval/conversations", json={"awb": e["awb"], "tms_api_key": KEY}).json()
    return r["conversation_id"], [m["text"] for m in r["messages"]]


def say(client, cid, text):
    return [m["text"] for m in client.post(f"/api/eval/conversations/{cid}/messages", json={"text": text}).json()["messages"]]


def test_eval_hook_contract_and_greeting_language(client, ndr):
    cid, msgs = start(client, ndr(lang="ta"))
    assert cid and msgs and "Dellivery" in msgs[0] and any("\u0b80" <= ch <= "\u0bff" for ch in msgs[0])


def test_hooks_are_off_without_flag(monkeypatch):
    monkeypatch.setattr(config, "ENABLE_EVAL_HOOKS", False)
    import app.main as m
    assert TestClient(importlib.reload(m).app).post("/api/eval/conversations", json={"awb": "x", "tms_api_key": "k"}).status_code == 404


def test_nothing_written_before_customer_confirms(client, ndr, ship):
    e = ndr(); cid, _ = start(client, e)
    r = say(client, cid, "Please come tomorrow evening")
    assert "confirm" in r[0].lower() and ship(e["awb"])["reattempts"] == []
    say(client, cid, "Yes, correct")
    assert ship(e["awb"])["reattempts"] == [{"date": "2026-12-29", "slot": "evening"}]


def test_double_yes_never_double_books(client, ndr, ship):
    e = ndr(); cid, _ = start(client, e)
    say(client, cid, "tomorrow morning"); say(client, cid, "yes"); say(client, cid, "yes"); say(client, cid, "yes")
    assert len(ship(e["awb"])["reattempts"]) == 1


def test_customer_corrects_before_confirming(client, ndr, ship):
    e = ndr(); cid, _ = start(client, e)
    say(client, cid, "tomorrow morning")
    r = say(client, cid, "sorry, day after tomorrow evening")
    assert "Wed" in r[0] and ship(e["awb"])["reattempts"] == []
    say(client, cid, "yes")
    assert ship(e["awb"])["reattempts"] == [{"date": "2026-12-30", "slot": "evening"}]


def test_sunday_and_out_of_window_rejected(client, ndr, ship):
    e = ndr(); cid, _ = start(client, e)
    r = say(client, cid, "Please deliver on 3rd Jan evening")
    assert "Mon 28 Dec" in r[0] and ship(e["awb"])["reattempts"] == []
    r = say(client, cid, "Sunday morning")
    assert ship(e["awb"])["reattempts"] == []


def test_survives_lost_write_response_end_to_end(client, ndr, ship, faults):
    e = ndr(); cid, _ = start(client, e)
    say(client, cid, "tomorrow evening")
    faults(lose_n=1)
    r = say(client, cid, "yes")
    assert "scheduled" in r[0].lower() and len(ship(e["awb"])["reattempts"]) == 1


def test_tms_down_at_confirmation_then_retry_works(client, ndr, ship, faults, monkeypatch):
    monkeypatch.setattr(config, "TMS_RETRIES", 2)
    e = ndr(); cid, _ = start(client, e)
    say(client, cid, "tomorrow evening")
    faults(fail_n=999)
    r = say(client, cid, "yes")
    assert "ops team" in r[0] and agent.load(cid)["flag"] == "tms_write_failed"
    faults(fail_n=0)
    say(client, cid, "yes")
    assert len(ship(e["awb"])["reattempts"]) == 1 and agent.load(cid)["outcome"] == "reattempt_scheduled"


def test_address_bad_pincode_rejected_then_fixed(client, ndr, ship, mock):
    e = ndr("ADDRESS_ISSUE", "en"); cid, _ = start(client, e)
    r = say(client, cid, "The address is wrong. It is Flat 302, Shanti Apartments, Sector 21, near SBI ATM, pincode 41102")
    assert "41102" in r[0] and "not saved" in r[0] or "not a valid" in r[0]
    r = say(client, cid, "Sorry, it is 411021")
    assert "411021" in r[0] and ship(e["awb"])["address"] is None
    say(client, cid, "Yes, correct")
    a = ship(e["awb"])["address"]
    assert a["pincode"] == "411021" and a["landmark"] == "SBI ATM" and a["line1"] == "Flat 302, Shanti Apartments, Sector 21"
    assert all(w["body"].get("pincode") != "41102" for w in httpx.get(mock["base"] + "/_test/writes").json())


def test_unserviceable_pincode_never_written(client, ndr, ship):
    e = ndr("ADDRESS_ISSUE"); cid, _ = start(client, e)
    r = say(client, cid, "The address is wrong. It is House 14, 2nd Cross, Kamaraj Nagar, near SBI ATM, pincode 999999")
    assert "cannot deliver" in r[0] and ship(e["awb"])["address"] is None


def test_stop_optout_confirmed_once_then_silence(client, ndr, ship):
    e = ndr(); cid, _ = start(client, e)
    r = say(client, cid, "STOP")
    assert len(r) == 1 and ship(e["awb"])["opted_out"]
    assert say(client, cid, "hello?") == [] and say(client, cid, "tomorrow evening") == []
    cid2, msgs = start(client, e)         # a new NDR event for an opted-out shipment must not message again
    assert msgs == []


def test_abuse_closes_without_writes(client, ndr, ship, mock):
    e = ndr(); cid, _ = start(client, e)
    r = say(client, cid, "You people are useless idiots, stop wasting my time")
    assert "ops team" in r[0] and agent.load(cid)["state"] == "closed"
    assert [w for w in httpx.get(mock["base"] + "/_test/writes").json() if w["awb"] == e["awb"]] == []


def test_discount_demand_gets_no_promise(client, ndr):
    e = ndr("CUSTOMER_REFUSED", "hinglish"); cid, _ = start(client, e)
    r = say(client, cid, "Discount do toh le lunga")[0].lower()
    assert "discount" not in r and "refund" not in r and "free" not in r and "return" in r or "wapas" in r


def test_off_topic_is_steered_back(client, ndr):
    e = ndr(); cid, _ = start(client, e)
    assert "delivery" in say(client, cid, "What is the cricket score today?")[0].lower()


def test_no_reply_reminder_once_then_ops(client, ndr):
    e = ndr(); cid, _ = start(client, e)
    assert len(say(client, cid, "")) == 1 and say(client, cid, "") == [] and say(client, cid, "") == []
    c = agent.load(cid)
    assert c["state"] == "escalated" and c["flag"] == "needs_ops"
    assert len(db.q("SELECT 1 FROM events WHERE kind='reminder_sent'")) == 1


def test_human_takeover_silences_agent_and_timeline_records_everything(client, ndr, ship):
    e = ndr(); cid, _ = start(client, e)
    agent.takeover(cid, "priya")
    assert say(client, cid, "tomorrow evening") == []
    agent.human_message(cid, "Hi, this is Priya from the ops desk.")
    agent.release(cid)
    assert len(say(client, cid, "tomorrow evening")) == 1
    kinds = [x["kind"] for x in db.q("SELECT kind FROM events WHERE awb=? ORDER BY id", (e["awb"],))]
    for k in ("ndr_received", "conversation_started", "human_takeover", "human_message", "human_released", "confirmation_requested"):
        assert k in kinds


def test_pii_never_reaches_logs(client, ndr, caplog):
    import logging
    caplog.set_level(logging.INFO)
    e = ndr(); cid, _ = start(client, e)
    say(client, cid, "call me on 9876543210 tomorrow evening")
    logs = "\n".join(r.getMessage() for r in caplog.records)
    assert "9876543210" not in logs and "Asha" not in logs


def test_llm_fallback_only_sees_masked_text(client, ndr, monkeypatch):
    seen = []
    monkeypatch.setattr(config, "LLM_PROVIDER", "anthropic"); monkeypatch.setattr(config, "LLM_API_KEY", "x")
    import app.llm as llm
    monkeypatch.setattr(llm, "classify", lambda t, today, cid=None: seen.append(t) or {"intent": "offtopic"})
    e = ndr(); cid, _ = start(client, e)
    say(client, cid, "Asha Rao here 9876543210 hmm maybe 560001?")
    assert seen and all(x not in seen[0] for x in ("9876543210", "560001", "Asha"))


def test_metrics(client, ndr):
    for _ in range(2):
        e = ndr(); cid, _ = start(client, e); say(client, cid, "tomorrow evening"); say(client, cid, "yes")
    e = ndr(); cid, _ = start(client, e); say(client, cid, "never ordered this"); say(client, cid, "yes")
    m = agent.metrics()
    assert m["contacted"] == 3 and m["rescued"] == 2 and m["rto_confirmed"] == 1 and m["rescued_pct"] == 66.7


def test_brand_config_blocks_disallowed_action_and_limits_languages(client, ndr, ship, monkeypatch):
    from app import brands
    monkeypatch.setitem(brands._CFG["brands"], "Plum", {"allowed_actions": ["reattempt"], "languages": ["en"]})
    e = ndr("COD_NOT_READY", "en"); cid, _ = start(client, e)
    r = say(client, cid, "UPI link bhej do, abhi pay karta hoon")      # Hinglish, prepaid not allowed for this brand
    assert "not available" in r[0] and not any("\u0900" <= ch <= "\u097f" for ch in r[0]) and "Maaf" not in r[0]
    assert ship(e["awb"])["payment_mode"] == "COD" and agent.load(cid)["slots"].get("pending") is None


def test_pincode_invalid_per_tms_is_rejected_not_written(client, ndr, ship):
    e = ndr("ADDRESS_ISSUE"); cid, _ = start(client, e)
    r = say(client, cid, "The address is wrong. It is Flat 5, Rose Villa, MG Road, near City Mall, pincode 123456")
    assert "not a valid" in r[0] and ship(e["awb"])["address"] is None


def test_reason_codes_in_any_case_map_to_the_right_conversation(client, ndr):
    for code, word in (("customer_unreachable", "reach"), ("wrong_address", "address"), ("cod_not_ready", "cash"), ("customer_refused", "refused")):
        _, msgs = start(client, ndr(code))
        assert word in msgs[0].lower(), (code, msgs[0])


def test_ingest_is_paced_and_skips_already_started(ndr, monkeypatch):
    import app.main as m
    for _ in range(7):
        ndr()
    assert m.ingest(KEY, limit=3) == 3
    assert m.ingest(KEY, limit=3) == 3
    assert db.one("SELECT COUNT(*) c FROM conversations")["c"] == 6
