"""SQL for `twin_changes` (TP section 3, migration 008). Area repo: no business logic."""

from datetime import UTC, datetime

from career_os.db.repos.base import AreaRepo


class TwinRepo(AreaRepo):
    def insert_change(
        self,
        *,
        path: str,
        source: str,
        section: str | None,
        summary: str,
        before_sha: str | None,
        after_sha: str,
        diff: str,
        job_id: int | None,
        git_commit: str | None,
        git_status: str,
    ) -> int:
        with self.tx() as conn:
            return conn.execute(
                "INSERT INTO twin_changes (path, source, section, summary, before_sha, after_sha, diff,"
                " job_id, git_commit, git_status, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    path,
                    source,
                    section,
                    summary,
                    before_sha,
                    after_sha,
                    diff,
                    job_id,
                    git_commit,
                    git_status,
                    datetime.now(UTC).isoformat(),
                ),
            ).lastrowid

    def changes_for(self, path: str, limit: int = 50) -> list[dict]:
        with self.ro() as conn:
            rows = conn.execute(
                "SELECT * FROM twin_changes WHERE path = ? ORDER BY id DESC LIMIT ?", (path, limit)
            ).fetchall()
        return [dict(r) for r in rows]

    def recent(self, limit: int = 50) -> list[dict]:
        with self.ro() as conn:
            rows = conn.execute("SELECT * FROM twin_changes ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        return [dict(r) for r in rows]


class RunsRepo(AreaRepo):
    """Reads `pipeline_events` for the scheduler (when did each daily unit last finish ok)."""

    def last_ok_event_at(self, source: str, kind: str) -> str | None:
        with self.ro() as conn:
            row = conn.execute(
                "SELECT at FROM pipeline_events WHERE source = ? AND kind = ? AND status = 'ok'"
                " ORDER BY id DESC LIMIT 1",
                (source, kind),
            ).fetchone()
        return row["at"] if row else None
