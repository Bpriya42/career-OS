import os
from datetime import UTC, datetime, timedelta

from career_os.db.connection import connect
from career_os.db.repos.obs import ObsRepo
from career_os.obs import retention
from career_os.obs.trace import LlmCallRow

NOW = datetime(2026, 6, 1, tzinfo=UTC)


def call(uid, at, path):
    return LlmCallRow(
        uid, None, None, "anthropic", "m", None, None, "p", "1", "h", 1, 1, 0, 0, 0, 0.0, 1, "ok",
        None, 0, None, None, None, None, path, at.isoformat(),
    )  # fmt: skip


def put(base, rel, size=10, age_days=0):
    p = base / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(b"x" * size)
    t = (NOW - timedelta(days=age_days)).timestamp()
    os.utime(p, (t, t))
    return p


def event(r, days_ago):
    r.insert_event(
        source="api", kind="k", status="ok", duration_ms=None, subject_type=None, subject_id=None,
        task_id=None, detail="{}", at=(NOW - timedelta(days=days_ago)).isoformat(),
    )  # fmt: skip


def paths_by_uid(dbp):
    with connect(dbp) as c:
        return {
            x["call_uid"]: x["payload_path"]
            for x in c.execute("SELECT call_uid, payload_path FROM llm_calls")
        }


def test_purge_expired_only(tmp_path, dbp):
    r = ObsRepo(dbp)
    old = put(tmp_path, "traces/2026/01/01/old.json.gz")
    new = put(tmp_path, "traces/2026/05/30/new.json.gz")
    r.insert_llm_call(call("old", NOW - timedelta(days=100), "traces/2026/01/01/old.json.gz"))
    r.insert_llm_call(call("new", NOW - timedelta(days=2), "traces/2026/05/30/new.json.gz"))
    put(tmp_path, "logs/2026-03-01.jsonl")
    put(tmp_path, "logs/2026-03-01.1.jsonl")
    put(tmp_path, "logs/2026-05-31.jsonl")
    event(r, 200)
    event(r, 1)
    out = retention.purge(tmp_path, dbp, {}, now=NOW)
    assert out == {"payloads": 1, "logs": 2, "events": 1, "capped": 0}
    assert not old.exists() and new.exists()
    assert (tmp_path / "logs/2026-05-31.jsonl").exists()
    with connect(dbp) as c:
        assert c.execute("SELECT COUNT(*) FROM pipeline_events").fetchone()[0] == 1
    paths = paths_by_uid(dbp)
    assert paths["old"] is None and paths["new"] == "traces/2026/05/30/new.json.gz"


def test_disk_cap_deletes_oldest_first(tmp_path, dbp):
    r = ObsRepo(dbp)
    mb = 1024 * 1024
    put(tmp_path, "traces/2026/05/01/a.json.gz", mb, age_days=5)
    put(tmp_path, "traces/2026/05/02/b.json.gz", mb, age_days=4)
    c = put(tmp_path, "traces/2026/05/03/c.json.gz", mb, age_days=3)
    for u, d in (("a", "01"), ("b", "02"), ("c", "03")):
        r.insert_llm_call(call(u, NOW - timedelta(days=1), f"traces/2026/05/{d}/{u}.json.gz"))
    out = retention.purge(tmp_path, dbp, {"obs.maxDiskMb": "1"}, now=NOW)
    assert out["capped"] == 2 and c.exists()
    paths = paths_by_uid(dbp)
    assert paths["a"] is None and paths["b"] is None and paths["c"] is not None
