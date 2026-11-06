import json

import pytest

from career_os.db.connection import connect
from career_os.obs import events


def rows(p):
    with connect(p) as c:
        return c.execute("SELECT * FROM pipeline_events ORDER BY id").fetchall()


def test_span_ok(dbp):
    with events.span(dbp, "worker", "task", subject_type="job", subject_id=1):
        pass
    r = rows(dbp)
    assert [x["status"] for x in r] == ["started", "ok"] and r[1]["duration_ms"] >= 0


def test_span_failure_redacted_and_reraised(dbp):
    with pytest.raises(ValueError), events.span(dbp, "api", "boom"):
        raise ValueError("bad Bearer abcdefgh12345 thing")
    r = rows(dbp)
    assert r[-1]["status"] == "failed"
    d = json.loads(r[-1]["detail"])
    assert d["error"] == "ValueError" and "abcdefgh12345" not in d["message"]


def test_span_partial(dbp):
    with events.span(dbp, "scan", "run") as h:
        h.status = "partial"
        h.detail["n"] = 2
    assert rows(dbp)[-1]["status"] == "partial"


def test_emit_redacts_detail(dbp):
    events.emit(dbp, "api", "x", "ok", detail={"apiKey": "k"})
    assert json.loads(rows(dbp)[0]["detail"]) == {"apiKey": "[redacted]"}
