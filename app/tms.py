"""TMS client: rate limiting, retries with backoff, pagination, idempotent write-backs."""
import hashlib, json, logging, random, threading, time
import httpx
from . import config, db

log = logging.getLogger("tms")


class TMSError(Exception):
    def __init__(self, status, body=""):
        super().__init__(f"TMS {status}: {str(body)[:200]}")
        self.status, self.body = status, body


class RateLimiter:
    """Token bucket. Shared per API key so every request path respects the 30/min limit."""

    def __init__(self, per_min):
        self.cap, self.tokens, self.rate = per_min, float(per_min), per_min / 60.0
        self.t, self.lock = time.monotonic(), threading.Lock()

    def acquire(self):
        while True:
            with self.lock:
                now = time.monotonic()
                self.tokens = min(self.cap, self.tokens + (now - self.t) * self.rate)
                self.t = now
                if self.tokens >= 1:
                    self.tokens -= 1
                    return
                wait = (1 - self.tokens) / self.rate
            time.sleep(wait)


_limiters, _llock = {}, threading.Lock()


def limiter_for(key):
    with _llock:
        if key not in _limiters:
            _limiters[key] = RateLimiter(config.TMS_RATE_PER_MIN)
        return _limiters[key]


def items_of(data):
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        for k in ("items", "data", "events", "results", "ndrs", "ndr"):
            if isinstance(data.get(k), list):
                return data[k]
    return []


class TMS:
    def __init__(self, key, base=None):
        self.key = key
        self.base = (base or config.TMS_BASE).rstrip("/")
        self.lim = limiter_for(key)
        self.http = httpx.Client(timeout=15)
        self.kid = hashlib.sha256((key or "").encode()).hexdigest()[:8]

    # ---- low level -------------------------------------------------
    def _sleep(self, attempt):
        d = min(8.0, config.TMS_BACKOFF * (2 ** attempt))
        time.sleep(d * (0.5 + random.random() / 2))

    def _req(self, method, path, params=None, body=None, headers=None):
        h = {"Authorization": f"Bearer {self.key}", **(headers or {})}
        last = None
        for attempt in range(config.TMS_RETRIES):
            self.lim.acquire()
            try:
                r = self.http.request(method, self.base + path, params=params, json=body, headers=h)
            except httpx.TransportError as e:
                last = e
                self._sleep(attempt)
                continue
            if r.status_code == 429:
                try:
                    wait = float(r.headers.get("Retry-After", "1"))
                except ValueError:
                    wait = 1.0
                time.sleep(min(wait, 30))
                last = TMSError(429, r.text)
                continue
            if r.status_code >= 500:
                last = TMSError(r.status_code, r.text)
                self._sleep(attempt)
                continue
            if r.status_code >= 400:
                raise TMSError(r.status_code, r.text)
            try:
                return r.json() if r.content else {}
            except ValueError:
                return {}
        raise TMSError(599, f"retries exhausted: {last}")

    # ---- reads -----------------------------------------------------
    def paginate(self, path, params=None, per_page=50, max_pages=500):
        page = 1
        while page and page <= max_pages:
            data = self._req("GET", path, params={**(params or {}), "page": page, "per_page": per_page})
            yield from items_of(data)
            page = data.get("next_page") if isinstance(data, dict) else None

    def list_ndr(self, status="open"):
        return list(self.paginate("/v1/ndr", {"status": status}))

    def get_ndr(self, awb):
        evs = [e for e in self.paginate("/v1/ndr", {"awb": awb}) if e.get("awb", awb) == awb]
        if not evs:
            raise TMSError(404, f"no NDR for {awb}")
        open_ = [e for e in evs if str(e.get("status", "open")).lower() == "open"]
        return (open_ or evs)[-1]

    def shipment(self, awb):
        return self._req("GET", f"/v1/shipments/{awb}")

    def pincode(self, pin):
        return self._req("GET", f"/v1/pincodes/{pin}")

    # ---- idempotent writes ------------------------------------------
    def write(self, awb, kind, path, body):
        """Returns (response, cached). Same logical write is never applied twice, even if the
        TMS applied it but we lost the response: retries reuse the same Idempotency-Key."""
        payload = db.jdump(body)
        base = hashlib.sha256(f"{self.kid}|{awb}|{kind}|{payload}".encode()).hexdigest()[:32]
        latest = db.one("SELECT * FROM actions WHERE awb=? AND kind=? ORDER BY ts DESC, rowid DESC LIMIT 1", (awb, kind))
        if latest and latest["base"] == base and latest["status"] == "done":
            return json.loads(latest["response"] or "{}"), True      # already applied, still current
        if latest and latest["base"] == base:                          # pending/failed: retry same key
            key = latest["key"]
        else:                                                          # new or reverting payload: new key
            seq = db.one("SELECT COUNT(*) c FROM actions WHERE base=?", (base,))["c"]
            key = base if seq == 0 else f"{base}-{seq}"
            db.run("INSERT INTO actions(key,base,awb,kind,payload,status,attempts,ts) VALUES(?,?,?,?,?,?,0,?)",
                   (key, base, awb, kind, payload, "pending", db.now()))
        db.run("UPDATE actions SET attempts=attempts+1 WHERE key=?", (key,))
        try:
            resp = self._req("POST", path, body=body, headers={"Idempotency-Key": key})
        except TMSError as e:
            db.run("UPDATE actions SET status='failed', response=? WHERE key=?", (str(e), key))
            raise
        db.run("UPDATE actions SET status='done', response=?, ts=? WHERE key=?", (db.jdump(resp), db.now(), key))
        return resp, False

    def reattempt(self, awb, date, slot, note=""):
        return self.write(awb, "reattempt", f"/v1/shipments/{awb}/reattempt", {"date": date, "slot": slot, "note": note})

    def address(self, awb, line1, landmark, city, pincode):
        return self.write(awb, "address", f"/v1/shipments/{awb}/address",
                          {"line1": line1, "landmark": landmark, "city": city, "pincode": pincode})

    def prepaid(self, awb):
        return self.write(awb, "payment", f"/v1/shipments/{awb}/payment-mode", {"mode": "prepaid"})

    def rto(self, awb, reason):
        return self.write(awb, "rto", f"/v1/shipments/{awb}/rto", {"reason": reason})

    def opt_out(self, awb):
        return self.write(awb, "optout", f"/v1/shipments/{awb}/opt-out", {})
