"""Discover reads and writes: scan_results, signals, filtered reasons, job link (TP §4.5)."""

import json
import sqlite3
from datetime import UTC, datetime, timedelta

from career_os.db.repos.base import AreaRepo
from career_os.domain.dedupe import company_key

NEEDS_REVIEW_JD = "Job description could not be read. Paste it in the job page."


def _now() -> str:
    return datetime.now(UTC).isoformat()


class DiscoverRepo(AreaRepo):
    @staticmethod
    def _select(conn, where: str, args: tuple):
        return conn.execute(
            "SELECT r.*, c.tier AS company_tier, d.result AS decision_result FROM scan_results r"
            " LEFT JOIN companies c ON c.id = r.company_id"
            f" LEFT JOIN decision_log d ON d.id = r.triage_decision_id {where}"
            " ORDER BY r.created_at DESC, r.id DESC",
            args,
        )

    def get_result(self, result_id: int) -> sqlite3.Row | None:
        with self.ro() as conn:
            return self._select(conn, "WHERE r.id = ?", (result_id,)).fetchone()

    def window_rows(self, days: int) -> list[sqlite3.Row]:
        """Rows without a job in the window; user-skipped rows stay so they can be restored."""
        since = (datetime.now(UTC) - timedelta(days=days)).isoformat()
        with self.ro() as conn:
            return self._select(
                conn,
                "WHERE r.job_id IS NULL AND r.created_at >= ? AND r.triage_group <> 'filtered'"
                " AND (r.dismissed_at IS NULL OR r.triage_group = 'skip')",
                (since,),
            ).fetchall()

    def filtered_count(self, days: int) -> int:
        since = (datetime.now(UTC) - timedelta(days=days)).isoformat()
        with self.ro() as conn:
            return conn.execute(
                "SELECT COUNT(*) AS n FROM scan_results WHERE triage_group = 'filtered'"
                " AND job_id IS NULL AND created_at >= ?",
                (since,),
            ).fetchone()["n"]

    def latest_run_id(self) -> int | None:
        with self.ro() as conn:
            row = conn.execute(
                "SELECT id FROM scan_runs ORDER BY started_at DESC, id DESC LIMIT 1"
            ).fetchone()
        return row["id"] if row else None

    def filtered_rows(self, run_id: int) -> list[sqlite3.Row]:
        with self.ro() as conn:
            return self._select(
                conn,
                "WHERE r.scan_run_id = ? AND r.triage_group = 'filtered' AND r.job_id IS NULL",
                (run_id,),
            ).fetchall()

    def filtered_reasons(self, run_id: int) -> list[tuple[str, int]]:
        with self.ro() as conn:
            rows = conn.execute(
                "SELECT co_status, COUNT(*) AS n FROM scan_results WHERE scan_run_id = ?"
                " AND triage_group = 'filtered' AND job_id IS NULL"
                " GROUP BY co_status ORDER BY n DESC, co_status",
                (run_id,),
            ).fetchall()
        return [(r["co_status"], r["n"]) for r in rows]

    def warm_counts(self) -> dict[str, int]:
        """Contacts per company key."""
        with self.ro() as conn:
            rows = conn.execute("SELECT company FROM contacts WHERE company <> ''").fetchall()
        out: dict[str, int] = {}
        for r in rows:
            k = company_key(r["company"])
            out[k] = out.get(k, 0) + 1
        return out

    def scan_summary(self) -> dict:
        with self.ro() as conn:
            run = conn.execute("SELECT * FROM scan_runs ORDER BY started_at DESC, id DESC LIMIT 1").fetchone()
            comp = conn.execute(
                "SELECT COUNT(*) AS n, COUNT(DISTINCT provider) AS p FROM companies WHERE enabled = 1"
            ).fetchone()
            task = conn.execute(
                "SELECT id FROM worker_tasks WHERE kind = 'scan' AND status IN ('running', 'queued')"
                " ORDER BY id LIMIT 1"
            ).fetchone()
        return {
            "run": run,
            "companies": comp["n"],
            "boards": comp["p"],
            "task_id": task["id"] if task else None,
        }

    def set_group(self, result_id: int, group: str, *, dismissed: bool) -> None:
        now = _now()
        with self.tx() as conn:
            if dismissed:
                conn.execute(
                    "UPDATE scan_results SET triage_group = ?, dismissed_at = ? WHERE id = ?",
                    (group, now, result_id),
                )
            else:
                conn.execute(
                    "UPDATE scan_results SET triage_group = ?, dismissed_at = NULL, restored_at = ?"
                    " WHERE id = ?",
                    (group, now, result_id),
                )

    def link_job(
        self, result_id: int, job_id: int, company_id: int | None, *, review_reason: str | None
    ) -> None:
        now = _now()
        with self.tx() as conn:
            conn.execute("UPDATE scan_results SET job_id = ? WHERE id = ?", (job_id, result_id))
            conn.execute(
                "UPDATE jobs SET scan_result_id = ?, company_id = ? WHERE id = ?",
                (result_id, company_id, job_id),
            )
            if review_reason:
                conn.execute(
                    "UPDATE jobs SET processing_status = 'needs_review', status_detail = ?,"
                    " review_reasons = ?, updated_at = ? WHERE id = ?",
                    (review_reason, json.dumps([review_reason]), now, job_id),
                )

    def application_rows(self) -> list[sqlite3.Row]:
        with self.ro() as conn:
            return conn.execute(
                "SELECT id, company, title, column_key, fit_total, captured_at FROM jobs ORDER BY id"
            ).fetchall()
