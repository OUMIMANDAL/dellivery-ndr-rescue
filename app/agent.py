"""Conversation agent. Rules decide, templates speak, the TMS client writes.
Flow for every fixable outcome: customer states it -> agent confirms it back -> customer says yes
-> idempotent TMS write -> timeline event. Nothing is written before an explicit yes."""
import datetime as dt
import json
import logging
import re
import threading
import uuid
from collections import defaultdict

from . import brands, config, db, llm, nlu, safety
from . import templates as T
from .tms import TMS, TMSError

log = logging.getLogger("agent")
_locks = defaultdict(threading.RLock)

FAMILIES = {"CUSTOMER_NOT_REACHABLE": "NOT_REACHABLE", "ADDRESS_ISSUE": "ADDRESS",
            "FUTURE_DELIVERY_REQUESTED": "FUTURE", "CUSTOMER_REFUSED": "REFUSED", "COD_NOT_READY": "COD"}
RESCUED = ("reattempt_scheduled", "address_updated", "prepaid_switched")


def family(code):
    c = re.sub(r"[^A-Z]+", "_", (code or "").upper()).strip("_")
    if c in FAMILIES:
        return FAMILIES[c]
    for k, v in (("UNREACH", "NOT_REACHABLE"), ("NOT_REACH", "NOT_REACHABLE"), ("ADDR", "ADDRESS"), ("WRONG", "ADDRESS"),
                 ("REFUS", "REFUSED"), ("NOT_ORDER", "REFUSED"), ("DENIED", "REFUSED"), ("COD", "COD"), ("CASH", "COD"),
                 ("FUTURE", "FUTURE"), ("LATER", "FUTURE")):
        if k in c:
            return v
    return "NOT_REACHABLE"


# ---------------------------------------------------------------- storage helpers
def load(cid):
    r = db.one("SELECT * FROM conversations WHERE id=?", (cid,))
    if not r:
        return None
    r["slots"] = json.loads(r["slots"] or "{}")
    r["ndr"] = json.loads(r["ndr"] or "{}")
    return r


def save(c):
    c["updated"] = db.now()
    db.run("UPDATE conversations SET lang=?,state=?,outcome=?,human=?,reminded=?,slots=?,flag=?,updated=?,"
           "last_customer=?,last_agent=?,resolved_at=? WHERE id=?",
           (c["lang"], c["state"], c["outcome"], c["human"], c["reminded"], db.jdump(c["slots"]), c["flag"],
            c["updated"], c["last_customer"], c["last_agent"], c["resolved_at"], c["id"]))


def event(c, kind, **detail):
    db.run("INSERT INTO events(awb,conv_id,ts,kind,detail) VALUES(?,?,?,?,?)",
           (c["awb"], c["id"], db.now(), kind, db.jdump(detail)))
    log.info("conv=%s awb=%s %s %s", c["id"], c["awb"], kind, safety.mask(db.jdump(detail), [c.get("name")]))


def say(c, texts, role="agent"):
    if isinstance(texts, str):
        texts = [texts]
    for t in texts:
        db.run("INSERT INTO messages(conv_id,role,text,ts) VALUES(?,?,?,?)", (c["id"], role, t, db.now()))
        c["last_agent"] = db.now()
        event(c, "agent_message" if role == "agent" else "human_message", text=t)
    return texts


def _kw(c, **extra):
    vd = nlu.valid_dates()
    base = dict(name=c["name"], brand=c["ndr"].get("brand", ""), awb=c["awb"], max_day=T.fmt_date(vd[-1]))
    base.update(extra)
    return base


def R(c, key, **extra):
    return T.render(key, c["lang"], **_kw(c, **extra))


def _reply(c, key, **extra):
    out = say(c, R(c, key, **extra))
    save(c)
    return out


# ---------------------------------------------------------------- starting
def start_conversation(awb, tms_key, ndr=None):
    opted = db.one("SELECT id FROM conversations WHERE awb=? AND state='opted_out'", (awb,))
    if opted:
        return opted["id"], []
    ex = db.one("SELECT id FROM conversations WHERE awb=? AND tms_key=? AND state NOT IN ('closed','opted_out') "
                "ORDER BY created DESC", (awb, tms_key))
    if ex:
        return ex["id"], [m["text"] for m in db.q("SELECT text FROM messages WHERE conv_id=? AND role='agent' ORDER BY id", (ex["id"],))][:1]
    ndr = ndr or TMS(tms_key).get_ndr(awb)
    cust = ndr.get("customer") or {}
    cid = uuid.uuid4().hex[:12]
    now = db.now()
    c = dict(id=cid, awb=awb, tms_key=tms_key, reason=ndr.get("reason_code", ""), family=family(ndr.get("reason_code")),
             lang=nlu.norm_lang(cust.get("preferred_language")), name=(cust.get("name") or "").split(" ")[0],
             state="active", outcome=None, human=0, reminded=0, slots={},
             ndr={k: ndr.get(k) for k in ("ndr_id", "brand", "reason_code", "courier_remark", "attempt_no",
                                          "attempted_at", "payment_mode", "cod_amount", "address")},
             flag=None, created=now, updated=now, last_customer=None, last_agent=None, resolved_at=None)
    db.run("INSERT INTO conversations(id,awb,tms_key,reason,family,lang,name,state,slots,ndr,created,updated) "
           "VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
           (cid, awb, tms_key, c["reason"], c["family"], c["lang"], c["name"], "active", "{}", db.jdump(c["ndr"]), now, now))
    event(c, "ndr_received", reason=c["reason"], brand=c["ndr"].get("brand"), attempt_no=c["ndr"].get("attempt_no"))
    event(c, "conversation_started", language=c["lang"])
    out = say(c, R(c, "greet_" + c["family"]))
    save(c)
    return cid, out


