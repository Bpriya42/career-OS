"""Discover API (TP §4.5): grouping and signals, evaluate, evaluate-all, skip/restore, filtered, alert."""

import json
from datetime import UTC, datetime, timedelta

import factories
import pytest

from career_os.bridge import env as benv
from career_os.bridge import runner
from career_os.db.connection import connect
from career_os.domain.decision import Decision
from career_os.obs import decisions
from career_os.worker import tasks as lane


class FakeProc:
    def __init__(self, out: str, code: int = 0):
        self._out, self.returncode = out.encode(), code

    def communicate(self, input=None, timeout=None):
        return self._out, b""


@pytest.fixture
def fake_node(monkeypatch):
    """Replace the node child process; `state` sets stdout/exit per script and records calls."""
    state: dict = {"out": {}, "code": {}, "calls": []}
    monkeypatch.setattr(benv, "node_path", lambda: "node")

    def popen(argv, **kw):
        script = argv[1].replace("\\", "/").rsplit("/", 1)[-1]
        state["calls"].append((script, argv[2:]))
        return FakeProc(state["out"].get(script, ""), state["code"].get(script, 0))

    monkeypatch.setattr(runner.subprocess, "Popen", popen)
    return state


def iso(**delta) -> str:
    return (datetime.now(UTC) - timedelta(**delta)).isoformat()


def result(cfg, **kw) -> int:
    kw.setdefault("created_at", iso(hours=1))
    return factories.scan_result(cfg.db_path, **kw)


def events(cfg, kind):
    with connect(cfg.db_path) as c:
        return c.execute("SELECT * FROM pipeline_events WHERE kind = ? ORDER BY id", (kind,)).fetchall()


def same_key(cfg, job_id, company, title):
    with connect(cfg.db_path) as c:
        c.execute(
            "UPDATE jobs SET location = '', dup_key = ? WHERE id = ?",
            (f"{company}|{title}|".lower(), job_id),
        )
        c.commit()


def test_grouping_and_signals(client, cfg, repo):
    co = factories.company(cfg.db_path, name="Initech Labs", tier="A", provider="greenhouse")
    with connect(cfg.db_path) as c:
        for n in ("Pat Example", "Sam Example"):
            c.execute(
                "INSERT INTO contacts (name, company, created_at, updated_at)"
                " VALUES (?, 'initech  labs', ?, ?)",
                (n, iso(days=1), iso(days=1)),
            )
        c.commit()
    sig = json.dumps({"warmCount": 0, "repostCount": 2, "aboveBand": True, "triggerContactIds": [7]})
    w = result(
        cfg,
        title="Agentic AI Engineer",
        company="Initech Labs",
        company_id=co,
        portal="greenhouse",
        posted_at=iso(hours=3),
        signals=sig,
    )
    result(cfg, title="ML Engineer", group="maybe", company="Other Example", portal="hackernews-jobs")
    result(cfg, title="Staff Chef", group="skip", company="Other Example", portal="builtin-x")
    result(cfg, title="Old", created_at=iso(days=30))
    result(cfg, title="Filtered One", group="filtered", co_status="skipped_title")
    result(cfg, title="Has Job", job_id=factories.job(cfg.db_path))
    result(cfg, title="Dismissed Worth", dismissed_at=iso(hours=1))
    data = client.get("/discover").json()
    assert [r["title"] for r in data["groups"]["worth"]] == ["Agentic AI Engineer"]
    row = data["groups"]["worth"][0]
    assert row["id"] == w and row["fresh"] is True and row["companyTier"] == "A"
    assert row["signals"] == {"warmCount": 2, "repostCount": 2, "aboveBand": True, "triggerContactIds": [7]}
    assert row["sourceLabel"] == "Company board"
    assert data["groups"]["maybe"][0]["sourceLabel"] == "HN Who's hiring"
    assert data["groups"]["skip"][0]["sourceLabel"] == "Built In"
    assert data["filteredCount"] == 1
    assert data["evaluateAll"]["count"] == 1 and data["evaluateAll"]["estimateUsd"] > 0
    assert data["scan"]["companies"] == 1 and data["scan"]["boards"] == 1
    wide = client.get("/discover", params={"days": 60}).json()
    assert "Old" in [r["title"] for r in wide["groups"]["worth"]]


