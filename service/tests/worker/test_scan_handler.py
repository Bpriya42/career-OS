"""The scan / retry_board / retry_all handlers with a fake runner (WP B4)."""

import json
import shutil
from datetime import UTC, datetime

import pytest
from conftest import FIXTURES

from career_os import remote_rocketship
from career_os.bridge import readers, scripts
from career_os.bridge.ingest import ExternalPosting
from career_os.bridge.paths import RootPaths
from career_os.bridge.runner import BridgeResult
from career_os.db.connection import connect
from career_os.db.repos.tasks import TasksRepo
from career_os.worker.task_handlers import TaskContext, scan

LIVE = FIXTURES / "bridge" / "live"


def receipt(**kw) -> readers.ScanReceipt:
    base = {
        "version": readers.RECEIPT_VERSION,
        "date": "2026-11-10",
        "scanned": 2,
        "skipped": 0,
        "found": 762,
        "filtered": 760,
        "duplicates": 0,
        "added": 2,
        "added_urls": [],
        "errors": [],
        "unverified_zero": [],
        "dry_run": False,
    }
    return readers.ScanReceipt(**(base | kw))


class FakeScan:
    """Stands in for scripts.run_scan: writes what career-ops would, returns (result, receipt)."""

    def __init__(self, exit_code=0, rec=None, health=None):
        self.exit_code, self.rec, self.health = exit_code, rec, health or {}
        self.calls: list[dict] = []

    def __call__(self, paths: RootPaths, *, cfg, src, since_days, verify, company=None, task_id=None):
        self.calls.append({"since": since_days, "verify": verify, "company": company})
        if self.exit_code in (0, 2):
            shutil.copyfile(LIVE / "scan-history.tsv", paths.scan_history)
            shutil.copyfile(LIVE / "pipeline.md", paths.pipeline)
        now = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%S.000Z")
        lines = ["timestamp\tcompany\tstatus"] + [f"{now}\t{c}\t{s}" for c, s in self.health.items()]
        paths.portal_health.write_text("\n".join(lines) + "\n", encoding="utf-8")
        res = BridgeResult("scan", [], self.exit_code, "", "stderr text", 12)
        return res, (self.rec or receipt()) if self.exit_code in (0, 2) else None


def add_company(cfg, name, *, health="unknown", enabled=1, failing_since=None) -> int:
    with connect(cfg.db_path) as c:
        c.execute(
            "INSERT INTO companies (name, name_norm, careers_url, provider, enabled, health, failing_since,"
            " created_at, updated_at) VALUES (?, ?, ?, 'greenhouse', ?, ?, ?, 'n', 'n')",
            (
                name,
                name.lower(),
                f"https://boards.example.com/{name.lower()}",
                enabled,
                health,
                failing_since,
            ),
        )
        c.commit()
        return c.execute("SELECT id FROM companies WHERE name = ?", (name,)).fetchone()[0]


@pytest.fixture
def ctx(cfg, repo, rules):
    repo.ensure_default_settings(rules)

    def make(kind="scan", **args):
        tid = TasksRepo(repo).enqueue(kind, args)
        return TaskContext(cfg=cfg, rules=rules, repo=repo, task_id=tid, args=args)

    return make


def run(cfg, monkeypatch, fake) -> None:
    monkeypatch.setattr(scripts, "run_scan", fake)


def runs(cfg):
    with connect(cfg.db_path) as c:
        return c.execute("SELECT * FROM scan_runs ORDER BY id").fetchall()


def events(cfg, source, kind):
    with connect(cfg.db_path) as c:
        return [
            (r["status"], json.loads(r["detail"] or "{}"))
            for r in c.execute(
                "SELECT status, detail FROM pipeline_events WHERE source = ? AND kind = ? ORDER BY id",
                (source, kind),
            )
        ]


def health(cfg, name):
    with connect(cfg.db_path) as c:
        return dict(c.execute("SELECT * FROM companies WHERE name = ?", (name,)).fetchone())


