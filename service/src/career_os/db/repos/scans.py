"""scan_runs, scan_results and the board-health columns of companies (TP §3, WP B4). SQL only."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from typing import Any

from career_os.db.repos.base import AreaRepo

CURSOR_KEY = "bridge.scanHistoryOffset"


def _now() -> str:
    return datetime.now(UTC).isoformat()


class ScansRepo(AreaRepo):
    # ---- scan_runs ----

    def create_run(self, trigger: str, task_id: int | None) -> int:
        with self.tx() as conn:
            conn.execute(  # a run left "running" by a restart is over
                "UPDATE scan_runs SET status = 'failed', finished_at = ?, stderr_tail = 'service restarted'"
                " WHERE status = 'running'",
                (_now(),),
            )
            return conn.execute(
                "INSERT INTO scan_runs (trigger, status, task_id, started_at) VALUES (?, 'running', ?, ?)",
                (trigger, task_id, _now()),
            ).lastrowid

    def finish_run(self, run_id: int, status: str, **cols: Any) -> None:
        allowed = {
            "exit_code",
            "receipt",
            "scanned",
            "found",
            "filtered",
            "duplicates",
            "added",
            "closed_dropped",
            "board_errors",
            "stderr_tail",
            "duration_ms",
        }
        bad = set(cols) - allowed
        if bad:
            raise ValueError(f"unknown scan_runs columns: {sorted(bad)}")
        sets = ", ".join(f"{k} = ?" for k in cols)
        with self.tx() as conn:
            conn.execute(
                f"UPDATE scan_runs SET status = ?, finished_at = ?{', ' + sets if sets else ''} WHERE id = ?",
                (status, _now(), *cols.values(), run_id),
            )

    def fail_if_running(self, run_id: int, message: str) -> None:
        with self.tx() as conn:
            conn.execute(
                "UPDATE scan_runs SET status = 'failed', finished_at = ?, stderr_tail = ?"
                " WHERE id = ? AND status = 'running'",
                (_now(), message[:2000], run_id),
            )

    def latest_run(self):
        with self.ro() as conn:
            return conn.execute("SELECT * FROM scan_runs ORDER BY id DESC LIMIT 1").fetchone()

    def last_started_at(self) -> str | None:
        with self.ro() as conn:
            row = conn.execute("SELECT MAX(started_at) AS s FROM scan_runs").fetchone()
        return row["s"]

    # ---- scan_results ----

    def known_url_norms(self) -> set[str]:
        with self.ro() as conn:
            return {r["url_norm"] for r in conn.execute("SELECT url_norm FROM scan_results")}

    def company_ids_by_norm(self) -> dict[str, int]:
        with self.ro() as conn:
            return {r["name_norm"]: r["id"] for r in conn.execute("SELECT id, name_norm FROM companies")}

    def get_cursor(self) -> int:
        with self.ro() as conn:
            row = conn.execute("SELECT value FROM settings WHERE key = ?", (CURSOR_KEY,)).fetchone()
        try:
            return int(row["value"]) if row else 0
        except ValueError:
            return 0

    def insert_results(self, rows: list[dict[str, Any]], new_offset: int | None) -> list[int]:
        """Insert the rows and advance the history cursor in one transaction (`None`: leave the cursor)."""
        ids: list[int] = []
        now = _now()
        with self.tx() as conn:
            for r in rows:
                cur = conn.execute(
                    "INSERT OR IGNORE INTO scan_results (scan_run_id, url, url_norm, listing_key,"
                    " fingerprint,"
                    " title, company, company_id, location, portal, posted_at, first_seen, trust_score,"
                    " trust_flags, co_status, triage_group, signals, created_at)"
                    " VALUES (:scan_run_id, :url, :url_norm, :listing_key, :fingerprint, :title, :company,"
                    " :company_id, :location, :portal, :posted_at, :first_seen, :trust_score, :trust_flags,"
                    " :co_status, :triage_group, :signals, :created_at)",
                    {**r, "created_at": now, "signals": json.dumps(r["signals"])},
                )
                if cur.rowcount:
                    ids.append(cur.lastrowid)
                    r["_id"] = cur.lastrowid
            if new_offset is None:
                return ids
            conn.execute(
                "INSERT INTO settings (key, value) VALUES (?, ?)"
                " ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (CURSOR_KEY, str(new_offset)),
            )
        return ids

    def count_status(self, run_id: int, co_status: str) -> int:
        with self.ro() as conn:
            return conn.execute(
                "SELECT COUNT(*) AS n FROM scan_results WHERE scan_run_id = ? AND co_status = ?",
                (run_id, co_status),
            ).fetchone()["n"]

    def set_decision(self, result_id: int, decision_id: int) -> None:
        with self.tx() as conn:
            conn.execute(
                "UPDATE scan_results SET triage_decision_id = ? WHERE id = ?", (decision_id, result_id)
            )

    # ---- companies: what a scan needs ----

    def companies_for_scan(self) -> list:
        with self.ro() as conn:
            return conn.execute("SELECT * FROM companies ORDER BY id").fetchall()

    def counts(self) -> tuple[int, int]:
        """(enabled tracked companies with a board link, distinct providers among them)."""
        with self.ro() as conn:
            row = conn.execute(
                "SELECT COUNT(*) AS n, COUNT(DISTINCT provider) AS p FROM companies"
                " WHERE enabled = 1 AND TRIM(careers_url) != ''"
            ).fetchone()
        return row["n"], row["p"]

    def set_health(self, company_id: int, health: str, reason: str | None, failing_since: str | None) -> None:
        with self.tx() as conn:
            conn.execute(
                "UPDATE companies SET health = ?, health_reason = ?, failing_since = ?, last_checked_at = ?,"
                " updated_at = ? WHERE id = ?",
                (health, reason, failing_since, _now(), _now(), company_id),
            )

    # ---- liveness ----

    def liveness_candidates(self, days: int = 30) -> list:
        since = (datetime.now(UTC) - timedelta(days=days)).isoformat()
        with self.ro() as conn:
            return conn.execute(
                "SELECT id, url, status_detail FROM jobs WHERE url != ''"
                " AND column_key IN ('queue','to_apply') AND posted_at IS NOT NULL"
                " AND posted_at >= ? ORDER BY id",
                (since[:10],),
            ).fetchall()

    def mark_posting_closed(self, job_id: int) -> None:
        with self.tx() as conn:
            conn.execute(
                "UPDATE jobs SET status_detail = 'Posting closed', updated_at = ? WHERE id = ?",
                (_now(), job_id),
            )
