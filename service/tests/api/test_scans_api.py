"""POST /scans, GET /scans/latest and the scan block of /status (WP B4)."""

from career_os.db.connection import connect
from career_os.db.repos.scans import ScansRepo
from career_os.db.repos.tasks import TasksRepo


def test_post_scans_queues_a_task_and_records_the_request(client, cfg) -> None:
    r = client.post("/scans", json={"trigger": "manual"})
    assert r.status_code == 202
    body = r.json()
    assert body["kind"] == "scan" and body["status"] == "queued"
    row = TasksRepo(cfg).get(body["id"])
    assert row["requested_by"] == "user" and '"manual"' in row["args"]
    with connect(cfg.db_path) as c:
        ev = c.execute("SELECT status, task_id FROM pipeline_events WHERE source='scan' AND kind='requested'")
        assert [tuple(e) for e in ev.fetchall()] == [("ok", body["id"])]


def test_post_scans_without_a_body_is_manual(client) -> None:
    assert client.post("/scans").status_code == 202


def test_second_post_is_409_busy_with_the_running_task(client) -> None:
    first = client.post("/scans").json()
    r = client.post("/scans")
    assert r.status_code == 409
    body = r.json()
    assert body["code"] == "busy" and body["id"] == first["id"] and body["kind"] == "scan"
    assert body["detail"]


def test_a_running_retry_also_blocks_a_scan(client, cfg) -> None:
    tid = TasksRepo(cfg).enqueue("retry_all", {})
    r = client.post("/scans")
    assert r.status_code == 409 and r.json()["id"] == tid and r.json()["kind"] == "retry_all"


def test_latest_is_empty_before_any_run(client) -> None:
    body = client.get("/scans/latest").json()
    assert body["lastRun"] is None and body["running"] is False and body["taskId"] is None
    assert body["nextAt"] and body["companies"] == 0 and body["boards"] == 0


def test_latest_and_status_show_the_run_and_the_running_task(client, cfg) -> None:
    runs = ScansRepo(cfg)
    run_id = runs.create_run("schedule", None)
    runs.finish_run(run_id, "ok", scanned=2, found=10, filtered=7, duplicates=1, added=2, board_errors=0)
    with connect(cfg.db_path) as c:
        for n, prov in (("A Example", "greenhouse"), ("B Example", "lever"), ("C Example", "lever")):
            c.execute(
                "INSERT INTO companies (name, name_norm, careers_url, provider, created_at, updated_at)"
                " VALUES (?, ?, 'https://x.example.com', ?, 'n', 'n')",
                (n, n.lower(), prov),
            )
        c.commit()
    latest = client.get("/scans/latest").json()
    assert latest["lastRun"]["status"] == "ok" and latest["lastRun"]["trigger"] == "schedule"
    assert latest["lastRun"]["added"] == 2 and latest["lastRun"]["costUsd"] == 0
    assert (latest["companies"], latest["boards"], latest["running"]) == (3, 2, False)
    status = client.get("/status").json()["scan"]
    assert status["lastAt"] == latest["lastRun"]["finishedAt"] and status["running"] is False

    tid = client.post("/scans").json()["id"]
    assert client.get("/scans/latest").json()["taskId"] == tid
    assert client.get("/status").json()["scan"]["running"] is True
