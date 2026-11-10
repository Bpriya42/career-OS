"""Daily liveness re-check of saved jobs (WP B4)."""

from datetime import UTC, datetime, timedelta

import factories as f

from career_os.bridge import readers, scripts
from career_os.db.connection import connect
from career_os.worker import housekeeping
from career_os.worker.task_handlers import liveness


def line(url, result) -> readers.LivenessLine:
    return readers.LivenessLine(url=url, result=result, via_api=False, reason="")


def days_ago(n: int) -> str:
    return (datetime.now(UTC) - timedelta(days=n)).isoformat()


def detail(cfg, job_id):
    with connect(cfg.db_path) as c:
        return c.execute("SELECT status_detail, column_key FROM jobs WHERE id = ?", (job_id,)).fetchone()


def events(cfg):
    with connect(cfg.db_path) as c:
        return [
            (r["status"], r["detail"])
            for r in c.execute(
                "SELECT status, detail FROM pipeline_events WHERE source='housekeeping' AND kind='liveness'"
            )
        ]


def test_expired_saved_jobs_are_marked_closed(cfg, repo, monkeypatch) -> None:
    gone = f.job(cfg.db_path, url="https://jobs.example.com/a", posted_at=days_ago(5), column="queue")
    alive = f.job(cfg.db_path, url="https://jobs.example.com/b", posted_at=days_ago(5), column="to_apply")
    asked = {}

    def fake(paths, urls, *, cfg, src, task_id=None):
        asked["urls"] = urls
        return [line("https://jobs.example.com/a", "expired"), line("https://jobs.example.com/b", "active")]

    monkeypatch.setattr(scripts, "check_liveness", fake)
    assert liveness.run(cfg, repo) == {"checked": 2, "closed": 1}
    assert (
        detail(cfg, gone)["status_detail"] == "Posting closed" and detail(cfg, gone)["column_key"] == "queue"
    )
    assert detail(cfg, alive)["status_detail"] is None
    assert sorted(asked["urls"]) == ["https://jobs.example.com/a", "https://jobs.example.com/b"]
    ((status, d),) = [(s, __import__("json").loads(x)) for s, x in events(cfg)[-1:]]
    assert status == "ok" and d == {"checked": 2, "closed": 1}


def test_only_recent_saved_jobs_with_a_url_in_queue_or_to_apply_are_checked(cfg, repo, monkeypatch) -> None:
    f.job(cfg.db_path, url="https://jobs.example.com/old", posted_at=days_ago(45))
    f.job(cfg.db_path, url="https://jobs.example.com/applied", posted_at=days_ago(2), column="applied")
    f.job(cfg.db_path, url="", posted_at=days_ago(2))
    f.job(cfg.db_path, url="https://jobs.example.com/undated", posted_at=None)
    monkeypatch.setattr(scripts, "check_liveness", lambda *a, **k: (_ for _ in ()).throw(AssertionError))
    assert liveness.run(cfg, repo) == {"checked": 0, "closed": 0}
    assert events(cfg) == []


def test_housekeeping_runs_the_recheck_and_survives_its_failure(cfg, repo, monkeypatch) -> None:
    f.job(cfg.db_path, url="https://jobs.example.com/a", posted_at=days_ago(1))

    def boom(*a, **k):
        raise RuntimeError("node missing")

    monkeypatch.setattr(scripts, "check_liveness", boom)
    counts = housekeeping.run_daily(cfg, repo)
    assert isinstance(counts, dict)
    assert events(cfg)[-1][0] == "failed"
    with connect(cfg.db_path) as c:
        assert (
            c.execute(
                "SELECT status FROM pipeline_events WHERE source='housekeeping' AND kind='daily'"
                " ORDER BY id DESC"
            ).fetchone()[0]
            == "ok"
        )
