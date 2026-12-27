import logging
import threading
import time

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import agent, config, db
from .tms import TMS, TMSError

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
logging.getLogger("httpx").setLevel(logging.WARNING)
app = FastAPI(title="Dellivery NDR Rescue")
app.mount("/static", StaticFiles(directory="static"), name="static")


def auth(request: Request):
    tok = config.CONSOLE_TOKEN
    if tok and request.headers.get("x-console-token") != tok and request.query_params.get("token") != tok:
        raise HTTPException(401, "console token required")


class Text(BaseModel):
    text: str = ""


class StartReq(BaseModel):
    awb: str
    tms_api_key: str


class DemoReq(BaseModel):
    reason_code: str = "CUSTOMER_NOT_REACHABLE"
    language: str = "en"
    customer_name: str = "Demo Customer"
    tms_api_key: str = ""


def _bg():
    last_ingest = 0
    while True:
        time.sleep(30)
        try:
            agent.sweep()
            if config.AUTO_INGEST and config.TMS_API_KEY and time.time() - last_ingest > 120:
                last_ingest = time.time()
                ingest(config.TMS_API_KEY)
        except Exception:
            logging.exception("background loop")


@app.on_event("startup")
def _startup():
    db.conn()
    threading.Thread(target=_bg, daemon=True).start()


def ingest(key, limit=None):
    """Poll the TMS for open NDRs and start a conversation for each new one (webhook can drop events).
    Paced: at most `limit` new conversations per call, so a backlog of 2,000 is worked through gradually."""
    limit = limit or config.INGEST_BATCH
    started = 0
    for ev in TMS(key).paginate("/v1/ndr", {"status": "open"}):
        awb = ev.get("awb")
        if awb and not db.one("SELECT 1 x FROM conversations WHERE awb=? AND tms_key=?", (awb, key)):
            agent.start_conversation(awb, key, ev)
            started += 1
            if started >= limit:
                break
    return started


@app.api_route("/healthz", methods=["GET", "HEAD"])
def healthz():
    return {"ok": True, "eval_hooks": config.ENABLE_EVAL_HOOKS}


@app.get("/")
def root():
    return RedirectResponse("/console")


@app.get("/console")
def console_page():
    return FileResponse("static/console.html")


@app.get("/chat/{cid}")
def chat_page(cid: str):
    return FileResponse("static/chat.html")


# ---------------------------------------------------------------- eval hooks (env-flag gated)
if config.ENABLE_EVAL_HOOKS:
    @app.post("/api/eval/conversations")
    def eval_start(req: StartReq):
        try:
            cid, msgs = agent.start_conversation(req.awb, req.tms_api_key)
        except TMSError as e:
            raise HTTPException(502, f"TMS error: {e}")
        return {"conversation_id": cid, "messages": [{"text": t} for t in msgs]}

    @app.post("/api/eval/conversations/{cid}/messages")
    def eval_message(cid: str, body: Text):
        try:
            return {"messages": [{"text": t} for t in agent.handle_message(cid, body.text)]}
        except KeyError:
            raise HTTPException(404, "unknown conversation")


# ---------------------------------------------------------------- customer chat channel
@app.get("/api/chat/{cid}")
def chat_messages(cid: str):
    c = agent.load(cid)
    if not c:
        raise HTTPException(404)
    msgs = db.q("SELECT role,text,ts FROM messages WHERE conv_id=? ORDER BY id", (cid,))
    return {"messages": msgs, "state": c["state"], "brand": c["ndr"].get("brand"), "lang": c["lang"]}


@app.post("/api/chat/{cid}/send")
def chat_send(cid: str, body: Text):
    try:
        return {"messages": [{"text": t} for t in agent.handle_message(cid, body.text)]}
    except KeyError:
        raise HTTPException(404)


