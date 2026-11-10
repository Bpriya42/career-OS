"""worker_tasks queue (TP ADR-0026, WP B2)."""

import json
from datetime import UTC, datetime
from typing import Any

from career_os.db.repos.base import AreaRepo


def _now() -> str:
    return datetime.now(UTC).isoformat()


class TasksRepo(AreaRepo):
    def enqueue(self, kind: str, args: dict[str, Any] | None = None, requested_by: str = "user") -> int:
        with self.tx() as conn:
            return conn.execute(
                "INSERT INTO worker_tasks (kind, args, requested_by, requested_at) VALUES (?, ?, ?, ?)",
                (kind, json.dumps(args or {}), requested_by, _now()),
            ).lastrowid

    def claim_next(self):
        with self.tx() as conn:
            return conn.execute(
                "UPDATE worker_tasks SET status='running', started_at=?, attempts=attempts+1"
                " WHERE id = (SELECT id FROM worker_tasks WHERE status='queued'"
                " ORDER BY requested_at, id LIMIT 1) RETURNING *",
                (_now(),),
            ).fetchone()

    def finish(self, task_id: int, status: str, result: dict | None = None, error: str | None = None) -> None:
        with self.tx() as conn:
            conn.execute(
                "UPDATE worker_tasks SET status=?, result=?, error=?, finished_at=? WHERE id=?",
                (status, json.dumps(result) if result is not None else None, error, _now(), task_id),
            )

    def get(self, task_id: int):
        with self.ro() as conn:
            return conn.execute("SELECT * FROM worker_tasks WHERE id = ?", (task_id,)).fetchone()

    def list(self, kind: str | None = None, status: str | None = None, limit: int = 20) -> list:
        where, args = [], []
        for col, val in (("kind", kind), ("status", status)):
            if val is not None:
                where.append(f"{col} = ?")
                args.append(val)
        sql = "SELECT * FROM worker_tasks" + (" WHERE " + " AND ".join(where) if where else "")
        with self.ro() as conn:
            return conn.execute(sql + " ORDER BY id DESC LIMIT ?", (*args, limit)).fetchall()

    def running_or_queued(self, kind: str):
        with self.ro() as conn:
            return conn.execute(
                "SELECT * FROM worker_tasks WHERE kind = ? AND status IN ('running', 'queued')"
                " ORDER BY id LIMIT 1",
                (kind,),
            ).fetchone()

    def fail_orphans(self) -> None:
        with self.tx() as conn:
            conn.execute(
                "UPDATE worker_tasks SET status='failed', error='service restarted', finished_at=?"
                " WHERE status='running'",
                (_now(),),
            )