def test_exit_0_records_an_ok_run_ingests_and_marks_boards_ok(cfg, ctx, monkeypatch) -> None:
    add_company(cfg, "Globex Labs")
    fake = FakeScan(0, health={"Globex Labs": "reachable"})
    run(cfg, monkeypatch, fake)
    result = scan.HANDLERS["scan"](ctx("scan", trigger="schedule"))
    (r,) = runs(cfg)
    assert (r["status"], r["trigger"], r["exit_code"]) == ("ok", "schedule", 0)
    assert (r["scanned"], r["found"], r["filtered"], r["added"], r["board_errors"]) == (2, 762, 760, 2, 0)
    assert result == {"scanRunId": r["id"], "added": 2, "filtered": 760, "boardErrors": 0}
    assert fake.calls == [{"since": 3, "verify": True, "company": None}]
    with connect(cfg.db_path) as c:
        assert (
            c.execute("SELECT COUNT(*) FROM scan_results WHERE scan_run_id = ?", (r["id"],)).fetchone()[0]
            == 10
        )
    assert health(cfg, "Globex Labs")["health"] == "ok"
    portals = json.loads(RootPaths.for_cfg(cfg).portals.read_text(encoding="utf-8").split("\n", 1)[1])
    assert [c["name"] for c in portals["tracked_companies"]] == ["Globex Labs"]
    assert RootPaths.for_cfg(cfg).profile.exists()


def test_unverified_zero_marks_the_board_failing(cfg, ctx, monkeypatch) -> None:
    add_company(cfg, "Acme Example")
    run(cfg, monkeypatch, FakeScan(0, health={"Acme Example": "unverified_zero"}))
    scan.HANDLERS["scan"](ctx())
    row = health(cfg, "Acme Example")
    assert row["health"] == "failing"
    assert row["health_reason"] == "The job board returned no jobs and could not be checked."


def test_scan_span_carries_receipt_counts_and_partial_on_exit_2(cfg, ctx, monkeypatch) -> None:
    add_company(cfg, "Globex Labs")
    run(cfg, monkeypatch, FakeScan(0, health={"Globex Labs": "reachable"}))
    scan.HANDLERS["scan"](ctx())
    (_, ok_detail) = events(cfg, "scan", "run")[-1]
    assert events(cfg, "scan", "run")[-1][0] == "ok"
    assert ok_detail["scanned"] == 2 and ok_detail["added"] == 2 and ok_detail["boardErrors"] == 0

    with connect(cfg.db_path) as c:
        c.execute("DELETE FROM scan_results")
        c.commit()
    err = receipt(errors=[{"company": "Globex Labs", "error": "HTTP 404"}])
    run(cfg, monkeypatch, FakeScan(2, err))
    repo_settings = {"bridge.scanHistoryOffset": "0"}
    from career_os.db.repo import Repo

    Repo(cfg.db_path).update_settings(repo_settings)
    scan.HANDLERS["scan"](ctx())
    status, detail = events(cfg, "scan", "run")[-1]
    assert status == "partial" and detail["boardErrors"] == 1
    assert runs(cfg)[-1]["status"] == "partial"


def test_board_health_changes_are_recorded_once(cfg, ctx, monkeypatch) -> None:
    add_company(cfg, "Globex Labs", health="ok")
    err = receipt(errors=[{"company": "Globex Labs", "error": "HTTP 404 from the board"}])
    run(cfg, monkeypatch, FakeScan(2, err, {"Globex Labs": "slug_gone"}))
    scan.HANDLERS["scan"](ctx())
    row = health(cfg, "Globex Labs")
    assert (row["health"], row["health_reason"]) == ("failing", "HTTP 404 from the board")
    first_since = row["failing_since"]
    assert first_since
    assert events(cfg, "board_health", "changed") == [
        ("ok", {"company": "Globex Labs", "from": "ok", "to": "failing", "reason": "HTTP 404 from the board"})
    ]
    # still failing: failing_since is kept and no new change event
    scan.HANDLERS["scan"](ctx())
    assert health(cfg, "Globex Labs")["failing_since"] == first_since
    assert len(events(cfg, "board_health", "changed")) == 1
    # back to normal
    run(cfg, monkeypatch, FakeScan(0, health={"Globex Labs": "reachable"}))
    scan.HANDLERS["scan"](ctx())
    row = health(cfg, "Globex Labs")
    assert (row["health"], row["failing_since"], row["health_reason"]) == ("ok", None, None)
    assert [e[1]["to"] for e in events(cfg, "board_health", "changed")] == ["failing", "ok"]


def test_failing_status_without_a_receipt_error_is_still_failing(cfg, ctx, monkeypatch) -> None:
    add_company(cfg, "Globex Labs")
    run(cfg, monkeypatch, FakeScan(0, health={"Globex Labs": "network"}))
    scan.HANDLERS["scan"](ctx())
    assert health(cfg, "Globex Labs")["health"] == "failing"


