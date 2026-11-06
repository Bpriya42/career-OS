"""Migrations and the repository (plan §8, §19): a stage event on every move, history kept on reopen."""

import sqlite3
from importlib.resources import files

import pytest

from career_os.db.connection import connect
from career_os.db.migrate import migrate
from career_os.db.repo import ConcurrentChange, Repo
from career_os.domain.board import derive_rejection_outcome
from career_os.domain.models import JobDraft, JobPatch

AT = "2026-10-29T14:02:11+00:00"


def draft(**kw) -> JobDraft:
    base = {
        "title": "Machine Learning Engineer, New Grad",
        "company": "Acme Robotics",
        "source": "greenhouse",
    }
    return JobDraft.model_validate(base | kw)


def test_migrations_on_an_empty_file_are_idempotent(cfg) -> None:
    migrate(cfg.db_path)
    migrate(cfg.db_path)
    with connect(cfg.db_path) as conn:
        names = [r["name"] for r in conn.execute("SELECT name FROM schema_migrations")]
        mode = conn.execute("PRAGMA journal_mode").fetchone()[0]
        tables = {r["name"] for r in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    assert names[:4] == [
        "001_init.sql",
        "002_scoring_v2.sql",
        "003_title_review.sql",
        "004_regenerate_request.sql",
    ]
    assert names == sorted(names)  # each file applied exactly once, in order
    assert mode == "wal"
    assert {"jobs", "stage_events", "contacts", "job_contacts", "pipeline_runs", "settings"} <= tables


def test_scoring_v2_migration_moves_old_default_cutoffs_only(cfg) -> None:
    """A database saved before v2 keeps a user-chosen cutoff and moves the old defaults to 75 / 55."""
    cfg.db_path.parent.mkdir(parents=True, exist_ok=True)
    init = files("career_os.db.migrations").joinpath("001_init.sql").read_text(encoding="utf-8")
    with connect(cfg.db_path) as conn:
        conn.executescript(init)
        conn.execute(
            "CREATE TABLE IF NOT EXISTS schema_migrations"
            " (id INTEGER PRIMARY KEY, name TEXT NOT NULL, applied_at TEXT NOT NULL)"
        )
        conn.execute("INSERT INTO schema_migrations (name, applied_at) VALUES ('001_init.sql', 'x')")
        conn.execute("INSERT INTO settings VALUES ('fit.passCutoff', '60'), ('fit.reviewBandFloor', '45')")
        conn.commit()
    migrate(cfg.db_path)
    with connect(cfg.db_path) as conn:
        values = dict(conn.execute("SELECT key, value FROM settings").fetchall())
        cols = {r["name"] for r in conn.execute("PRAGMA table_info(jobs)")}
    assert values == {"fit.passCutoff": "75", "fit.reviewBandFloor": "45"}
    assert "fit_high" in cols


def test_insert_writes_the_first_stage_event(repo: Repo) -> None:
    job_id = repo.insert_job(draft(url="https://boards.greenhouse.io/acme/jobs/1?gh_src=x"), AT)
    job = repo.get_job_model(job_id)
    assert job.column == "queue" and job.processingStatus == "awaiting_screening"
    assert job.url == "https://boards.greenhouse.io/acme/jobs/1?gh_src=x"
    assert repo.get_job(job_id)["url_norm"] == "boards.greenhouse.io/acme/jobs/1"
    [ev] = repo.stage_events(job_id)
    assert (ev.fromColumn, ev.toColumn, ev.actor, ev.reason) == (None, "queue", "user", "captured")


def _walk(repo: Repo, job_id: int, *cols: str) -> None:
    for src, dst in zip(cols, cols[1:], strict=False):
        outcome = derive_rejection_outcome(src) if dst == "rejected" else None
        repo.move_job(job_id, src, dst, actor="user", rejection_outcome=outcome, note=None, at=AT)


def test_every_move_writes_a_stage_event(repo: Repo) -> None:
    job_id = repo.insert_job(draft(), AT)
    with connect(repo.db_path) as conn:
        conn.execute("UPDATE jobs SET column_key = 'to_apply' WHERE id = ?", (job_id,))
    _walk(repo, job_id, "to_apply", "applied", "screening", "interview")
    assert [e.toColumn for e in repo.stage_events(job_id)] == ["queue", "applied", "screening", "interview"]


def test_golden_8_reopened_rejection_keeps_both_events(repo: Repo) -> None:
    job_id = repo.insert_job(draft(), AT)
    with connect(repo.db_path) as conn:
        conn.execute("UPDATE jobs SET column_key = 'applied' WHERE id = ?", (job_id,))
    _walk(repo, job_id, "applied", "rejected")
    job = repo.get_job_model(job_id)
    assert (job.rejectionOutcome, job.rejectedFrom) == ("rejected_direct", "applied")

    _walk(repo, job_id, "rejected", "screening")
    job = repo.get_job_model(job_id)
    assert (job.column, job.rejectionOutcome, job.rejectedFrom) == ("screening", None, None)

    _walk(repo, job_id, "screening", "interview", "rejected")
    outcomes = [e.rejectionOutcome for e in repo.stage_events(job_id) if e.toColumn == "rejected"]
    assert outcomes == ["rejected_direct", "rejected_after_interview"]


def test_move_from_a_stale_column_is_refused(repo: Repo) -> None:
    job_id = repo.insert_job(draft(), AT)
    with pytest.raises(ConcurrentChange):
        repo.move_job(job_id, "applied", "screening", actor="user", rejection_outcome=None, note=None, at=AT)


def test_restore_from_removed_requeues_screening(repo: Repo) -> None:
    job_id = repo.insert_job(draft(), AT)
    repo.move_job(
        job_id, "queue", "removed", actor="user", rejection_outcome=None, note=None, at=AT, reason="manual"
    )
    assert repo.get_job_model(job_id).removalReason == "manual"
    repo.move_job(job_id, "removed", "queue", actor="user", rejection_outcome=None, note=None, at=AT)
    job = repo.get_job_model(job_id)
    assert (job.column, job.processingStatus) == ("queue", "awaiting_screening")
    assert [e.reason for e in repo.stage_events(job_id)] == ["captured", "manual", None]


def test_editing_the_jd_in_queue_requeues_screening(repo: Repo) -> None:
    job_id = repo.insert_job(draft(), AT)
    repo.set_status(job_id, "needs_review", "borderline 55")
    repo.update_job_fields(job_id, JobPatch(notes="from a friend"), AT)
    assert repo.get_job_model(job_id).processingStatus == "needs_review"
    repo.update_job_fields(job_id, JobPatch(jdText="Build robot perception models."), AT)
    job = repo.get_job_model(job_id)
    assert (job.processingStatus, job.statusDetail, job.notes) == (
        "awaiting_screening",
        None,
        "from a friend",
    )


def test_dup_key_follows_edits(repo: Repo) -> None:
    job_id = repo.insert_job(draft(location="Remote"), AT)
    repo.update_job_fields(job_id, JobPatch(location="Boston, MA"), AT)
    assert repo.get_job(job_id)["dup_key"] == "acme robotics|machine learning engineer new grad|boston ma"


def test_close_and_same_company_count(repo: Repo) -> None:
    a = repo.insert_job(draft(), AT)
    repo.insert_job(draft(title="Robotics Software Engineer"), AT)
    repo.insert_job(draft(company="Globex Labs"), AT)
    assert repo.get_job_model(a).sameCompanyCount == 1
    with connect(repo.db_path) as conn:
        conn.execute("UPDATE jobs SET column_key = 'interview' WHERE id = ?", (a,))
    repo.close_job(a, "interview", "accepted", "signed", AT)
    job = repo.get_job_model(a)
    assert (job.column, job.closedOutcome, job.processingStatus) == ("interview", "accepted", "none")
    assert repo.stage_events(a)[-1].closedOutcome == "accepted"
    with pytest.raises(ConcurrentChange):
        repo.close_job(a, "interview", "withdrew", None, AT)


def test_orphaned_runs_fail_on_start(repo: Repo) -> None:
    job_id = repo.insert_job(draft(), AT)
    repo.set_status(job_id, "screening")
    with connect(repo.db_path) as conn:
        conn.execute(
            "INSERT INTO pipeline_runs (job_id, kind, status, started_at)"
            " VALUES (?, 'screening', 'running', ?)",
            (job_id, AT),
        )
    repo.fail_orphaned_runs()
    job = repo.get_job_model(job_id)
    assert (job.processingStatus, job.statusDetail) == ("screening_failed", "service restarted")
    assert repo.job_runs(job_id)[0].status == "failed"


def test_legacy_llm_call_has_prompt_id(repo: Repo) -> None:
    from career_os.llm.providers.base import Usage

    repo.insert_llm_call(None, "anthropic", "m", "screening", Usage(1, 2), 0.01, "end_turn", AT)
    with connect(repo.db_path) as conn:
        row = conn.execute("SELECT prompt_id, prompt_version FROM llm_calls").fetchone()
    assert (row["prompt_id"], row["prompt_version"]) == ("screening", "legacy")


def test_check_constraints_hold(repo: Repo) -> None:
    job_id = repo.insert_job(draft(), AT)
    with pytest.raises(sqlite3.IntegrityError), connect(repo.db_path) as conn:
        conn.execute("UPDATE jobs SET column_key = 'nonsense' WHERE id = ?", (job_id,))
