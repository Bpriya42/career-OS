import sqlite3
from importlib.resources import files
from pathlib import Path

from career_os.db.connection import connect
from career_os.db.migrate import migrate
from career_os.db.repos.obs import ObsRepo
from career_os.domain.decision import Decision
from career_os.obs.trace import LlmCallRow

TABLES = {"prompt_versions", "decision_log", "feedback_events", "pipeline_events"}


def test_fresh_db_and_repo_inserts(dbp):
    r = ObsRepo(dbp)
    with connect(dbp) as c:
        names = {x[0] for x in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert TABLES.issubset(names)
    row = LlmCallRow(
        "u1", None, "run", "anthropic", "m", "low", "kit", "kit", "1", "h", 1, 2, 0, 0, 0, 0.1, 5, "ok",
        None, 0, "end_turn", "job", 1, "{}", None, "2026-01-01T00:00:00",
    )  # fmt: skip
    cid = r.insert_llm_call(row)
    assert cid and r.upsert_prompt_version("kit", "1", "h", "t") == "h"
    assert r.upsert_prompt_version("kit", "1", "other", "t") == "h"
    d = Decision("triage", "job", 1, {"a": 1}, "gates.json@x", {"r": 1}, "pass")
    did = r.insert_decision(d, "{}", "hh", "{}", "2026-01-01T00:00:00")
    r.set_override(did, "fail", "t")
    assert r.latest_decision("triage", "job", 1)["overridden_to"] == "fail"
    fid = r.insert_feedback(
        kind="accepted", llm_call_id=cid, decision_id=did, subject_type=None, subject_id=None,
        run_uid=None, detail="{}", diff=None, edit_distance=None, at="t",
    )  # fmt: skip
    eid = r.insert_event(
        source="api", kind="k", status="ok", duration_ms=1, subject_type=None, subject_id=None,
        task_id=None, detail="{}", at="t",
    )  # fmt: skip
    assert fid and eid
    with connect(dbp) as c:
        got = c.execute("SELECT purpose, prompt_id FROM llm_calls WHERE id = ?", (cid,)).fetchone()
    assert got["purpose"] == got["prompt_id"] == "kit"


def test_legacy_backfill_on_004_db(tmp_path: Path):
    db = tmp_path / "v4.sqlite"
    scripts = [
        p for p in files("career_os.db.migrations").iterdir() if p.name[:3] in {"001", "002", "003", "004"}
    ]
    conn = sqlite3.connect(db)
    for s in sorted(scripts, key=lambda p: p.name):
        for stmt in filter(str.strip, s.read_text(encoding="utf-8").split(";")):
            conn.execute(stmt)
        conn.execute("INSERT INTO schema_migrations (name, applied_at) VALUES (?, 't')", (s.name,))
    notnull = [x[1] for x in conn.execute("PRAGMA table_info(jobs)") if x[3] and x[4] is None and x[5] == 0]
    vals = {
        "title": "Engineer",
        "company": "Acme Example",
        "url": "https://example.com/j",
        "source": "manual",
    }
    use = {c: vals.get(c, "x") for c in notnull}
    conn.execute(
        f"INSERT INTO jobs ({', '.join(use)}) VALUES ({', '.join('?' * len(use))})", list(use.values())
    )
    jid = conn.execute("SELECT id FROM jobs").fetchone()[0]
    conn.execute(
        "INSERT INTO pipeline_runs (job_id, kind, status, started_at)"
        " VALUES (?, 'generation', 'running', 't')",
        (jid,),
    )
    conn.execute(
        "INSERT INTO llm_calls (run_id, model, purpose, input_tokens, output_tokens, cost_usd, at)"
        " VALUES (1, 'm', 'resume', 1, 1, 0.1, 't')"
    )
    conn.commit()
    conn.close()
    migrate(db)
    with connect(db) as c:
        r = c.execute(
            "SELECT prompt_id, prompt_version, subject_type, subject_id, status, retries FROM llm_calls"
        ).fetchone()
    assert (r["prompt_id"], r["prompt_version"], r["subject_type"], r["subject_id"]) == (
        "resume",
        "legacy",
        "job",
        jid,
    )
    assert r["status"] == "ok" and r["retries"] == 0