# ---------------------------------------------------------------- message handling
def handle_message(cid, text):
    with _locks[cid]:
        c = load(cid)
        if not c:
            raise KeyError(cid)
        return _handle(c, (text or "").strip())


def _handle(c, text):
    if not text:
        return _tick(c)
    db.run("INSERT INTO messages(conv_id,role,text,ts) VALUES(?,?,?,?)", (c["id"], "customer", text, db.now()))
    c["last_customer"] = db.now()
    event(c, "customer_message", text=safety.mask(text, [c["name"]]))
    if c["human"] or c["state"] in ("opted_out", "closed"):
        save(c)
        return []
    if safety.is_stop(text):
        return _opt_out(c)
    if c["state"] == "escalated":
        c["state"] = "active"
    c["lang"] = nlu.detect_lang(text, c["lang"])
    if c["lang"] not in brands.get(c["ndr"].get("brand"))["languages"]:
        c["lang"] = "en"                       # brand does not serve this language: fall back to English
    if safety.is_abusive(text):
        return _close_abuse(c)
    if safety.asks_refund(text):
        event(c, "no_promise_reply")
        return _reply(c, "no_promise")
    p = nlu.parse(text)
    if c["slots"].get("step") == "confirm":
        return _confirming(c, p, text)
    return _collect(c, p, text)


def _collect(c, p, text):
    s, a = c["slots"], p["addr"]
    draft = s.get("draft") or {}
    if draft.get("await_landmark") and not p["signal"] and not p["yes"] and not p["no"]:
        draft["landmark"] = text.strip(" .")
        draft.pop("await_landmark", None)
        s["draft"] = draft
        return _address_flow(c, p, landmark_only=True)
    if p["rto"]:
        return _propose(c, {"kind": "rto", "reason": "customer says not ordered" if p["not_ordered"] else "customer refused delivery"})
    if p["prepaid"] and not a["address_like"]:
        return _propose(c, {"kind": "prepaid"})
    if a["address_like"] or (a["only_pin"] and (draft or c["family"] == "ADDRESS")):
        return _address_flow(c, p)
    if p["date_found"] or p["slot"] or s.get("pdate") or s.get("pslot"):
        return _reattempt_flow(c, p)
    if p["yes"] and c["state"] == "done":
        return _reply(c, "thanks")
    if not p["signal"] and llm.enabled():
        res = llm.classify(safety.mask(text, [c["name"]]), nlu.today_ist(), c["id"])
        if res and res.get("intent") != "offtopic":
            event(c, "llm_fallback", intent=res.get("intent"))
            if res.get("intent") == "refuse_or_not_ordered":
                return _propose(c, {"kind": "rto", "reason": "customer refused delivery"})
            if res.get("intent") == "prepaid":
                return _propose(c, {"kind": "prepaid"})
            if res.get("intent") == "reschedule":
                try:
                    d = dt.date.fromisoformat(res["date"]) if res.get("date") else None
                except ValueError:
                    d = None
                p2 = dict(p, date=d, date_found=bool(d), slot=res.get("slot"))
                if d or res.get("slot"):
                    return _reattempt_flow(c, p2)
    event(c, "redirected_off_topic")
    return _reply(c, "redirect")


def _reattempt_flow(c, p):
    s = c["slots"]
    vd = nlu.valid_dates()
    if p["date_found"]:
        if p["date"] not in vd:
            if p["slot"]:
                s["pslot"] = p["slot"]
            save(c)
            return _reply(c, "bad_date", opts=", ".join(T.fmt_date(d) for d in vd))
        s["pdate"] = p["date"].isoformat()
    if p["slot"]:
        s["pslot"] = p["slot"]
    if s.get("pslot") and not s.get("pdate"):
        s["pdate"] = nlu.next_valid_day().isoformat()
    if s.get("pdate") and s.get("pslot"):
        d, sl = s.pop("pdate"), s.pop("pslot")
        return _propose(c, {"kind": "reattempt", "date": d, "slot": sl})
    if s.get("pdate"):
        save(c)
        return _reply(c, "ask_time", date=T.fmt_date(dt.date.fromisoformat(s["pdate"])))
    return _reply(c, "ask_slot")


