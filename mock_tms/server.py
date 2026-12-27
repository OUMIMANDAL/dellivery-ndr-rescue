"""Local mock of the Dellivery TMS sandbox, built from its docs, with fault injection:
500s, 429s, and the nasty one: a write that SUCCEEDS but whose response is lost."""
import datetime as dt
import itertools
import threading
import time
import uuid

from fastapi import FastAPI, Header, Request
from fastapi.responses import JSONResponse

IST = dt.timezone(dt.timedelta(hours=5, minutes=30))


def create_app(today_fn=None):
    app = FastAPI()
    lock = threading.RLock()
    st = dict(events={}, ships={}, idem={}, fail_n=0, lose_n=0, rl_n=0, calls=0, seq=itertools.count(1), writes=[])
    today = today_fn or (lambda: dt.datetime.now(IST).date())
    app.state.st = st

    @app.middleware("http")
    async def faults(request: Request, call_next):
        if request.url.path.startswith("/_test"):
            return await call_next(request)
        with lock:
            st["calls"] += 1
            if st["rl_n"] > 0:
                st["rl_n"] -= 1
                return JSONResponse({"error": "rate limited"}, 429, headers={"Retry-After": "0"})
            if st["fail_n"] > 0:
                st["fail_n"] -= 1
                return JSONResponse({"error": "flaky"}, 500)
        return await call_next(request)

    def ship_or_404(awb):
        return st["ships"].get(awb)

    def write(awb, key, kind, body, apply):
        with lock:
            if key and key in st["idem"]:
                return st["idem"][key]
            s = ship_or_404(awb)
            if not s:
                return JSONResponse({"error": "unknown awb"}, 404)
            err = apply(s)
            if err:
                return JSONResponse({"error": err}, 400)
            st["writes"].append({"awb": awb, "kind": kind, "body": body, "key": key})
            s["timeline"].append({"at": time.time(), "event": kind, "data": body})
            resp = {"ok": True, "awb": awb, "applied": kind}
            if key:
                st["idem"][key] = resp
            if st["lose_n"] > 0:
                st["lose_n"] -= 1
                return JSONResponse({"error": "gateway timeout (response lost)"}, 500)   # applied, response lost
            return resp

    @app.post("/v1/sandbox/tenants")
    def tenants(body: dict):
        return {"api_key": "key-" + uuid.uuid4().hex[:12], "name": body.get("name")}

    @app.post("/v1/sandbox/ndr")
    def make_ndr(body: dict):
        n = next(st["seq"])
        awb = f"DLVMOCK{n:06d}"
        ev = {"ndr_id": f"NDRMOCK{n:06d}", "awb": awb, "brand": "Plum", "reason_code": body.get("reason_code", "CUSTOMER_NOT_REACHABLE"),
              "courier_remark": "mock", "attempt_no": 1, "attempted_at": "2026-12-26T10:00:00Z", "status": "open",
              "payment_mode": "COD", "cod_amount": 499,
              "customer": {"name": body.get("customer_name", "Asha Rao"), "phone": "9876543210",
                           "preferred_language": body.get("language")},
              "address": {"line1": "12, MG Road", "city": "Pune", "pincode": "411001"}, "items": []}
        with lock:
            st["events"][awb] = ev
            st["ships"][awb] = dict(awb=awb, status="ndr", reattempts=[], address=None, payment_mode="COD",
                                    rto=None, opted_out=False, timeline=[])
        return ev

    @app.get("/v1/ndr")
    def ndr(status: str = "", awb: str = "", page: int = 1, per_page: int = 50):
        evs = [e for e in st["events"].values() if (not awb or e["awb"] == awb) and (not status or e["status"] == status)]
        chunk = evs[(page - 1) * per_page: page * per_page]
        nxt = page + 1 if page * per_page < len(evs) else None
        return {"items": chunk, "page": page, "next_page": nxt, "total": len(evs)}

    @app.get("/v1/shipments/{awb}")
    def shipment(awb: str):
        s = ship_or_404(awb)
        return s if s else JSONResponse({"error": "unknown awb"}, 404)

    @app.post("/v1/shipments/{awb}/reattempt")
    def reattempt(awb: str, body: dict, idempotency_key: str = Header(None)):
        def apply(s):
            try:
                d = dt.date.fromisoformat(body.get("date", ""))
            except ValueError:
                return "bad date"
            if d < today() or d > today() + dt.timedelta(3) or d.weekday() == 6:
                return "date outside window or Sunday"
            if body.get("slot") not in ("morning", "afternoon", "evening"):
                return "bad slot"
            s["reattempts"].append({"date": body["date"], "slot": body["slot"]})
        return write(awb, idempotency_key, "reattempt", body, apply)

    @app.post("/v1/shipments/{awb}/address")
    def address(awb: str, body: dict, idempotency_key: str = Header(None)):
        def apply(s):
            if len(str(body.get("pincode", ""))) != 6:
                return "bad pincode"
            s["address"] = body
        return write(awb, idempotency_key, "address", body, apply)

    @app.post("/v1/shipments/{awb}/payment-mode")
    def payment(awb: str, body: dict, idempotency_key: str = Header(None)):
        def apply(s):
            s["payment_mode"] = body.get("mode")
        return write(awb, idempotency_key, "payment", body, apply)

    @app.post("/v1/shipments/{awb}/rto")
    def rto(awb: str, body: dict, idempotency_key: str = Header(None)):
        def apply(s):
            s["rto"] = body.get("reason")
        return write(awb, idempotency_key, "rto", body, apply)

    @app.post("/v1/shipments/{awb}/opt-out")
    def optout(awb: str, body: dict, idempotency_key: str = Header(None)):
        def apply(s):
            s["opted_out"] = True
        return write(awb, idempotency_key, "optout", body, apply)

    @app.get("/v1/pincodes/{pin}")
    def pincode(pin: str):
        valid = len(pin) == 6 and pin.isdigit() and pin[0] != "0" and pin != "123456"
        return {"pincode": pin, "valid": valid, "serviceable": valid and pin != "999999"}   # real TMS: HTTP 200 either way

    @app.post("/v1/webhooks")
    def hooks(body: dict):
        return {"ok": True}

    @app.post("/_test/faults")
    def set_faults(body: dict):
        for k in ("fail_n", "lose_n", "rl_n"):
            if k in body:
                st[k] = body[k]
        return {k: st[k] for k in ("fail_n", "lose_n", "rl_n")}

    @app.get("/_test/ship/{awb}")
    def ts(awb: str):
        return st["ships"].get(awb) or {}

    @app.get("/_test/writes")
    def tw():
        return st["writes"]

    return app


def serve(app, port):
    import uvicorn
    cfg = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error")
    server = uvicorn.Server(cfg)
    th = threading.Thread(target=server.run, daemon=True)
    th.start()
    import httpx
    for _ in range(100):
        try:
            httpx.get(f"http://127.0.0.1:{port}/_test/writes", timeout=1)
            break
        except Exception:
            time.sleep(0.05)
    return server
