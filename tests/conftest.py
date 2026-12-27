import datetime as dt
import os
import socket
import sys
import tempfile

import httpx
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from app import config, db, nlu
from mock_tms.server import create_app, serve

TODAY = dt.date(2026, 12, 28)  # Monday


@pytest.fixture(scope="session")
def mock():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]; s.close()
    app = create_app(lambda: TODAY)
    serve(app, port)
    return {"base": f"http://127.0.0.1:{port}", "st": app.state.st}


@pytest.fixture(autouse=True)
def env(tmp_path, mock, monkeypatch):
    monkeypatch.setattr(config, "DB_PATH", str(tmp_path / "t.db"))
    monkeypatch.setattr(config, "TMS_BASE", mock["base"])
    monkeypatch.setattr(config, "TMS_RATE_PER_MIN", 1_000_000)
    monkeypatch.setattr(config, "TMS_BACKOFF", 0.001)
    monkeypatch.setattr(nlu, "today_ist", lambda: TODAY)
    db.reset()
    httpx.post(mock["base"] + "/_test/faults", json={"fail_n": 0, "lose_n": 0, "rl_n": 0})
    yield
    db.reset()


@pytest.fixture
def faults(mock):
    def f(**kw):
        httpx.post(mock["base"] + "/_test/faults", json=kw)
    return f


@pytest.fixture
def ndr(mock):
    def make(reason="CUSTOMER_NOT_REACHABLE", lang="en"):
        return httpx.post(mock["base"] + "/v1/sandbox/ndr", json={"reason_code": reason, "language": lang, "customer_name": "Asha Rao"}).json()
    return make


@pytest.fixture
def ship(mock):
    return lambda awb: httpx.get(f"{mock['base']}/_test/ship/{awb}").json()
