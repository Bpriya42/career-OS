"""Company suggestions: refresh, add, dismiss (TP §4.6; WP B5). Output captured from the real scripts."""

import pytest
from conftest import FIXTURES

from career_os.bridge import runner
from career_os.bridge.paths import RootPaths
from career_os.worker.tasks import run_one

BRIDGE = FIXTURES / "bridge"
FILES = {"discover_new": "discover-new.json", "company_funded": "company-funded.json"}


@pytest.fixture
def fake_runner(monkeypatch):
    calls = []

    def fake(cfg, src, key, args, **kw):
        calls.append((key, list(args)))
        return runner.BridgeResult(key, args, 0, (BRIDGE / FILES[key]).read_text("utf-8"), "", 1)

    monkeypatch.setattr(runner, "run", fake)
    return calls


def _refresh(client, cfg, repo, rules) -> None:
    RootPaths.for_cfg(cfg).scan_history.write_text("url\tfirst_seen\n", encoding="utf-8")
    r = client.post("/company-suggestions/refresh")
    assert r.status_code == 202 and r.json()["kind"] == "company_funded"
    assert run_one(cfg, rules, repo) and run_one(cfg, rules, repo)
    assert not run_one(cfg, rules, repo)


def test_refresh_upserts_and_lists(client, cfg, repo, rules, fake_runner) -> None:
    _refresh(client, cfg, repo, rules)
    assert [k for k, _ in fake_runner] == ["discover_new", "company_funded"]
    out = client.get("/company-suggestions").json()
    seen, funded = out["seen"], out["funded"]
    assert [s["name"] for s in seen] == ["Northwind Example"]
    assert seen[0]["kind"] == "seen" and seen[0]["detail"]["rows"] == 3 and seen[0]["firstSeenAt"]
    assert {f["name"] for f in funded} == {"Cox Enterprises", "Loews Corporation", "Harbinger"}
    harbinger = next(f for f in funded if f["name"] == "Harbinger")
    assert harbinger["detail"]["amount"] == "$240M" and harbinger["detail"]["date"] == "2026-11-05"
    assert harbinger["detail"]["sourceUrl"].startswith("https://")
    _refresh(client, cfg, repo, rules)  # refreshing again does not duplicate
    assert len(client.get("/company-suggestions").json()["funded"]) == 3


def test_refresh_busy(client) -> None:
    assert client.post("/company-suggestions/refresh").status_code == 202
    r = client.post("/company-suggestions/refresh")
    assert r.status_code == 409 and r.json()["code"] == "busy"


def test_discover_new_without_scan_history_is_not_a_failure(client, cfg, repo, rules, fake_runner) -> None:
    client.post("/company-suggestions/refresh")
    run_one(cfg, rules, repo)
    t = client.get("/tasks", params={"kind": "discover_new"}).json()["tasks"][0]
    assert t["status"] == "succeeded" and "scan" in t["result"]["note"]
    assert all(k != "discover_new" for k, _ in fake_runner)


def test_add_and_dismiss(client, cfg, repo, rules, fake_runner) -> None:
    _refresh(client, cfg, repo, rules)
    out = client.get("/company-suggestions").json()
    seen_id = out["seen"][0]["id"]
    cox = next(f for f in out["funded"] if f["name"] == "Cox Enterprises")
    row = client.post(f"/company-suggestions/{seen_id}/add", json={"tier": "A"}).json()
    assert row["name"] == "Northwind Example" and row["tier"] == "A" and row["source"] == "suggested"
    funded_row = client.post(f"/company-suggestions/{cox['id']}/add").json()
    assert funded_row["tier"] == "B" and funded_row["source"] == "funded"
    loews = next(f for f in out["funded"] if f["name"] == "Loews Corporation")
    assert client.post(f"/company-suggestions/{loews['id']}/dismiss").status_code == 204
    left = client.get("/company-suggestions").json()
    assert [f["name"] for f in left["funded"]] == ["Harbinger"] and left["seen"] == []
    _refresh(client, cfg, repo, rules)  # added or dismissed suggestions do not come back
    assert [f["name"] for f in client.get("/company-suggestions").json()["funded"]] == ["Harbinger"]
    assert client.post("/company-suggestions/999/add").status_code == 404
    assert client.post("/company-suggestions/999/dismiss").status_code == 404
