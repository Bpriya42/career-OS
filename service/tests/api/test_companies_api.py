"""Companies CRUD, counts, discover task, bulk (TP §4.6; WP B5). The runner is faked with captured output."""

from datetime import UTC, datetime

import factories
import pytest
from conftest import FIXTURES

from career_os.bridge import runner
from career_os.db.repos.companies import CompaniesRepo
from career_os.worker.tasks import run_one

BRIDGE = FIXTURES / "bridge"


@pytest.fixture
def fake_runner(monkeypatch):
    """runner.run returns the captured stdout for the script; records the calls."""
    calls: list[tuple[str, list[str]]] = []

    def fake(cfg, src, key, args, **kw):
        calls.append((key, list(args)))
        return runner.BridgeResult(key, args, 0, (BRIDGE / "discover-ats.json").read_text("utf-8"), "", 1)

    monkeypatch.setattr(runner, "run", fake)
    monkeypatch.setattr("career_os.api.companies.benv.node_path", lambda: "node")
    return calls


def test_crud_and_duplicate(client) -> None:
    r = client.post("/companies", json={"name": "Acme Example", "careersUrl": "https://example.com/acme"})
    assert r.status_code == 201
    row = r.json()
    assert row["tier"] == "B" and row["health"] == "unknown" and row["source"] == "manual"
    assert row["openRoles"] == 0 and row["peopleCount"] == 0 and row["enabled"] is True
    dup = client.post("/companies", json={"name": "  ACME  example "})
    assert dup.status_code == 409 and dup.json()["code"] == "duplicate"
    other = client.post("/companies", json={"name": "Beta Example", "tier": "A"}).json()
    names = [c["name"] for c in client.get("/companies").json()["companies"]]
    assert names == ["Beta Example", "Acme Example"]  # tier A first
    p = client.patch(
        f"/companies/{row['id']}", json={"tier": "C", "enabled": False, "provider": "lever"}
    ).json()
    assert p["tier"] == "C" and p["enabled"] is False and p["provider"] == "lever"
    clash = client.patch(f"/companies/{row['id']}", json={"name": "beta example"})
    assert clash.status_code == 409
    renamed = client.patch(f"/companies/{row['id']}", json={"name": "Acme Labs", "apiUrl": None}).json()
    assert renamed["name"] == "Acme Labs"
    assert client.patch("/companies/999", json={"tier": "A"}).status_code == 404
    assert client.delete(f"/companies/{other['id']}").status_code == 204
    assert client.delete(f"/companies/{other['id']}").status_code == 404
    assert client.post("/companies", json={"name": "   "}).status_code == 422


def test_counts(client, cfg, repo) -> None:
    cid = factories.company(cfg.db_path, name="Acme Example", name_norm="acme example")
    recent = datetime.now(UTC).isoformat()  # openRoles counts 30 days back from the real clock
    factories.scan_result(cfg.db_path, title="A", company="Acme Example", company_id=cid, created_at=recent)
    factories.scan_result(
        cfg.db_path,
        title="B",
        company="Acme Example",
        company_id=cid,
        created_at=recent,  # recent, so only the dismissal excludes it
        dismissed_at=recent,
    )
    factories.scan_result(
        cfg.db_path, title="C", company="Acme Example", company_id=cid, created_at="2020-01-01"
    )
    factories.job(cfg.db_path, company="Acme Example", title="J1")
    factories.job(cfg.db_path, company="Acme Example", title="J2", column_key="removed")
    with CompaniesRepo(repo).tx() as conn:
        for n in ("Jo Example", "Al Example"):
            conn.execute(
                "INSERT INTO contacts (name, company, created_at, updated_at)"
                " VALUES (?, 'ACME, Example', 'x', 'x')",
                (n,),
            )
    row = client.get("/companies").json()["companies"][0]
    assert row["openRoles"] == 2  # one live scan result + one open job
    assert row["peopleCount"] == 2


def test_discover_task_maps_captured_output(client, cfg, repo, rules, fake_runner) -> None:
    names = ["Anthropic", "Stripe", "Plaid", "Zzzz Nonexistent Co"]
    r = client.post("/companies/discover", json={"names": names})
    assert r.status_code == 202 and r.json()["kind"] == "discover_ats"
    assert run_one(cfg, rules, repo)
    task = client.get(f"/tasks/{r.json()['id']}").json()
    assert task["status"] == "succeeded"
    res = task["result"]
    assert res["resolved"][0] == {
        "name": "Anthropic",
        "provider": "greenhouse",
        "careersUrl": "https://job-boards.greenhouse.io/anthropic",
        "apiUrl": "https://boards-api.greenhouse.io/v1/boards/anthropic/jobs",
        "openRoles": 675,
    }
    plaid = next(b for b in res["resolved"] if b["name"] == "Plaid")
    assert plaid["apiUrl"] is None and plaid["provider"] == "ashby"
    assert res["unresolved"][0]["name"] == "Zzzz Nonexistent Co" and res["unresolved"][0]["reason"]
    key, args = fake_runner[0]
    assert key == "discover_ats" and args[0] == "--in" and "--write" not in args


def test_discover_validation_and_missing_node(client, monkeypatch) -> None:
    assert client.post("/companies/discover", json={"names": []}).status_code == 422
    assert client.post("/companies/discover", json={"names": ["x"] * 101}).status_code == 422
    assert client.post("/companies/discover", json={"names": [" ", ""]}).status_code == 422
    from career_os.bridge.env import BridgeUnavailable

    def boom():
        raise BridgeUnavailable("Node.js 22 or newer is not installed or not on PATH.")

    monkeypatch.setattr("career_os.api.companies.benv.node_path", boom)
    r = client.post("/companies/discover", json={"names": ["Acme Example"]})
    assert r.status_code == 503 and r.json()["code"] == "dependency_missing"


def test_bulk_skips_duplicates(client) -> None:
    client.post("/companies", json={"name": "Acme Example"})
    body = {
        "entries": [
            {"name": "acme example"},
            {"name": "Plaid", "careersUrl": "https://jobs.ashbyhq.com/plaid", "provider": "ashby"},
            {"name": "Plaid"},
            {"name": "Ramp", "tier": "A"},
            {"name": " "},
        ]
    }
    out = client.post("/companies/bulk", json=body).json()
    assert [(c["name"], c["tier"], c["source"]) for c in out["added"]] == [
        ("Plaid", "B", "discovered"),
        ("Ramp", "A", "discovered"),
    ]
    assert [s["name"] for s in out["skipped"]] == ["acme example", "Plaid", ""]
    assert client.post("/companies/bulk", json={"entries": []}).status_code == 422
