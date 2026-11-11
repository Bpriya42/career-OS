"""Board health statuses and retry requests (TP §4.6; WP B5)."""

import json

import factories

from career_os.bridge.paths import RootPaths
from career_os.db.repos.companies import CompaniesRepo


def _events(repo, kind: str) -> list:
    with CompaniesRepo(repo).ro() as conn:
        return conn.execute(
            "SELECT * FROM pipeline_events WHERE source='board_health' AND kind=?", (kind,)
        ).fetchall()


def _failing(cfg, name, reason, **extra) -> int:
    return factories.company(
        cfg.db_path,
        name=name,
        name_norm=name.lower(),
        health="failing",
        health_reason=reason,
        failing_since="2026-11-01T00:00:00Z",
        **extra,
    )


def test_health_statuses(client, cfg, repo) -> None:
    a = _failing(cfg, "Acme Example", "HTTP 500")
    _failing(cfg, "Beta Example", "HTTP 404 Not Found")
    _failing(cfg, "Gamma Example", "HTTP 404 Not Found")
    factories.company(cfg.db_path, name="Delta Example", name_norm="delta example", health="ok")
    factories.company(cfg.db_path, name="Off Example", name_norm="off example", health="ok", enabled=0)
    paths = RootPaths.for_cfg(cfg)
    paths.portal_health.write_text(
        "timestamp\tcompany\tstatus\n"
        "2026-10-01T00:00:00Z\tBeta Example\treachable\n"
        "2026-11-01T00:00:00Z\tBeta Example\tfailing\n"
        "2026-11-01T00:00:00Z\tGamma Example\tfailing\n",
        encoding="utf-8",
    )
    t = factories.task(cfg.db_path, kind="retry_board", status="running", args=json.dumps({"companyId": a}))
    out = client.get("/boards/health").json()
    by = {r["name"]: r for r in out["failing"]}
    assert by["Acme Example"]["status"] == "retrying" and by["Acme Example"]["taskId"] == t
    assert by["Beta Example"]["status"] == "moved" and by["Beta Example"]["taskId"] is None
    assert by["Gamma Example"]["status"] == "not_responding"  # never worked: a 404 is not a move
    assert by["Beta Example"]["reason"] == "HTTP 404 Not Found" and by["Beta Example"]["since"]
    assert out["working"] == 1 and len(out["failing"]) == 3


def test_retry_requests_record_events(client, cfg, repo) -> None:
    cid = _failing(cfg, "Acme Example", "HTTP 500")
    r = client.post(f"/boards/{cid}/retry")
    assert r.status_code == 202 and r.json()["kind"] == "retry_board" and r.json()["status"] == "queued"
    ev = _events(repo, "retry")
    assert len(ev) == 1 and ev[0]["subject_id"] == cid and ev[0]["task_id"] == r.json()["id"]
    again = client.post(f"/boards/{cid}/retry")
    assert again.status_code == 409 and again.json()["code"] == "busy"
    assert client.post("/boards/999/retry").status_code == 404
    assert client.get("/boards/health").json()["failing"][0]["status"] == "retrying"


def test_retry_all_and_busy(client, cfg, repo) -> None:
    _failing(cfg, "Acme Example", "HTTP 500")
    r = client.post("/boards/retry-all")
    assert r.status_code == 202 and r.json()["kind"] == "retry_all"
    assert len(_events(repo, "retry_all")) == 1
    assert client.post("/boards/retry-all").status_code == 409


def test_retry_blocked_while_scan_runs(client, cfg) -> None:
    cid = _failing(cfg, "Acme Example", "HTTP 500")
    factories.task(cfg.db_path, kind="scan", status="running")
    assert client.post(f"/boards/{cid}/retry").status_code == 409
    assert client.post("/boards/retry-all").status_code == 409