def _address_flow(c, p, landmark_only=False):
    s, a = c["slots"], p["addr"]
    d = s.setdefault("draft", {})
    if a["line1"]:
        d["line1"] = a["line1"]
    if a["landmark"]:
        d["landmark"] = a["landmark"]
    if a["pin_raw"] and not landmark_only:
        pin = a["pin_raw"]
        d.pop("pin", None)
        if len(pin) != 6 or pin[0] == "0":
            event(c, "pincode_rejected", reason="not 6 digits")
            save(c)
            return _reply(c, "bad_pin", pin=pin)
        try:
            info = TMS(c["tms_key"]).pincode(pin)
        except TMSError as e:
            if e.status in (400, 404, 422):
                event(c, "pincode_rejected", reason="unknown to TMS")
                save(c)
                return _reply(c, "bad_pin", pin=pin)
            c["flag"] = "tms_unavailable"
            event(c, "tms_pincode_check_failed", status=e.status)
            return _reply(c, "tms_fail")
        if isinstance(info, dict) and info.get("valid") is False:
            event(c, "pincode_rejected", reason="invalid per TMS")
            save(c)
            return _reply(c, "bad_pin", pin=pin)
        if isinstance(info, dict) and info.get("serviceable") is False:
            event(c, "pincode_rejected", reason="not serviceable")
            save(c)
            return _reply(c, "pin_unserviceable", pin=pin)
        d["pin"] = pin
        d["city"] = (info or {}).get("city") or (c["ndr"].get("address") or {}).get("city") or ""
        event(c, "pincode_checked", serviceable=True)
    if not d.get("line1"):
        return _reply(c, "ask_address")
    if not d.get("pin"):
        return _reply(c, "ask_pincode")
    if not d.get("landmark"):
        d["await_landmark"] = True
        return _reply(c, "ask_landmark")
    city = d.get("city") or (c["ndr"].get("address") or {}).get("city") or ""
    return _propose(c, {"kind": "address", "line1": d["line1"], "landmark": d["landmark"], "city": city, "pincode": d["pin"]})


def _propose(c, pending):
    s = c["slots"]
    if pending["kind"] not in brands.get(c["ndr"].get("brand"))["allowed_actions"]:
        s.pop("draft", None)
        event(c, "action_not_allowed", action=pending["kind"], brand=c["ndr"].get("brand"))
        return _reply(c, "not_available")
    s["pending"], s["step"] = pending, "confirm"
    s.pop("draft", None)
    return _confirm_text(c)


def _confirm_text(c):
    pend = c["slots"]["pending"]
    k = pend["kind"]
    event(c, "confirmation_requested", action=k)
    if k == "reattempt":
        return _reply(c, "confirm_reattempt", date=T.fmt_date(dt.date.fromisoformat(pend["date"])),
                      slot=T.slot_word(c["lang"], pend["slot"]))
    if k == "address":
        return _reply(c, "confirm_address", line1=pend["line1"], landmark=pend["landmark"], pin=pend["pincode"])
    return _reply(c, "confirm_" + k)


def _confirming(c, p, text):
    s, a = c["slots"], p["addr"]
    new_info = p["rto"] or p["prepaid"] or p["date_found"] or p["slot"] or a["address_like"] or a["only_pin"]
    if new_info:                     # customer corrected something: drop the old proposal, re-propose
        s.pop("step", None)
        s.pop("pending", None)
        return _collect(c, p, text)
    if p["no"]:
        s.pop("step", None)
        s.pop("pending", None)
        event(c, "confirmation_declined")
        return _reply(c, "declined")
    if p["yes"]:
        return _execute(c)
    return _confirm_text(c)