def test_exit_1_fails_the_run_and_the_task_and_leaves_health_alone(cfg, ctx, monkeypatch) -> None:
    add_company(cfg, "Globex Labs", health="ok")
    run(cfg, monkeypatch, FakeScan(1))
    with pytest.raises(scan.ScanFailed):
        scan.HANDLERS["scan"](ctx())
    (r,) = runs(cfg)
    assert (r["status"], r["exit_code"], r["stderr_tail"]) == ("failed", 1, "stderr text")
    assert health(cfg, "Globex Labs")["health"] == "ok"
    assert events(cfg, "scan", "run")[-1][0] == "failed"


def test_unavailable_node_marks_the_run_failed(cfg, ctx, monkeypatch) -> None:
    from career_os.bridge.env import BridgeUnavailable

    def boom(*a, **k):
        raise BridgeUnavailable("Node.js 22 or newer is not installed or not on PATH.")

    monkeypatch.setattr(scripts, "run_scan", boom)
    with pytest.raises(BridgeUnavailable):
        scan.HANDLERS["scan"](ctx())
    assert runs(cfg)[0]["status"] == "failed"


def test_retry_board_scans_one_company(cfg, ctx, monkeypatch) -> None:
    add_company(cfg, "Globex Labs")
    cid = add_company(cfg, "Acme Example", health="failing", failing_since="2026-11-01T00:00:00+00:00")
    fake = FakeScan(0, health={"Acme Example": "reachable"})
    run(cfg, monkeypatch, fake)
    scan.HANDLERS["retry_board"](ctx("retry_board", companyId=cid))
    assert fake.calls[0]["company"] == "Acme Example"
    assert runs(cfg)[0]["trigger"] == "retry"
    assert health(cfg, "Acme Example")["health"] == "ok"
    assert health(cfg, "Globex Labs")["health"] == "unknown"  # not part of this run


def test_retry_board_unknown_company_fails_plainly(cfg, ctx, monkeypatch) -> None:
    run(cfg, monkeypatch, FakeScan(0))
    with pytest.raises(scan.ScanFailed, match="not in your tracked list"):
        scan.HANDLERS["retry_board"](ctx("retry_board", companyId=999))


def test_retry_all_writes_only_failing_companies(cfg, ctx, monkeypatch) -> None:
    add_company(cfg, "Globex Labs", health="ok")
    add_company(cfg, "Acme Example", health="failing", failing_since="2026-11-01T00:00:00+00:00")
    fake = FakeScan(0, health={"Acme Example": "reachable"})
    run(cfg, monkeypatch, fake)
    scan.HANDLERS["retry_all"](ctx("retry_all"))
    portals = json.loads(RootPaths.for_cfg(cfg).portals.read_text(encoding="utf-8").split("\n", 1)[1])
    assert [c["name"] for c in portals["tracked_companies"]] == ["Acme Example"]
    assert fake.calls[0]["company"] is None and runs(cfg)[0]["trigger"] == "retry"
    assert health(cfg, "Acme Example")["health"] == "ok"


def test_all_three_kinds_are_registered() -> None:
    from career_os.worker.task_handlers import all_handlers

    assert {"scan", "retry_board", "retry_all"} <= set(all_handlers())


# ---- Remote Rocketship as a second source (the saved remote-jobs-finder search) ----


def rr_posting(i: int, title="AI Engineer", location="Remote (United States)") -> ExternalPosting:
    return ExternalPosting(
        url=f"https://jobs.ashbyhq.com/acme/{i}",
        title=title,
        company="Acme AI",
        location=location,
        portal="remoterocketship",
        posted_at="2026-11-18T10:00:00+00:00",
        listing_key=f"rr:{i}",
    )


@pytest.fixture
def rr_setup(tmp_path, monkeypatch):
    """A saved key and search, and a fake fetch that records its calls."""
    d = tmp_path / "rr-config"
    d.mkdir()
    (d / "api-key").write_text("openclaw_test\n", encoding="utf-8")
    (d / "preferences.json").write_text(
        json.dumps(
            {"lastQueryFilters": {"jobTitleFilters": ["AI Engineer"], "locationFilters": ["United States"]}}
        ),
        encoding="utf-8",
    )
    monkeypatch.setenv("REMOTE_ROCKETSHIP_CONFIG_DIR", str(d))
    state = {
        "calls": [],
        "postings": [rr_posting(1), rr_posting(2, title="Staff AI Engineer")],
        "error": None,
    }

    def fake_fetch(key, filters, **kw):
        state["calls"].append((key, filters))
        if state["error"]:
            raise remote_rocketship.RemoteRocketshipError(state["error"])
        return state["postings"]

    monkeypatch.setattr(remote_rocketship, "fetch", fake_fetch)
    return state


