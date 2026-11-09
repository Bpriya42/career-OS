"""SQL for `resume_lines` and the gap-contest lookup (TP section 3, migration 008). Area repo."""

import json
import sqlite3
from datetime import UTC, datetime

from career_os.db.repos.base import AreaRepo
from career_os.domain.provenance import LineProv


class TruthRepo(AreaRepo):
    def artifact(self, job_id: int, kind: str, version: int | None = None) -> sqlite3.Row | None:
        """One artifact row (id, version, path, origin); the highest version when `version` is None."""
        sql = "SELECT id, kind, version, path, origin FROM artifacts WHERE job_id = ? AND kind = ?"
        args: list = [job_id, kind]
        if version is not None:
            sql += " AND version = ?"
            args.append(version)
        with self.ro() as conn:
            return conn.execute(sql + " ORDER BY version DESC LIMIT 1", args).fetchone()

    def current_tex(self, job_id: int) -> sqlite3.Row | None:
        return self.artifact(job_id, "tex")

    def replace_lines(self, artifact_id: int, lines: list[LineProv], at: str | None = None) -> None:
        at = at or datetime.now(UTC).isoformat()
        with self.tx() as conn:
            conn.execute("DELETE FROM resume_lines WHERE artifact_id = ?", (artifact_id,))
            conn.executemany(
                "INSERT INTO resume_lines (artifact_id, line_no, section, text, class, source_path,"
                " source_text,"
                " diff, numbers_ok, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                [
                    (
                        artifact_id,
                        ln.line_no,
                        ln.section,
                        ln.text,
                        ln.cls,
                        ln.source_path,
                        ln.source_text,
                        json.dumps(ln.diff) if ln.diff is not None else None,
                        1 if ln.numbers_ok else 0,
                        at,
                    )
                    for ln in lines
                ],
            )

    def lines(self, artifact_id: int) -> list[dict]:
        with self.ro() as conn:
            rows = conn.execute(
                "SELECT line_no, section, text, class, source_path, source_text, diff, numbers_ok, resolution"
                " FROM resume_lines WHERE artifact_id = ? ORDER BY line_no",
                (artifact_id,),
            ).fetchall()
        out = [dict(r) for r in rows]
        for r in out:
            r["diff"] = json.loads(r["diff"]) if r["diff"] else None
        return out

    def set_resolution(self, artifact_id: int, line_no: int, resolution: str | None) -> None:
        with self.tx() as conn:
            conn.execute(
                "UPDATE resume_lines SET resolution = ? WHERE artifact_id = ? AND line_no = ?",
                (resolution, artifact_id, line_no),
            )

    def unresolved_red_count(self, job_id: int) -> int:
        """no_source lines without a resolution on the current tex (the highest version of kind tex)."""
        with self.ro() as conn:
            row = conn.execute(
                "SELECT COUNT(*) AS n FROM resume_lines l JOIN artifacts a ON a.id = l.artifact_id"
                " WHERE a.job_id = ? AND a.kind = 'tex' AND l.class = 'no_source' AND l.resolution IS NULL"
                " AND a.version = (SELECT MAX(version) FROM artifacts b WHERE b.job_id = a.job_id"
                " AND b.kind = 'tex')",
                (job_id,),
            ).fetchone()
        return int(row["n"])

    def has_unresolved_red(self, job_id: int) -> bool:
        return self.unresolved_red_count(job_id) > 0

    def contests(self, job_id: int) -> list[dict]:
        """gap_contests rows of a job (A12 fills the table; empty until then)."""
        with self.ro() as conn:
            rows = conn.execute(
                "SELECT id, gap_key, resume_line_id, result, twin_change_id, resolved_at FROM gap_contests"
                " WHERE job_id = ? ORDER BY id",
                (job_id,),
            ).fetchall()
        return [dict(r) for r in rows]

    def line_key(self, line_id: int) -> tuple[int, int] | None:
        with self.ro() as conn:
            row = conn.execute(
                "SELECT artifact_id, line_no FROM resume_lines WHERE id = ?", (line_id,)
            ).fetchone()
        return (row["artifact_id"], row["line_no"]) if row else None
