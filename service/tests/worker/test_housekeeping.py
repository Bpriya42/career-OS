import json

from career_os.db.connection import connect
from career_os.worker import housekeeping


def test_run_daily_emits_span_and_calls_purge(cfg, repo, monkeypatch) -> None:
    seen = {}

    def fake_purge(data_dir, src, settings, now=None):
        seen["data_dir"] = data_dir
        return {"payloads": 2, "logs": 1, "events": 3, "capped": 0}

    monkeypatch.setattr(housekeeping.retention, "purge", fake_purge)
    counts = housekeeping.run_daily(cfg, repo)
    assert counts["events"] == 3 and seen["data_dir"] == cfg.data_dir
    with connect(repo.db_path) as conn:
        rows = conn.execute(
            "SELECT status, detail FROM pipeline_events WHERE source = 'housekeeping' AND kind = 'daily'"
            " ORDER BY id"
        ).fetchall()
    assert [r["status"] for r in rows] == ["started", "ok"]
    assert json.loads(rows[1]["detail"]) == {"payloads": 2, "logs": 1, "events": 3, "capped": 0}


def test_run_daily_real_purge_on_empty_data(cfg, repo) -> None:
    assert set(housekeeping.run_daily(cfg, repo)) == {"payloads", "logs", "events", "capped"}
