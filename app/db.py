import json, os, sqlite3, threading, time
from . import config

_lock = threading.RLock()
_conn = None

SCHEMA = """
CREATE TABLE IF NOT EXISTS conversations(
  id TEXT PRIMARY KEY, awb TEXT, tms_key TEXT, reason TEXT, family TEXT, lang TEXT,
  name TEXT, state TEXT, outcome TEXT, human INTEGER DEFAULT 0, reminded INTEGER DEFAULT 0,
  slots TEXT DEFAULT '{}', ndr TEXT, flag TEXT, created REAL, updated REAL,
  last_customer REAL, last_agent REAL, resolved_at REAL);
CREATE TABLE IF NOT EXISTS messages(
  id INTEGER PRIMARY KEY AUTOINCREMENT, conv_id TEXT, role TEXT, text TEXT, ts REAL);
CREATE TABLE IF NOT EXISTS events(
  id INTEGER PRIMARY KEY AUTOINCREMENT, awb TEXT, conv_id TEXT, ts REAL, kind TEXT, detail TEXT);
CREATE TABLE IF NOT EXISTS actions(
  key TEXT PRIMARY KEY, base TEXT, awb TEXT, kind TEXT, payload TEXT, status TEXT,
  response TEXT, attempts INTEGER DEFAULT 0, ts REAL);
CREATE TABLE IF NOT EXISTS llm_usage(
  id INTEGER PRIMARY KEY AUTOINCREMENT, conv_id TEXT, ts REAL, tokens_in INTEGER, tokens_out INTEGER, cost_inr REAL);
CREATE INDEX IF NOT EXISTS i_msg ON messages(conv_id);
CREATE INDEX IF NOT EXISTS i_evt ON events(awb);
CREATE INDEX IF NOT EXISTS i_act ON actions(awb, kind);
"""


def conn():
    global _conn
    if _conn is None:
        d = os.path.dirname(config.DB_PATH)
        if d:
            os.makedirs(d, exist_ok=True)
        _conn = sqlite3.connect(config.DB_PATH, check_same_thread=False, isolation_level=None)
        _conn.row_factory = sqlite3.Row
        _conn.execute("PRAGMA journal_mode=WAL")
        _conn.executescript(SCHEMA)
    return _conn


def reset():
    global _conn
    with _lock:
        if _conn is not None:
            _conn.close()
        _conn = None


def run(sql, args=()):
    with _lock:
        return conn().execute(sql, args)


def q(sql, args=()):
    with _lock:
        return [dict(r) for r in conn().execute(sql, args).fetchall()]


def one(sql, args=()):
    rows = q(sql, args)
    return rows[0] if rows else None


def now():
    return time.time()


def jdump(o):
    return json.dumps(o, ensure_ascii=False, sort_keys=True)