def rr_rows(cfg):
    with connect(cfg.db_path) as c:
        return c.execute(
            "SELECT * FROM scan_results WHERE portal = 'remoterocketship' ORDER BY url"
        ).fetchall()


def test_scan_adds_remote_rocketship_postings_to_the_same_run(cfg, ctx, monkeypatch, rr_setup) -> None:
    add_company(cfg, "Globex Labs")
    run(cfg, monkeypatch, FakeScan(0, health={"Globex Labs": "reachable"}))
    result = scan.HANDLERS["scan"](ctx())
    assert rr_setup["calls"] == [
        ("openclaw_test", {"jobTitleFilters": ["AI Engineer"], "locationFilters": ["United States"]})
    ]
    (r,) = runs(cfg)
    assert (r["status"], r["found"], r["added"], r["board_errors"]) == ("ok", 762 + 2, 2 + 2, 0)
    assert result["added"] == 4
    rows = rr_rows(cfg)
    assert [(x["title"], x["scan_run_id"], x["co_status"]) for x in rows] == [
        ("AI Engineer", r["id"], "added"),
        ("Staff AI Engineer", r["id"], "added"),
    ]
    assert rows[1]["triage_group"] == "skip"  # triaged like any other posting (Staff title)
    assert all(x["triage_decision_id"] for x in rows)
    status, detail = events(cfg, "scan", "remote_rocketship")[-1]
    assert status == "ok" and detail == {"found": 2, "added": 2, "duplicates": 0, "error": None}
    assert "openclaw_test" not in json.dumps(events(cfg, "scan", "run"))


def test_remote_rocketship_rows_do_not_move_the_history_cursor(cfg, ctx, repo, monkeypatch, rr_setup) -> None:
    run(cfg, monkeypatch, FakeScan(0))
    scan.HANDLERS["scan"](ctx())
    cursor = repo.settings()["bridge.scanHistoryOffset"]
    scan.HANDLERS["scan"](ctx())  # same postings again: duplicates, cursor unchanged
    assert repo.settings()["bridge.scanHistoryOffset"] == cursor
    assert len(rr_rows(cfg)) == 2
    assert events(cfg, "scan", "remote_rocketship")[-1][1]["duplicates"] == 2


def test_remote_rocketship_failure_makes_the_scan_partial_not_failed(cfg, ctx, monkeypatch, rr_setup) -> None:
    rr_setup["error"] = "Your Remote Rocketship membership is not active."
    run(cfg, monkeypatch, FakeScan(0))
    result = scan.HANDLERS["scan"](ctx())
    (r,) = runs(cfg)
    assert (r["status"], r["board_errors"], r["added"]) == ("partial", 1, 2)
    assert result["boardErrors"] == 1
    status, detail = events(cfg, "scan", "remote_rocketship")[-1]
    assert status == "failed" and detail["error"] == "Your Remote Rocketship membership is not active."
    assert rr_rows(cfg) == []


def test_switched_off_or_not_set_up_skips_remote_rocketship(cfg, ctx, repo, monkeypatch, rr_setup) -> None:
    run(cfg, monkeypatch, FakeScan(0))
    repo.update_settings({"scan.remoteRocketship": "false"})
    scan.HANDLERS["scan"](ctx())
    assert rr_setup["calls"] == [] and events(cfg, "scan", "remote_rocketship") == []

    repo.update_settings({"scan.remoteRocketship": "true"})
    monkeypatch.setenv("REMOTE_ROCKETSHIP_CONFIG_DIR", str(cfg.data_dir / "nowhere"))
    scan.HANDLERS["scan"](ctx())
    assert rr_setup["calls"] == []
    assert events(cfg, "scan", "remote_rocketship") == [("skipped", {"reason": "no API key"})]
    assert runs(cfg)[-1]["status"] == "ok"


def test_retries_do_not_run_remote_rocketship(cfg, ctx, monkeypatch, rr_setup) -> None:
    cid = add_company(cfg, "Acme Example", health="failing", failing_since="2026-11-01T00:00:00+00:00")
    run(cfg, monkeypatch, FakeScan(0, health={"Acme Example": "reachable"}))
    scan.HANDLERS["retry_board"](ctx("retry_board", companyId=cid))
    scan.HANDLERS["retry_all"](ctx("retry_all"))
    assert rr_setup["calls"] == []