def test_evaluate_with_jd_creates_scan_job(client, cfg, repo, fake_node):
    fake_node["out"]["fetch-jd.mjs"] = "Build agents. Python required."
    rid = result(cfg, url="https://example.com/jobs/1")
    r = client.post(f"/discover/{rid}/evaluate")
    assert r.status_code == 201
    job = r.json()["job"]
    assert job["source"] == "scan" and job["processingStatus"] == "awaiting_screening"
    assert client.get(f"/jobs/{job['id']}").json()["job"]["source"] == "scan"
    assert client.get("/discover").json()["groups"]["worth"] == []
    assert [e["status"] for e in events(cfg, "fetch_jd")] == ["started", "ok"]
    with connect(cfg.db_path) as c:
        assert (
            c.execute("SELECT jd_text FROM jobs WHERE id = ?", (job["id"],)).fetchone()[0].startswith("Build")
        )
        assert c.execute("SELECT job_id FROM scan_results WHERE id = ?", (rid,)).fetchone()[0] == job["id"]


def test_evaluate_miss_and_missing_node_need_review(client, cfg, repo, fake_node, monkeypatch):
    fake_node["code"]["fetch-jd.mjs"] = 1
    a = client.post(f"/discover/{result(cfg, title='A', url='https://example.com/a')}/evaluate")
    assert a.status_code == 201
    assert a.json()["job"]["processingStatus"] == "needs_review"
    assert "could not be read" in a.json()["job"]["statusDetail"]

    def gone():
        raise benv.BridgeUnavailable("Node.js 22 or newer is not installed or not on PATH.")

    monkeypatch.setattr(benv, "node_path", gone)
    b = client.post(f"/discover/{result(cfg, title='B', url='https://example.com/b')}/evaluate")
    assert b.status_code == 201 and b.json()["job"]["processingStatus"] == "needs_review"


def test_evaluate_duplicate_and_404(client, cfg, repo, fake_node):
    existing = factories.job(cfg.db_path, title="AI Engineer", company="Initech Labs")
    same_key(cfg, existing, "Initech Labs", "AI Engineer")
    rid = result(cfg, title="AI Engineer", company="Initech Labs", location="")
    r = client.post(f"/discover/{rid}/evaluate")
    assert r.status_code == 409 and r.json()["code"] == "duplicate" and r.json()["jobId"] == existing
    assert client.post("/discover/999/evaluate").status_code == 404


def test_evaluate_all_task(client, cfg, repo, fake_node, rules):
    fake_node["out"]["fetch-jd.mjs"] = "JD text"
    a = result(cfg, title="One", url="https://example.com/1", location="")
    b = result(cfg, title="Two", url="https://example.com/2", location="")
    same_key(cfg, factories.job(cfg.db_path, title="Two", company="Initech Labs"), "Initech Labs", "Two")
    r = client.post("/discover/evaluate-all", json={"ids": [a, b, 999]})
    assert r.status_code == 202 and r.json()["kind"] == "evaluate_batch"
    assert lane.run_one(cfg, rules, repo) is True
    out = client.get(f"/tasks/{r.json()['id']}").json()
    assert out["status"] == "succeeded"
    res = out["result"]
    assert len(res["created"]) == 1 and res["duplicates"] == [b]
    assert res["failed"] == [{"id": 999, "reason": "Result not found."}]
    assert client.post("/discover/evaluate-all", json={"ids": list(range(51))}).status_code == 422


def seed_decision(cfg, rid, key):
    return decisions.record(
        cfg, Decision("triage", "scan_result", rid, {"t": rid}, "rules/lanes.json", {"group": key}, key)
    )


def test_skip_restore_record_overrides(client, cfg, repo):
    rid = result(cfg)
    did = seed_decision(cfg, rid, "worth")
    s = client.post(f"/discover/{rid}/skip", json={"reason": "not for me"})
    assert s.status_code == 200 and s.json()["group"] == "skip"
    with connect(cfg.db_path) as c:
        assert (
            c.execute("SELECT overridden_to FROM decision_log WHERE id = ?", (did,)).fetchone()[0] == "skip"
        )
        assert c.execute("SELECT dismissed_at FROM scan_results WHERE id = ?", (rid,)).fetchone()[0]
    assert [r["id"] for r in client.get("/discover").json()["groups"]["skip"]] == [rid]
    r = client.post(f"/discover/{rid}/restore")
    assert r.json()["group"] == "maybe"
    with connect(cfg.db_path) as c:
        row = c.execute("SELECT dismissed_at, restored_at FROM scan_results WHERE id = ?", (rid,)).fetchone()
        assert row["dismissed_at"] is None and row["restored_at"]
        assert (
            c.execute("SELECT overridden_to FROM decision_log WHERE id = ?", (did,)).fetchone()[0]
            == "restore"
        )
    assert client.post("/discover/999/skip").status_code == 404
    assert client.post("/discover/999/restore").status_code == 404


