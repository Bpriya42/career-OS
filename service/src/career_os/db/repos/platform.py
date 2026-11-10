"""Platform queries: agent state, prompt cost history, copy targets, tasks (WP A4)."""

import json
from typing import Any

from career_os.db.repos.base import AreaRepo


def _has_table(conn, name: str) -> bool:
    row = conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name=?", (name,)).fetchone()
    return row is not None


class PlatformRepo(AreaRepo):
    def agent_state(self) -> tuple[str, str | None]:
        """(state, detail), first match: scan task, job generating, job screening, any task running."""
        with self.ro() as conn:
            has_tasks = _has_table(conn, "worker_tasks")
            if (
                has_tasks
                and conn.execute(
                    "SELECT 1 FROM worker_tasks WHERE status='running' AND kind='scan' LIMIT 1"
                ).fetchone()
            ):
                return "scanning", None
            row = conn.execute(
                "SELECT processing_status, company FROM jobs"
                " WHERE processing_status IN ('generating','screening')"
                " ORDER BY (processing_status = 'generating') DESC, updated_at DESC LIMIT 1"
            ).fetchone()
            if row is not None:
                if row["processing_status"] == "generating":
                    return "building", f"Building resume · {row['company']}"
                return "screening", None
            if (
                has_tasks
                and conn.execute("SELECT 1 FROM worker_tasks WHERE status='running' LIMIT 1").fetchone()
            ):
                return "working", None
        return "idle", None

    def prompt_mean_cost(self, prompt_id: str, n: int = 20, min_calls: int = 3) -> float | None:
        """Mean cost of the last `n` ok calls of a prompt, or None when fewer than `min_calls` exist."""
        with self.ro() as conn:
            row = conn.execute(
                "SELECT AVG(cost_usd) AS mean, COUNT(*) AS n FROM"
                " (SELECT cost_usd FROM llm_calls WHERE prompt_id=? AND status='ok'"
                " ORDER BY at DESC LIMIT ?)",
                (prompt_id, n),
            ).fetchone()
        if row is None or row["n"] < min_calls or row["mean"] is None:
            return None
        return float(row["mean"])

    def copy_target(self, target_type: str, target_id: int) -> tuple[str, int | None] | None:
        """(draft text, llm_call_id) of a copied draft, or None when there is no such target.

        Phase A has no cover_letter / job_question / contact_step / followup tables yet, so every target is
        unknown and the endpoint answers 404. The phases that create those tables add their lookup here.
        """
        return None

    def list_tasks(self, kind: str | None, status: str | None, limit: int) -> list[dict[str, Any]]:
        with self.ro() as conn:
            if not _has_table(conn, "worker_tasks"):
                return []
            where: list[str] = []
            args: list[Any] = []
            for col, val in (("kind", kind), ("status", status)):
                if val is not None:
                    where.append(f"{col} = ?")
                    args.append(val)
            sql = "SELECT * FROM worker_tasks" + (" WHERE " + " AND ".join(where) if where else "")
            rows = conn.execute(sql + " ORDER BY id DESC LIMIT ?", (*args, limit)).fetchall()
        return [_task_row(r) for r in rows]

    def get_task(self, task_id: int) -> dict[str, Any] | None:
        with self.ro() as conn:
            if not _has_table(conn, "worker_tasks"):
                return None
            row = conn.execute("SELECT * FROM worker_tasks WHERE id = ?", (task_id,)).fetchone()
        return _task_row(row) if row is not None else None


def _task_row(r) -> dict[str, Any]:
    d = dict(r)
    result = d.get("result")
    return {
        "id": d["id"],
        "kind": d["kind"],
        "status": d["status"],
        "requestedAt": d.get("requested_at"),
        "startedAt": d.get("started_at"),
        "finishedAt": d.get("finished_at"),
        "error": d.get("error"),
        "result": json.loads(result) if isinstance(result, str) and result else None,
    }
