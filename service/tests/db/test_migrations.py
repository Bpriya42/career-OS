"""Migration runner: backup, foreign-keys-off rebuild mode, 006-008 (TP 3.2, 3.4)."""

import sqlite3
from importlib.resources import files
from pathlib import Path

import pytest
from factories import NOW, artifact, job, llm_call, stage_event

from career_os.db import migrate as migrate_mod
from career_os.db.connection import connect, transaction
from career_os.db.dump_schema import dump
from career_os.db.migrate import migrate

OLD = ["001_init.sql", "002_scoring_v2.sql", "003_title_review.sql", "004_regenerate_request.sql"]
SNAPSHOT = Path(__file__).with_name("schema.snapshot.sql")

DEFAULT_SETTINGS = {
    "fit.passCutoff": "75",
    "fit.reviewBandFloor": "55",
    "resume.sendThreshold": "85",
    "spend.monthlyCapUsd": "40",
    "provider.screening": "anthropic",
    "provider.generation": "openai",
    "model.screening": "gpt-6-luna",
    "model.generation": "gpt-6.1-sol",
    "effort.screening": "low",
    "effort.generation": "high",
    "verdict.freshPostingHours": "72",
}


def make_v4(db: Path) -> None:
    """A database as it stands today: only the four original migrations applied."""
    pkg = files("career_os.db.migrations")
    with connect(db) as c:
        for name in OLD:
            for stmt in filter(str.strip, pkg.joinpath(name).read_text(encoding="utf-8").split(";")):
                c.execute(stmt)
            c.execute("INSERT INTO schema_migrations (name, applied_at) VALUES (?, ?)", (name, NOW))


def rows(db: Path, sql: str) -> list[dict]:
    with connect(db) as c:
        return [dict(r) for r in c.execute(sql)]


def names(db: Path) -> list[str]:
    return [r["name"] for r in rows(db, "SELECT name FROM schema_migrations ORDER BY id")]


def test_fresh_database_matches_snapshot(tmp_path: Path) -> None:
    db = tmp_path / "s.sqlite"
    migrate(db)
    assert dump(db) == SNAPSHOT.read_text(encoding="utf-8")


def test_upgrade_from_004_keeps_rows(tmp_path: Path) -> None:
    db = tmp_path / "career-os.sqlite"
    make_v4(db)
    j_queue = job(
        db, column="queue", title="A", notes="n1", fit_total=81, regenerate_request="all", stem="s1"
    )
    j_removed = job(
        db,
        column="removed",
        title="B",
        status="none",
        removal_reason="manual",
        removal_detail="no",
        gate_results='{"x":1}',
        jd_text="jd body",
    )
    j_closed = job(
        db,
        column="applied",
        title="C",
        status="ready",
        closed_outcome="withdrew",
        closed_at=NOW,
        rejection_outcome="rejected_direct",
        rejected_from="applied",
        fit_high=90,
        title_review_approved=1,
        salary_min=100,
        salary_max=200,
        posted_at=NOW,
    )
    stage_event(db, j_queue, None, "queue", actor="system")
    stage_event(db, j_closed, "queue", "applied", note="hello")
    with connect(db) as c, transaction(c):
        for i, st in enumerate(("not_contacted", "messaged", "replied", "referral_committed")):
            c.execute(
                "INSERT INTO contacts (name, status, created_at, updated_at) VALUES (?, ?, ?, ?)",
                (f"Contact {i}", st, NOW, NOW),
            )
        c.execute("INSERT INTO job_contacts (job_id, contact_id) VALUES (?, 1)", (j_queue,))
        c.executemany("INSERT INTO settings (key, value) VALUES (?, ?)", list(DEFAULT_SETTINGS.items()))
    llm_call(db)
    artifact(db, j_queue)
    before_jobs = rows(db, "SELECT * FROM jobs ORDER BY id")
    counts = {
        t: len(rows(db, f"SELECT * FROM {t}"))
        for t in ("jobs", "stage_events", "contacts", "llm_calls", "artifacts")
    }
    before_contacts = rows(db, "SELECT * FROM contacts ORDER BY id")

    migrate(db)

    after_jobs = rows(db, "SELECT * FROM jobs ORDER BY id")
    assert len(after_jobs) == len(before_jobs) == 3
    for old, new in zip(before_jobs, after_jobs, strict=True):
        assert {k: new[k] for k in old} == old  # every pre-existing column is unchanged
        assert new["offer_outcome"] is None and new["offer_decided_at"] is None
        assert new["import_key"] is None and new["import_status"] is None
    assert [r["id"] for r in after_jobs] == [j_queue, j_removed, j_closed]
    for t, n in counts.items():
        assert len(rows(db, f"SELECT * FROM {t}")) == n, t
    mapped = ["ready", "note_sent", "replied", "referred"]  # TP 3.5: old four statuses -> PPL-3 statuses
    after_contacts = rows(db, "SELECT * FROM contacts ORDER BY id")
    assert len(after_contacts) == 4
    for old, new, status in zip(before_contacts, after_contacts, mapped, strict=True):
        assert {k: new[k] for k in old if k != "status"} == {k: v for k, v in old.items() if k != "status"}
        assert (new["status"], new["source"], new["in_connections"]) == (status, "manual", 0)
    assert rows(db, "SELECT job_id, contact_id FROM job_contacts") == [{"job_id": j_queue, "contact_id": 1}]
    assert rows(db, "PRAGMA foreign_key_check") == []
    assert names(db) == OLD + [
        "005_obs_core.sql",
        "006_settings_groups.sql",
        "007_jobs_offer.sql",
        "008_truth_and_twin.sql",
        "009_discover.sql",
        "010_campaigns_contacts.sql",
        "011_people.sql",
    ]
    # the rebuilt table keeps its indexes and the unique stem
    idx = {
        r["name"]
        for r in rows(db, "SELECT name FROM sqlite_master WHERE type = 'index' AND tbl_name = 'jobs'")
    }
    assert {"jobs_column", "jobs_status", "jobs_url_norm", "jobs_dup_key", "jobs_import_key"} <= idx
    # children still cascade from the new jobs table
    with connect(db) as c, transaction(c):
        c.execute("DELETE FROM jobs WHERE id = ?", (j_queue,))
    assert rows(db, f"SELECT * FROM stage_events WHERE job_id = {j_queue}") == []
    assert rows(db, f"SELECT * FROM artifacts WHERE job_id = {j_queue}") == []