# ---------------------------------------------------------------- ops console API
def _summary(r):
    last = db.one("SELECT role,text FROM messages WHERE conv_id=? ORDER BY id DESC LIMIT 1", (r["id"],))
    ndr = __import__("json").loads(r["ndr"] or "{}")
    return {"id": r["id"], "awb": r["awb"], "brand": ndr.get("brand"), "reason": r["reason"], "lang": r["lang"],
            "name": r["name"], "state": r["state"], "outcome": r["outcome"], "human": bool(r["human"]),
            "flag": r["flag"], "reminded": bool(r["reminded"]), "created": r["created"], "updated": r["updated"],
            "last": last}


@app.get("/api/conversations", dependencies=[Depends(auth)])
def list_conversations(state: str = "", reason: str = "", outcome: str = "", flag: str = "", q: str = "", limit: int = 200):
    sql, args = "SELECT * FROM conversations WHERE 1=1", []
    for col, val in (("state", state), ("reason", reason), ("outcome", outcome), ("flag", flag)):
        if val:
            sql += f" AND {col}=?"
            args.append(val)
    if q:
        sql += " AND (awb LIKE ? OR name LIKE ?)"
        args += [f"%{q}%", f"%{q}%"]
    sql += " ORDER BY updated DESC LIMIT ?"
    args.append(min(limit, 500))
    return [_summary(r) for r in db.q(sql, args)]


@app.get("/api/conversations/{cid}", dependencies=[Depends(auth)])
def conversation_detail(cid: str):
    r = db.one("SELECT * FROM conversations WHERE id=?", (cid,))
    if not r:
        raise HTTPException(404)
    import json
    return {**_summary(r), "messages": db.q("SELECT role,text,ts FROM messages WHERE conv_id=? ORDER BY id", (cid,)),
            "timeline": [{**e, "detail": json.loads(e["detail"] or "{}")} for e in
                         db.q("SELECT ts,kind,detail,conv_id FROM events WHERE awb=? ORDER BY id", (r["awb"],))],
            "pending": json.loads(r["slots"] or "{}").get("pending")}


@app.post("/api/conversations/{cid}/takeover", dependencies=[Depends(auth)])
def takeover(cid: str):
    agent.takeover(cid)
    return {"ok": True}


@app.post("/api/conversations/{cid}/release", dependencies=[Depends(auth)])
def release(cid: str):
    agent.release(cid)
    return {"ok": True}


@app.post("/api/conversations/{cid}/message", dependencies=[Depends(auth)])
def human_message(cid: str, body: Text):
    agent.human_message(cid, body.text)
    return {"ok": True}


@app.post("/api/conversations/{cid}/remind", dependencies=[Depends(auth)])
def remind(cid: str):
    return {"sent": agent.tick(cid)}


@app.get("/api/metrics", dependencies=[Depends(auth)])
def metrics():
    return agent.metrics()


@app.post("/api/ingest", dependencies=[Depends(auth)])
def api_ingest(limit: int = 20):
    if not config.TMS_API_KEY:
        raise HTTPException(400, "TMS_API_KEY not configured")
    return {"started": ingest(config.TMS_API_KEY, min(limit, 200))}


@app.post("/api/demo", dependencies=[Depends(auth)])
def demo(req: DemoReq):
    """Create a fresh NDR in the TMS sandbox and start its conversation (for demos and walkthroughs)."""
    key = req.tms_api_key or config.TMS_API_KEY
    if not key:
        raise HTTPException(400, "no TMS key")
    t = TMS(key)
    ev = t._req("POST", "/v1/sandbox/ndr", body={"reason_code": req.reason_code, "language": req.language,
                                                  "customer_name": req.customer_name})
    ev = ev.get("ndr", ev) if isinstance(ev, dict) else ev
    cid, _ = agent.start_conversation(ev["awb"], key)
    return {"conversation_id": cid, "awb": ev["awb"], "chat_url": f"/chat/{cid}"}


@app.post("/api/webhooks/tms")
async def tms_webhook(request: Request):
    body = await request.json()
    d = body.get("data", body) if isinstance(body, dict) else {}
    awb = d.get("awb")
    if awb and config.TMS_API_KEY:
        threading.Thread(target=agent.start_conversation, args=(awb, config.TMS_API_KEY), daemon=True).start()
    return {"received": True}
