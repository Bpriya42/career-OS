"""The tasks lane: claim the oldest queued task, run its handler in a span, record the outcome (ADR-0026)."""

import json

import factories

from career_os.db.connection import connect
from career_os.db.repos.tasks import TasksRepo
from career_os.worker import tasks as lane
from career_os.worker.task_handlers import scan


def _events(db_path, kind):
    with connect(db_path) as c:
        return [
            (r["status"], r["task_id"])
            for r in c.execute(
                "SELECT status, task_id FROM pipeline_events WHERE source='worker' AND kind=? ORDER BY id",
                (kind,),
            )
        ]


def test_nothing_queued_returns_false(cfg, repo, rules) -> None:
    assert lane.run_one(cfg, rules, repo) is False


def test_unknown_kind_fails_with_plain_sentence(cfg, repo, rules) -> None:
    tid = TasksRepo(repo).enqueue("bogus_kind", {}, "user")
    assert lane.run_one(cfg, rules, repo) is True
    row = TasksRepo(repo).get(tid)
    assert (row["status"], row["error"], row["attempts"]) == ("failed", "no handler for bogus_kind", 1)
    assert _events(cfg.db_path, "task.bogus_kind") == [("started", tid), ("failed", tid)]


def test_handler_result_is_stored_and_span_is_ok(cfg, repo, rules, monkeypatch) -> None:
    seen = {}

    def handler(ctx):
        seen["args"], seen["id"] = ctx.args, ctx.task_id
        return {"added": 2}

    monkeypatch.setitem(scan.HANDLERS, "scan", handler)
    tid = TasksRepo(repo).enqueue("scan", {"trigger": "manual"})
    lane.run_one(cfg, rules, repo)
    row = TasksRepo(repo).get(tid)
    assert row["status"] == "succeeded" and json.loads(row["result"]) == {"added": 2}
    assert seen == {"args": {"trigger": "manual"}, "id": tid}
    assert _events(cfg.db_path, "task.scan") == [("started", tid), ("ok", tid)]


def test_handler_exception_becomes_plain_error(cfg, repo, rules, monkeypatch) -> None:
    from career_os.bridge.env import BridgeUnavailable

    class SubUnavailable(BridgeUnavailable):
        pass

    msg = "Node.js 22 or newer is not installed or not on PATH."
    for exc_type in (BridgeUnavailable, SubUnavailable):

        def boom(ctx, exc_type=exc_type):
            raise exc_type(msg)

        monkeypatch.setitem(scan.HANDLERS, "scan", boom)
        tid = TasksRepo(repo).enqueue("scan")
        lane.run_one(cfg, rules, repo)
        row = TasksRepo(repo).get(tid)
        assert row["status"] == "failed" and row["error"] == msg

    class BridgeUnavailable(Exception):  # lookalike by name only: not the real type
        pass

    def lookalike(ctx):
        raise BridgeUnavailable("nope")

    monkeypatch.setitem(scan.HANDLERS, "scan", lookalike)
    tid = TasksRepo(repo).enqueue("scan")
    lane.run_one(cfg, rules, repo)
    assert TasksRepo(repo).get(tid)["error"] == "BridgeUnavailable: nope"

    def other(ctx):
        raise ValueError("bad value sk-ant-TESTKEY0123456789abcdef")

    monkeypatch.setitem(scan.HANDLERS, "scan", other)
    tid = TasksRepo(repo).enqueue("scan")
    lane.run_one(cfg, rules, repo)
    err = TasksRepo(repo).get(tid)["error"]
    assert err.startswith("ValueError: bad value") and "TESTKEY0123456789" not in err
    assert _events(cfg.db_path, "task.scan")[-1] == ("failed", tid)


def test_oldest_first_and_repo_helpers(cfg, repo, rules) -> None:
    t = TasksRepo(repo)
    first = factories.task(cfg.db_path, kind="liveness", requested_at="2026-11-06T10:00:00+00:00")
    second = factories.task(cfg.db_path, kind="liveness", requested_at="2026-11-06T11:00:00+00:00")
    assert t.running_or_queued("liveness")["id"] == first
    assert t.running_or_queued("scan") is None
    assert t.claim_next()["id"] == first
    assert t.get(first)["status"] == "running"
    t.fail_orphans()
    assert t.get(first)["status"] == "failed" and t.get(first)["error"] == "service restarted"
    assert t.get(second)["status"] == "queued"
    assert [r["id"] for r in t.list(kind="liveness", status="queued")] == [second]
