from datetime import UTC, datetime

import factories as f


def test_idle(client):
    body = client.get("/status").json()
    assert body["agent"] == {"state": "idle", "detail": None}
    assert body["spend"] == {"monthUsd": 0.0, "capUsd": 40.0}
    assert body["scan"] == {"lastAt": None, "nextAt": None, "running": False}
    assert body["nothingSent"] is True


def test_generating_job_is_building_with_company(client, cfg):
    f.job(cfg.db_path, company="Globex Labs", status="generating")
    f.job(cfg.db_path, company="Initech Example", status="screening")
    assert client.get("/status").json()["agent"] == {
        "state": "building",
        "detail": "Building resume · Globex Labs",
    }


def test_screening_job(client, cfg):
    f.job(cfg.db_path, status="screening")
    assert client.get("/status").json()["agent"] == {"state": "screening", "detail": None}


def test_spend_numbers(client, cfg):
    f.llm_call(cfg.db_path, cost=1.25, at=datetime.now(UTC).isoformat())
    spend = client.get("/status").json()["spend"]
    assert spend["monthUsd"] == 1.25 and spend["capUsd"] == 40.0


def test_tasks_tolerate_a_missing_table(client):
    assert client.get("/tasks").json() == {"tasks": []}
    assert client.get("/tasks/1").status_code == 404
