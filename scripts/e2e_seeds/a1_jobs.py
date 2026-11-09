"""WP A10 seed: six jobs across the columns plus three imported past applications with unknown status.

Only made-up employers (example.com style). Stage events are written to match each column so the funnel counts them.
"""

from datetime import UTC, datetime, timedelta

from career_os.db.connection import connect, transaction
from career_os.domain.models import JobDraft

LADDER = ["queue", "to_apply", "applied", "screening", "interview", "offer"]


def _draft(title: str, company: str, location: str = "Remote") -> JobDraft:
    return JobDraft(title=title, company=company, location=location, source="manual", jdText="Example posting.")


def _iso(days_ago: float) -> str:
    return (datetime.now(UTC) - timedelta(days=days_ago)).isoformat()


def _put(repo, draft, column, status, applied_days_ago=None, **cols):  # noqa: ANN001, ANN003
    job_id = repo.insert_job(draft, _iso(30))  # inserts the queue event
    path = LADDER[1 : LADDER.index(column) + 1] if column in LADDER else [column]
    with connect(repo.db_path) as conn, transaction(conn):
        src = "queue"
        for i, dst in enumerate(path):
            days = applied_days_ago if dst == "applied" and applied_days_ago is not None else 20 - i
            conn.execute(
                "INSERT INTO stage_events (job_id, from_column, to_column, at, actor, reason)"
                " VALUES (?, ?, ?, ?, 'user', 'seed')",
                (job_id, src, dst, _iso(days)),
            )
            src = dst
        sets = {"column_key": column, "processing_status": status, **cols}
        marks = ", ".join(f"{k} = ?" for k in sets)
        conn.execute(f"UPDATE jobs SET {marks} WHERE id = ?", (*sets.values(), job_id))
    return job_id


def seed(repo, cfg) -> None:  # noqa: ANN001
    _put(repo, _draft("Platform Engineer Seed One", "Globex Labs"), "queue", "needs_review")
    _put(repo, _draft("Backend Engineer Seed Two", "Initech Example"), "to_apply", "ready", resume_score=90)
    _put(repo, _draft("Data Engineer Seed Three", "Umbrella Example"), "applied", "none", applied_days_ago=9)
    _put(repo, _draft("ML Engineer Seed Four", "Hooli Example"), "screening", "none", applied_days_ago=12)
    _put(repo, _draft("SRE Seed Five", "Soylent Example"), "offer", "none", applied_days_ago=15, offer_outcome="pending")
    rej = _put(
        repo, _draft("Analyst Seed Six", "Wonka Example"), "rejected", "none",
        applied_days_ago=18, rejection_outcome="rejected_after_screen",
    )
    with connect(repo.db_path) as conn, transaction(conn):
        conn.execute("UPDATE jobs SET rejected_from = 'screening' WHERE id = ?", (rej,))
    for n, (title, company) in enumerate(
        [("Support Engineer Past", "Acme Example"), ("QA Engineer Past", "Stark Example"), ("Tester Past", "Wayne Example")]
    ):
        repo.insert_imported_job(_draft(title, company), f"e2e-import-{n}", _iso(200 - n * 10), None)
