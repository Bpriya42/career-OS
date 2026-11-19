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


def company(db_path, *, name="Initech Labs", tier="B", **extra) -> int:
    cols = {
        "name": name,
        "name_norm": name.lower(),
        "tier": tier,
        "careers_url": "https://example.com/careers",
        "created_at": NOW,
        "updated_at": NOW,
        **extra,
    }
    return _insert(db_path, "companies", cols)


def scan_run(db_path, *, trigger="manual", status="ok", **extra) -> int:
    cols = {"trigger": trigger, "status": status, "started_at": NOW, **extra}
    return _insert(db_path, "scan_runs", cols)


def scan_result(
    db_path, *, title="AI Engineer", company="Initech Labs", group="worth", co_status="added", **extra
) -> int:
    url = extra.pop("url", f"https://example.com/jobs/{title.lower().replace(' ', '-')}")
    cols = {
        "url": url,
        "url_norm": url,
        "title": title,
        "company": company,
        "first_seen": NOW[:10],
        "co_status": co_status,
        "triage_group": group,
        "created_at": NOW,
        **extra,
    }
    return _insert(db_path, "scan_results", cols)


def task(db_path, *, kind="scan", status="queued", args="{}", **extra) -> int:
    cols = {"kind": kind, "status": status, "args": args, "requested_at": NOW, **extra}
    return _insert(db_path, "worker_tasks", cols)


def contact(db_path, *, name="Jordan Sample", company="Acme Robotics", status="ready", **extra) -> int:
    cols = {"name": name, "company": company, "status": status, "created_at": NOW, "updated_at": NOW, **extra}
    return _insert(db_path, "contacts", cols)


def campaign(db_path, *, name="Warm intros", sequence="[]", **extra) -> int:
    cols = {"name": name, "sequence": sequence, "created_at": NOW, "updated_at": NOW, **extra}
    return _insert(db_path, "campaigns", cols)


def member(db_path, campaign_id, contact_id, *, source="manual", **extra) -> int:
    cols = {
        "campaign_id": campaign_id,
        "contact_id": contact_id,
        "source": source,
        "added_at": NOW,
        **extra,
    }
    _insert(db_path, "campaign_members", cols)
    return contact_id


def step(db_path, contact_id, *, kind="connection_note", status="scheduled", **extra) -> int:
    cols = {
        "contact_id": contact_id,
        "kind": kind,
        "status": status,
        "created_at": NOW,
        "updated_at": NOW,
        **extra,
    }
    return _insert(db_path, "contact_steps", cols)


def trigger(db_path, contact_id, *, type="date", params='{"date": "2026-12-01"}', **extra) -> int:
    cols = {"contact_id": contact_id, "type": type, "params": params, "created_at": NOW, **extra}
    return _insert(db_path, "triggers", cols)


def link_contact(db_path, job_id, contact_id) -> None:
    _insert(db_path, "job_contacts", {"job_id": job_id, "contact_id": contact_id})
