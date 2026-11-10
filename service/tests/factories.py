"""Row factories for tests. Each returns the new id. Times default to a fixed UTC instant."""

from datetime import UTC, datetime

from career_os.db.connection import connect, transaction

NOW = datetime(2026, 11, 6, 15, 0, tzinfo=UTC).isoformat()


def _insert(db_path, table: str, cols: dict) -> int:
    keys = ", ".join(cols)
    marks = ", ".join("?" for _ in cols)
    with connect(db_path) as c, transaction(c):
        return c.execute(f"INSERT INTO {table} ({keys}) VALUES ({marks})", tuple(cols.values())).lastrowid


def job(
    db_path,
    *,
    title="AI Engineer",
    company="Globex Labs",
    column="queue",
    status="awaiting_screening",
    source="manual",
    posted_at=None,
    **extra,
) -> int:
    cols = {
        "title": title,
        "company": company,
        "location": "Dallas, TX",
        "url": "",
        "url_norm": "",
        "dup_key": f"{company}|{title}".lower(),
        "source": source,
        "captured_at": NOW,
        "column_key": column,
        "processing_status": status,
        "updated_at": NOW,
        "posted_at": posted_at,
        **extra,
    }
    return _insert(db_path, "jobs", cols)


def stage_event(db_path, job_id, frm, to, *, at=NOW, actor="user", **extra) -> int:
    cols = {"job_id": job_id, "from_column": frm, "to_column": to, "at": at, "actor": actor, **extra}
    return _insert(db_path, "stage_events", cols)


def llm_call(db_path, *, purpose="screening", cost=0.01, at=NOW, **extra) -> int:
    cols = {
        "provider": "anthropic",
        "model": "claude-haiku-5-5",
        "purpose": purpose,
        "input_tokens": 1000,
        "output_tokens": 200,
        "cost_usd": cost,
        "at": at,
        **extra,
    }
    return _insert(db_path, "llm_calls", cols)


def artifact(
    db_path, job_id, kind="tex", version=1, path="applications/x/x.tex", origin="generated", **extra
) -> int:
    cols = {
        "job_id": job_id,
        "kind": kind,
        "version": version,
        "path": path,
        "origin": origin,
        "sha256": "0" * 64,
        "created_at": NOW,
        **extra,
    }
    return _insert(db_path, "artifacts", cols)
