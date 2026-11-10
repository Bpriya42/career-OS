"""SQL for `gap_contests` and the `twin_changes` row a contest points at (TP section 3, migration 008)."""

from datetime import UTC, datetime

from career_os.db.repos.base import AreaRepo


class ContestRepo(AreaRepo):
    def insert(
        self,
        *,
        job_id: int,
        resume_line_id: int | None,
        gap_key: str | None,
        gap_text: str,
        what_you_did: str,
        where_ref: str,
        proof_url: str | None,
        result: str,
        matched_path: str | None,
        matched_text: str | None,
        proposed_text: str | None,
        reason: str | None,
        run_uid: str,
    ) -> int:
        with self.tx() as conn:
            return conn.execute(
                "INSERT INTO gap_contests (job_id, resume_line_id, gap_key, gap_text, what_you_did,"
                " where_ref,"
                " proof_url, result, matched_path, matched_text, proposed_text, reason, run_uid, created_at)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    job_id,
                    resume_line_id,
                    gap_key,
                    gap_text,
                    what_you_did,
                    where_ref,
                    proof_url,
                    result,
                    matched_path,
                    matched_text,
                    proposed_text,
                    reason,
                    run_uid,
                    datetime.now(UTC).isoformat(),
                ),
            ).lastrowid

    def get(self, contest_id: int) -> dict | None:
        with self.ro() as conn:
            row = conn.execute("SELECT * FROM gap_contests WHERE id = ?", (contest_id,)).fetchone()
        return dict(row) if row else None

    def resolve(self, contest_id: int, twin_change_id: int | None, at: str) -> None:
        with self.tx() as conn:
            conn.execute(
                "UPDATE gap_contests SET twin_change_id = ?, resolved_at = ? WHERE id = ?",
                (twin_change_id, at, contest_id),
            )

    def for_job(self, job_id: int) -> list[dict]:
        with self.ro() as conn:
            rows = conn.execute(
                "SELECT * FROM gap_contests WHERE job_id = ? ORDER BY id", (job_id,)
            ).fetchall()
        return [dict(r) for r in rows]

    def line_id(self, artifact_id: int, line_no: int) -> int | None:
        with self.ro() as conn:
            row = conn.execute(
                "SELECT id FROM resume_lines WHERE artifact_id = ? AND line_no = ?", (artifact_id, line_no)
            ).fetchone()
        return row["id"] if row else None

    def twin_change(self, change_id: int) -> dict | None:
        with self.ro() as conn:
            row = conn.execute("SELECT * FROM twin_changes WHERE id = ?", (change_id,)).fetchone()
        return dict(row) if row else None

    def latest_contest_change(self, job_id: int, summary: str) -> int | None:
        """Id of the newest contest-sourced twin_changes row for a job with this summary, if any."""
        with self.ro() as conn:
            row = conn.execute(
                "SELECT id FROM twin_changes WHERE job_id = ? AND source = 'contest' AND summary = ?"
                " ORDER BY id DESC LIMIT 1",
                (job_id, summary),
            ).fetchone()
        return row["id"] if row else None
