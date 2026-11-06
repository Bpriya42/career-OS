"""SQL for the observability tables (TP §3.4 migration 005). Area repo: no business logic."""

import sqlite3
from collections.abc import Sequence
from dataclasses import astuple, fields

from career_os.db.repos.base import AreaRepo
from career_os.domain.decision import Decision
from career_os.obs.trace import LlmCallRow


class ObsRepo(AreaRepo):
    def insert_llm_call(self, row: LlmCallRow) -> int:
        # Legacy columns: purpose = prompt id.
        cols = [f.name for f in fields(row)]
        values = list(astuple(row))
        cols.append("purpose")
        values.append(row.prompt_id)
        sql = f"INSERT INTO llm_calls ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})"
        with self.tx() as conn:
            return conn.execute(sql, values).lastrowid

    def upsert_prompt_version(self, prompt_id: str, version: str, hash: str, at: str) -> str | None:
        with self.tx() as conn:
            conn.execute(
                "INSERT OR IGNORE INTO prompt_versions (prompt_id, version, hash, first_used_at)"
                " VALUES (?, ?, ?, ?)",
                (prompt_id, version, hash, at),
            )
            row = conn.execute(
                "SELECT hash FROM prompt_versions WHERE prompt_id = ? AND version = ?", (prompt_id, version)
            ).fetchone()
        return row["hash"] if row else None

    def insert_decision(
        self, d: Decision, inputs_json: str, inputs_hash: str, result_json: str, at: str
    ) -> int:
        with self.tx() as conn:
            return conn.execute(
                "INSERT INTO decision_log (kind, subject_type, subject_id, inputs, inputs_hash, rule_ref,"
                " result, result_key, at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    d.kind,
                    d.subject_type,
                    d.subject_id,
                    inputs_json,
                    inputs_hash,
                    d.rule_ref,
                    result_json,
                    d.result_key,
                    at,
                ),
            ).lastrowid

    def recent_decision(
        self, kind: str, subject_type, subject_id, inputs_hash: str, since: str
    ) -> int | None:
        with self.ro() as conn:
            row = conn.execute(
                "SELECT id FROM decision_log WHERE kind = ? AND subject_type IS ? AND subject_id IS ?"
                " AND inputs_hash = ? AND at >= ? ORDER BY at DESC, id DESC LIMIT 1",
                (kind, subject_type, subject_id, inputs_hash, since),
            ).fetchone()
        return row["id"] if row else None

    def latest_decision(self, kind: str, subject_type, subject_id) -> sqlite3.Row | None:
        with self.ro() as conn:
            return conn.execute(
                "SELECT * FROM decision_log WHERE kind = ? AND subject_type IS ? AND subject_id IS ?"
                " ORDER BY at DESC, id DESC LIMIT 1",
                (kind, subject_type, subject_id),
            ).fetchone()

    def set_override(self, decision_id: int, chosen: str, at: str) -> None:
        with self.tx() as conn:
            conn.execute(
                "UPDATE decision_log SET overridden_to = ?, overridden_at = ? WHERE id = ?",
                (chosen, at, decision_id),
            )

    def insert_feedback(
        self,
        *,
        kind: str,
        llm_call_id: int | None,
        decision_id: int | None,
        subject_type: str | None,
        subject_id: int | None,
        run_uid: str | None,
        detail: str | None,
        diff: str | None,
        edit_distance: float | None,
        at: str,
    ) -> int:
        with self.tx() as conn:
            return conn.execute(
                "INSERT INTO feedback_events (kind, llm_call_id, decision_id, subject_type, subject_id,"
                " run_uid,"
                " detail, diff, edit_distance, at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    kind,
                    llm_call_id,
                    decision_id,
                    subject_type,
                    subject_id,
                    run_uid,
                    detail,
                    diff,
                    edit_distance,
                    at,
                ),
            ).lastrowid

    def insert_event(
        self,
        *,
        source: str,
        kind: str,
        status: str,
        duration_ms: int | None,
        subject_type: str | None,
        subject_id: int | None,
        task_id: int | None,
        detail: str | None,
        at: str,
    ) -> int:
        with self.tx() as conn:
            return conn.execute(
                "INSERT INTO pipeline_events (source, kind, status, duration_ms, subject_type, subject_id,"
                " task_id, detail, at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (source, kind, status, duration_ms, subject_type, subject_id, task_id, detail, at),
            ).lastrowid

    def purge_events(self, before_iso: str) -> int:
        with self.tx() as conn:
            return conn.execute("DELETE FROM pipeline_events WHERE at < ?", (before_iso,)).rowcount

    def payload_paths_before(self, before_iso: str) -> list[tuple[int, str]]:
        with self.ro() as conn:
            rows = conn.execute(
                "SELECT id, payload_path FROM llm_calls WHERE payload_path IS NOT NULL AND at < ?",
                (before_iso,),
            ).fetchall()
        return [(r["id"], r["payload_path"]) for r in rows]

    def payload_paths(self) -> list[tuple[int, str]]:
        with self.ro() as conn:
            rows = conn.execute(
                "SELECT id, payload_path FROM llm_calls WHERE payload_path IS NOT NULL"
            ).fetchall()
        return [(r["id"], r["payload_path"]) for r in rows]

    def clear_payload_path(self, ids: Sequence[int]) -> None:
        ids = list(ids)
        if not ids:
            return
        with self.tx() as conn:
            for i in range(0, len(ids), 500):
                chunk = ids[i : i + 500]
                conn.execute(
                    f"UPDATE llm_calls SET payload_path = NULL WHERE id IN ({', '.join('?' * len(chunk))})",
                    chunk,
                )