def test_settings_groups_moved(tmp_path: Path) -> None:
    db = tmp_path / "career-os.sqlite"
    make_v4(db)
    with connect(db) as c, transaction(c):
        c.executemany("INSERT INTO settings (key, value) VALUES (?, ?)", list(DEFAULT_SETTINGS.items()))
    migrate(db)
    s = {r["key"]: r["value"] for r in rows(db, "SELECT key, value FROM settings")}
    assert not [k for k in s if k.endswith(".generation")]
    for g in ("research", "kit", "resume", "audit"):
        assert s[f"model.{g}"] == "gpt-6.1-sol"
        assert s[f"provider.{g}"] == "openai"
        assert s[f"effort.{g}"] == "high"
    assert s["model.resume"] == "gpt-6.1-sol"
    assert s["model.outreach"] == s["model.screening"] == "gpt-6-luna"
    assert s["provider.outreach"] == "anthropic" and s["effort.outreach"] == "low"
    assert s["model.screening"] == "gpt-6-luna"  # screening itself is untouched
    assert s["fit.passCutoff"] == "75"


def test_offer_column_allowed(tmp_path: Path) -> None:
    old = tmp_path / "old.sqlite"
    make_v4(old)
    with pytest.raises(sqlite3.IntegrityError):
        job(old, column="offer")
    db = tmp_path / "new.sqlite"
    migrate(db)
    jid = job(db, column="offer")
    assert rows(db, f"SELECT column_key FROM jobs WHERE id = {jid}") == [{"column_key": "offer"}]
    with pytest.raises(sqlite3.IntegrityError):
        job(db, column="nonsense")


def test_import_key_is_unique_when_set(tmp_path: Path) -> None:
    db = tmp_path / "s.sqlite"
    migrate(db)
    job(db, import_key="20261103_Example_Engineer", source="twin_import")
    job(db, import_key=None)
    job(db, import_key=None, title="Other")
    with pytest.raises(sqlite3.IntegrityError):
        job(db, import_key="20261103_Example_Engineer", title="Dup")


def test_backup_written_once(tmp_path: Path) -> None:
    db = tmp_path / "career-os.sqlite"
    make_v4(db)
    job(db)
    migrate(db)
    backups = list((tmp_path / "backups").glob("*.sqlite"))
    assert len(backups) == 1
    assert backups[0].name.endswith("-before-005_obs_core.sqlite")
    # the backup is the pre-upgrade database
    with sqlite3.connect(backups[0]) as c:
        assert c.execute("SELECT count(*) FROM schema_migrations").fetchone()[0] == 4
        assert c.execute("SELECT count(*) FROM jobs").fetchone()[0] == 1
    migrate(db)  # nothing pending: no second backup
    assert len(list((tmp_path / "backups").glob("*.sqlite"))) == 1


def test_fresh_database_writes_no_backup(tmp_path: Path) -> None:
    migrate(tmp_path / "s.sqlite")
    assert not (tmp_path / "backups").exists()


def test_backups_are_pruned(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    db = tmp_path / "career-os.sqlite"
    make_v4(db)
    folder = tmp_path / "backups"
    folder.mkdir()
    for i in range(12):
        (folder / f"career-os-2025010{i % 10}T0000{i:02d}Z-before-x.sqlite").write_bytes(b"x")
    migrate(db)
    left = sorted(folder.glob("career-os-*.sqlite"))
    assert len(left) == migrate_mod.KEEP_BACKUPS


def test_fk_off_migration_rolls_back_on_violation(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    db = tmp_path / "career-os.sqlite"
    migrate(db)
    before = names(db)
    bad = (
        "-- migrate: foreign_keys=off\n"
        "INSERT INTO stage_events (job_id, to_column, at, actor)"
        " VALUES (9999, 'queue', 'x', 'user')\n"
    )

    pkg = tmp_path / "pkg"
    pkg.mkdir()
    for p in files("career_os.db.migrations").iterdir():
        if p.name.endswith(".sql"):
            (pkg / p.name).write_text(p.read_text(encoding="utf-8"), encoding="utf-8")
    (pkg / "999_bad.sql").write_text(bad, encoding="utf-8")
    monkeypatch.setattr(migrate_mod, "files", lambda _name: pkg)
    with pytest.raises(RuntimeError, match="999_bad.sql: foreign key check failed for 1 rows"):
        migrate(db)
    assert names(db) == before
    assert rows(db, "SELECT * FROM stage_events") == []  # rolled back
    with connect(db) as c:  # foreign keys are back on after the failure
        assert c.execute("PRAGMA foreign_keys").fetchone()[0] == 1