def _execute(c):
    s = c["slots"]
    pend = s["pending"]
    tms, awb, k = TMS(c["tms_key"]), c["awb"], pend["kind"]
    try:
        if k == "reattempt":
            resp, cached = tms.reattempt(awb, pend["date"], pend["slot"], "Confirmed by customer on chat")
        elif k == "address":
            resp, cached = tms.address(awb, pend["line1"], pend["landmark"], pend["city"], pend["pincode"])
        elif k == "prepaid":
            resp, cached = tms.prepaid(awb)
        else:
            resp, cached = tms.rto(awb, pend["reason"])
    except TMSError as e:
        c["flag"] = "tms_write_failed"
        event(c, "tms_write_failed", action=k, status=e.status)
        return _reply(c, "tms_fail")       # pending kept: a later "yes" retries with the same Idempotency-Key
    c["flag"] = None
    event(c, "tms_write", action=k, cached=cached, payload={x: y for x, y in pend.items() if x != "kind"})
    s.pop("pending", None)
    s.pop("step", None)
    c["resolved_at"] = db.now()
    if k == "reattempt":
        c["outcome"], c["state"] = "reattempt_scheduled", "done"
        return _reply(c, "done_reattempt", date=T.fmt_date(dt.date.fromisoformat(pend["date"])),
                      slot=T.slot_word(c["lang"], pend["slot"]))
    if k == "address":
        c["outcome"], c["state"] = "address_updated", "done"
        return _reply(c, "done_address")
    if k == "prepaid":
        c["outcome"], c["state"] = "prepaid_switched", "done"
        return _reply(c, "done_prepaid")
    c["outcome"], c["state"] = "rto_confirmed", "closed"
    return _reply(c, "done_rto")


def _opt_out(c):
    try:
        TMS(c["tms_key"]).opt_out(c["awb"])
        event(c, "tms_write", action="opt_out")
    except TMSError as e:
        c["flag"] = "optout_write_failed"
        event(c, "tms_write_failed", action="opt_out", status=e.status)   # still never message again locally
    c["state"], c["outcome"], c["resolved_at"] = "opted_out", "opted_out", db.now()
    event(c, "opted_out")
    return _reply(c, "opt_out")


def _close_abuse(c):
    c["state"], c["outcome"], c["flag"], c["resolved_at"] = "closed", "closed_abuse", "needs_ops", db.now()
    event(c, "closed_abuse")
    return _reply(c, "close_abuse")


# ---------------------------------------------------------------- reminders / escalation
def _tick(c):
    """Customer silence. First tick: one reminder. Second tick: hand to the ops desk, silently."""
    if c["human"] or c["state"] not in ("active",):
        return []
    if not c["reminded"]:
        c["reminded"] = 1
        event(c, "reminder_sent")
        return _reply(c, "reminder")
    c["state"], c["flag"] = "escalated", "needs_ops"
    event(c, "escalated_to_ops", reason="no_reply_after_reminder")
    save(c)
    return []


def tick(cid):
    with _locks[cid]:
        c = load(cid)
        return _tick(c) if c else []


def sweep():
    now = db.now()
    for r in db.q("SELECT id,reminded,last_agent,last_customer FROM conversations WHERE state='active' AND human=0"):
        la = r["last_agent"] or 0
        if r["last_customer"] and r["last_customer"] > la:
            continue
        gap = config.REMINDER_AFTER_SECONDS * (2 if r["reminded"] else 1)
        if now - la > gap:
            tick(r["id"])


# ---------------------------------------------------------------- human takeover
def takeover(cid, who="ops"):
    with _locks[cid]:
        c = load(cid)
        c["human"] = 1
        event(c, "human_takeover", by=who)
        save(c)


def release(cid, who="ops"):
    with _locks[cid]:
        c = load(cid)
        c["human"] = 0
        event(c, "human_released", by=who)
        save(c)


def human_message(cid, text, who="ops"):
    with _locks[cid]:
        c = load(cid)
        say(c, text, role="human")
        save(c)


# ---------------------------------------------------------------- metrics
def metrics():
    rows = db.q("SELECT * FROM conversations")
    contacted = len(rows)
    resolved = [r for r in rows if r["outcome"]]
    rescued = [r for r in rows if r["outcome"] in RESCUED]
    times = sorted((r["resolved_at"] - r["created"]) for r in resolved if r["resolved_at"])
    cost = (db.one("SELECT COALESCE(SUM(cost_inr),0) c FROM llm_usage") or {"c": 0})["c"]
    by = {}
    for r in rows:
        b = by.setdefault(r["reason"], {"contacted": 0, "rescued": 0})
        b["contacted"] += 1
        b["rescued"] += r["outcome"] in RESCUED
    return {
        "contacted": contacted, "resolved": len(resolved), "rescued": len(rescued),
        "rescued_pct": round(100 * len(rescued) / contacted, 1) if contacted else 0,
        "rto_confirmed": sum(r["outcome"] == "rto_confirmed" for r in rows),
        "opted_out": sum(r["outcome"] == "opted_out" for r in rows),
        "needs_ops": sum(r["flag"] == "needs_ops" or r["state"] == "escalated" for r in rows),
        "human_active": sum(bool(r["human"]) for r in rows),
        "avg_minutes_to_resolve": round(sum(times) / len(times) / 60, 1) if times else None,
        "median_minutes_to_resolve": round(times[len(times) // 2] / 60, 1) if times else None,
        "llm_cost_inr": round(cost, 4),
        "cost_per_rescued_inr": round(cost / len(rescued), 4) if rescued else None,
        "by_reason": by,
    }
