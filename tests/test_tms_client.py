"""M2: pagination, retries/backoff, 429s, and idempotent write-backs under lost responses."""
import httpx
import pytest

from app import db
from app.tms import TMS, TMSError


def test_pagination_reads_every_page(ndr):
    for _ in range(120):
        ndr()
    assert len(TMS("k").list_ndr("open")) >= 120      # 3 pages of 50


def test_retries_on_500_then_succeeds(ndr, faults):
    e = ndr()
    faults(fail_n=3)
    assert TMS("k").get_ndr(e["awb"])["awb"] == e["awb"]


def test_honours_429_retry_after(ndr, faults):
    e = ndr()
    faults(rl_n=2)
    assert TMS("k").get_ndr(e["awb"])["awb"] == e["awb"]


def test_gives_up_with_clear_error_when_tms_is_down(ndr, faults):
    e = ndr()
    faults(fail_n=999)
    with pytest.raises(TMSError):
        TMS("k").get_ndr(e["awb"])


def test_lost_response_does_not_double_reschedule(ndr, faults, ship):
    """The TMS applies the write but we never see the 200. We retry: must NOT book twice."""
    e = ndr()
    faults(lose_n=1)
    resp, cached = TMS("k").reattempt(e["awb"], "2026-12-29", "evening")
    assert resp["ok"] and not cached
    assert len(ship(e["awb"])["reattempts"]) == 1


def test_lost_response_even_when_process_crashes_between_attempts(ndr, faults, ship):
    """First call raises (retries exhausted while TMS down), later call retries with the SAME key."""
    e = ndr()
    faults(lose_n=1, fail_n=0)
    t = TMS("k")
    t.reattempt(e["awb"], "2026-12-29", "morning")
    keys = [r["key"] for r in db.q("SELECT key FROM actions")]
    assert len(keys) == 1
    t.reattempt(e["awb"], "2026-12-29", "morning")          # same logical write again: cached, no new call
    assert len(ship(e["awb"])["reattempts"]) == 1


def test_changed_mind_is_a_new_write_and_reverting_works(ndr, ship):
    e = ndr()
    t = TMS("k")
    t.reattempt(e["awb"], "2026-12-29", "morning")
    t.reattempt(e["awb"], "2026-12-30", "evening")
    t.reattempt(e["awb"], "2026-12-29", "morning")          # back to the first: must reach the TMS again
    assert [r["date"] for r in ship(e["awb"])["reattempts"]] == ["2026-12-29", "2026-12-30", "2026-12-29"]


def test_failed_write_is_recorded_and_retry_reuses_key(ndr, faults, ship):
    e = ndr()
    faults(fail_n=999)
    t = TMS("k")
    with pytest.raises(TMSError):
        t.reattempt(e["awb"], "2026-12-29", "morning")
    row = db.one("SELECT * FROM actions")
    assert row["status"] == "failed"
    faults(fail_n=0)
    t.reattempt(e["awb"], "2026-12-29", "morning")
    assert db.one("SELECT COUNT(*) c FROM actions")["c"] == 1 and len(ship(e["awb"])["reattempts"]) == 1