def test_filtered_reasons_and_restore(client, cfg, repo):
    assert client.get("/discover/filtered").json() == {"runId": None, "reasons": [], "rows": []}
    run = factories.scan_run(cfg.db_path)
    statuses = ["skipped_title", "skipped_title", "skipped_visa", "skipped_weird"]
    ids = [
        result(cfg, title=f"T{i}", group="filtered", co_status=s, scan_run_id=run)
        for i, s in enumerate(statuses)
    ]
    newer = factories.scan_run(cfg.db_path, started_at=iso(minutes=1))
    out = client.get("/discover/filtered").json()
    assert out["runId"] == newer and out["rows"] == []
    out = client.get("/discover/filtered", params={"runId": run}).json()
    assert out["reasons"][0] == {"status": "skipped_title", "label": "Senior / off-target title", "count": 2}
    assert {r["status"]: r["label"] for r in out["reasons"]}["skipped_visa"] == "Visa filter"
    assert len(out["rows"]) == 4
    assert client.post(f"/discover/{ids[0]}/restore").json()["group"] == "maybe"
    assert len(client.get("/discover/filtered", params={"runId": run}).json()["rows"]) == 3


def test_linkedin_alert_import(client, cfg, repo, fake_node):
    """Real ingest_new_history_rows: the fake linkedin-import run appends a row to scan-history.tsv."""
    from career_os.bridge.paths import RootPaths

    factories.job(cfg.db_path, title="Existing Role", company="Globex Labs")
    hist = RootPaths.for_cfg(cfg).scan_history
    cols = [
        "url",
        "first_seen",
        "portal",
        "title",
        "company",
        "status",
        "location",
        "fingerprint",
        "posted_at",
    ]
    row = [
        "https://example.com/jobs/alert-1",
        "2026-11-10",
        "linkedin",
        "Agentic AI Engineer",
        "Initech Labs",
        "added",
        "Remote, US",
        "fp1",
        "2026-11-10",
    ]
    tab, nl = chr(9), chr(10)
    tsv = tab.join(cols) + nl + tab.join(row) + nl
    hist.write_text(tsv, encoding="utf-8")
    fake_node["out"]["linkedin-import.mjs"] = json.dumps(
        {"added": 1, "already": 1, "found": 2, "message": "Added 1."}
    )
    r = client.post("/discover/linkedin-alert", json={"text": "alert text"})
    assert r.status_code == 200
    assert r.json() == {"added": 1, "already": 1, "found": 2, "message": "Added 1."}
    with connect(cfg.db_path) as c:
        rows = c.execute("SELECT portal, scan_run_id, url FROM scan_results").fetchall()
    assert [(x["portal"], x["scan_run_id"]) for x in rows] == [("linkedin", None)]
    got = client.get("/discover").json()["groups"]
    assert [x["sourceLabel"] for g in got.values() for x in g] == ["LinkedIn alert"]
    tracker = (cfg.data_dir / "career-ops-root" / "data" / "applications.md").read_text(encoding="utf-8")
    assert "Existing Role" in tracker
    assert [e["status"] for e in events(cfg, "linkedin_import")] == ["started", "ok"]

    fake_node["out"]["linkedin-import.mjs"] = json.dumps({"error": "No alert found.", "added": 0})
    e = client.post("/discover/linkedin-alert", json={"text": "junk"})
    assert e.status_code == 422 and e.json()["detail"] == "No alert found."
    assert client.post("/discover/linkedin-alert", json={"text": "x" * 200_001}).status_code == 422


def test_discover_scan_block_equals_scans_latest(client, cfg, repo):
    repo.update_settings({"scan.times": "07:00,13:00"})
    scan = client.get("/discover").json()["scan"]
    assert scan == client.get("/scans/latest").json()
    assert scan["nextAt"] is not None
