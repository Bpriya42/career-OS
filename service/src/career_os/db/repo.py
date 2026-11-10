"""The only module that writes SQL (plan §19). Every method opens its own short connection (§8)."""

import json
import os
import sqlite3
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from career_os.db.connection import connect, transaction
from career_os.domain.dedupe import company_key, dup_key, norm_url
from career_os.domain.models import (
    ArtifactOut,
    Contact,
    ContactIn,
    ContactPatch,
    Job,
    JobDraft,
    JobPatch,
    JobSummary,
    RunOut,
    StageEvent,
)
from career_os.domain.routing import describe_review
from career_os.domain.settings import SCAN_DEFAULTS
from career_os.domain.steps import StepFacts, steps
from career_os.rules import Rules


class ConcurrentChange(Exception):
    """The job changed between the read and the write; the API turns this into 409."""


# API field → jobs column, for the fields a draft or a patch can set.
# Fresh-install model and effort per group (TP ADR-0023, §3.6); existing values are never overwritten.
GROUP_DEFAULTS = {
    "screening": ("claude-haiku-5-5", "low"),
    "research": ("claude-haiku-5-5", "medium"),
    "kit": ("claude-haiku-5-5", "medium"),
    "resume": ("claude-opus-5-5", "high"),
    "audit": ("claude-opus-5-5", "high"),
    "outreach": ("claude-haiku-5-5", "low"),
}

_JOB_FIELDS = {
    "title": "title",
    "company": "company",
    "location": "location",
    "workMode": "work_mode",
    "url": "url",
    "jdText": "jd_text",
    "salaryMin": "salary_min",
    "salaryMax": "salary_max",
    "salaryCurrency": "salary_currency",
    "postedAt": "posted_at",
    "postedAtDateOnly": "posted_at_date_only",
    "signals": "signals",
    "employmentType": "employment_type",
    "notes": "notes",
}
_NOT_NULL = {"title", "company", "location", "workMode", "url", "jdText", "postedAtDateOnly"}
_NOT_NULL |= {"signals", "employmentType", "notes"}
_RESCREEN_ON = {"title", "jdText", "signals"}  # FR-3: editing these in Queue re-queues screening

_CONTACT_FIELDS = {
    "name": "name",
    "title": "title",
    "company": "company",
    "profileUrl": "profile_url",
    "notes": "notes",
    "status": "status",
}


def _db_value(field: str, v: Any) -> Any:
    if v is None:
        return None
    if field == "postedAt":
        return (v if v.tzinfo else v.replace(tzinfo=UTC)).astimezone(UTC).isoformat()
    if field == "postedAtDateOnly":
        return int(v)
    if field == "url":
        return str(v)
    return v


def _json(v: str | None, default: Any) -> Any:
    return json.loads(v) if v else default


class Repo:
    def __init__(self, db_path: Path, lane_labels: dict[str, str] | None = None):
        self.db_path = db_path
        self.lane_labels = lane_labels or {}

    # ---------- jobs: reads ----------

    def get_job(self, job_id: int) -> sqlite3.Row | None:
        with connect(self.db_path) as conn:
            return conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()

    def get_job_model(self, job_id: int) -> Job | None:
        with connect(self.db_path) as conn:
            row = conn.execute(f"{_SUMMARY_SELECT} WHERE j.id = ?", (job_id,)).fetchone()
            if row is None:
                return None
            same = self._same_company_counts(conn)
            threshold = _threshold(conn)
        return Job.model_validate(_job_dict(row, same, self.lane_labels, threshold))

    def list_jobs(
        self,
        column: str | None = None,
        q: str | None = None,
        view: str = "all",
        import_status: str | None = None,
    ) -> list[JobSummary]:
        where: list[str] = []
        args: list[Any] = []
        if view in _VIEWS:
            where.append(_VIEWS[view])
        if import_status:
            where.append("j.import_status = ?")
            args.append(import_status)
        if column:
            where.append("j.column_key = ?")
            args.append(column)
        if q:
            where.append("(j.title LIKE ? OR j.company LIKE ? OR j.location LIKE ?)")
            args += [f"%{q}%"] * 3
        sql = (
            _SUMMARY_SELECT
            + (" WHERE " + " AND ".join(where) if where else "")
            + " ORDER BY j.captured_at DESC"
        )
        with connect(self.db_path) as conn:
            rows = conn.execute(sql, args).fetchall()
            same = self._same_company_counts(conn)
            threshold = _threshold(conn)
        return [JobSummary.model_validate(_job_dict(r, same, self.lane_labels, threshold)) for r in rows]

    def find_duplicates(self, url_norm: str, key: str) -> list[JobSummary]:
        with connect(self.db_path) as conn:
            rows = conn.execute(
                f"{_SUMMARY_SELECT} WHERE (j.url_norm != '' AND j.url_norm = ?) OR j.dup_key = ?"
                " ORDER BY j.id",
                (url_norm, key),
            ).fetchall()
            same = self._same_company_counts(conn)
            threshold = _threshold(conn)
        return [JobSummary.model_validate(_job_dict(r, same, self.lane_labels, threshold)) for r in rows]

    @staticmethod
    def _same_company_counts(conn: sqlite3.Connection) -> Counter[str]:
        """Open cards per normalised company, for "Also at {company}: N cards" (D12)."""
        return Counter(
            company_key(r["company"])
            for r in conn.execute("SELECT company FROM jobs WHERE closed_outcome IS NULL")
        )

    def stage_events(self, job_id: int) -> list[StageEvent]:
        with connect(self.db_path) as conn:
            rows = conn.execute("SELECT * FROM stage_events WHERE job_id = ? ORDER BY at, id", (job_id,))
            return [
                StageEvent(
                    id=r["id"],
                    fromColumn=r["from_column"],
                    toColumn=r["to_column"],
                    at=r["at"],
                    actor=r["actor"],
                    rejectionOutcome=r["rejection_outcome"],
                    closedOutcome=r["closed_outcome"],
                    reason=r["reason"],
                    note=r["note"],
                )
                for r in rows
            ]

    def job_artifacts(self, job_id: int) -> list[ArtifactOut]:
        with connect(self.db_path) as conn:
            rows = conn.execute(
                "SELECT id, kind, version, origin, created_at FROM artifacts WHERE job_id = ? ORDER BY id",
                (job_id,),
            )
            return [
                ArtifactOut(
                    id=r["id"],
                    kind=r["kind"],
                    version=r["version"],
                    origin=r["origin"],
                    createdAt=r["created_at"],
                )
                for r in rows
            ]

    def artifact_paths(self, job_id: int) -> list[dict[str, Any]]:
        """kind, version and path (relative to data/) of every artifact, oldest first."""
        with connect(self.db_path) as conn:
            rows = conn.execute(
                "SELECT kind, version, path FROM artifacts WHERE job_id = ? ORDER BY kind, version", (job_id,)
            )
            return [dict(r) for r in rows]

    def job_runs(self, job_id: int) -> list[RunOut]:
        with connect(self.db_path) as conn:
            rows = conn.execute(
                "SELECT id, kind, step, status, error, started_at, finished_at FROM pipeline_runs"
                " WHERE job_id = ? ORDER BY id",
                (job_id,),
            )
            return [
                RunOut(
                    id=r["id"],
                    kind=r["kind"],
                    step=r["step"],
                    status=r["status"],
                    error=r["error"],
                    startedAt=r["started_at"],
                    finishedAt=r["finished_at"],
                )
                for r in rows
            ]

    def has_ready_resume(self, job_id: int) -> bool:
        """`removed → to_apply` needs a resume whose last generation run succeeded (§7.8)."""
        with connect(self.db_path) as conn:
            run = conn.execute(
                "SELECT status FROM pipeline_runs WHERE job_id = ? AND kind = 'generation'"
                " ORDER BY id DESC LIMIT 1",
                (job_id,),
            ).fetchone()
            pdf = conn.execute(
                "SELECT 1 FROM artifacts WHERE job_id = ? AND kind = 'pdf' LIMIT 1", (job_id,)
            ).fetchone()
        return run is not None and run["status"] == "succeeded" and pdf is not None

    def next_job_id(self, status: str) -> int | None:
        with connect(self.db_path) as conn:
            row = conn.execute(
                "SELECT id FROM jobs WHERE processing_status = ? ORDER BY captured_at, id LIMIT 1", (status,)
            ).fetchone()
        return row["id"] if row else None

    # ---------- jobs: writes ----------

    def insert_job(self, draft: JobDraft, at: str) -> int:
        values = {col: _db_value(f, getattr(draft, f)) for f, col in _JOB_FIELDS.items() if f != "notes"}
        values["url"] = values["url"] or ""
        values |= {
            "url_norm": norm_url(values["url"]),
            "dup_key": dup_key(draft.company, draft.title, draft.location),
            "source": draft.source,
            "captured_at": at,
            "updated_at": at,
        }
        cols = ", ".join(values)
        marks = ", ".join("?" for _ in values)
        with connect(self.db_path) as conn, transaction(conn):
            job_id = conn.execute(
                f"INSERT INTO jobs ({cols}) VALUES ({marks})", tuple(values.values())
            ).lastrowid
            conn.execute(
                "INSERT INTO stage_events (job_id, from_column, to_column, at, actor, reason)"
                " VALUES (?, NULL, 'queue', ?, 'user', 'captured')",
                (job_id, at),
            )
        assert job_id is not None
        return job_id

    def update_job_fields(self, job_id: int, patch: JobPatch, at: str) -> None:
        data = patch.model_dump(exclude_unset=True)
        sets = {
            _JOB_FIELDS[f]: _db_value(f, v) for f, v in data.items() if not (v is None and f in _NOT_NULL)
        }
        if "url" in data:
            sets["url"] = sets.get("url") or ""
        with connect(self.db_path) as conn, transaction(conn):
            cur = conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
            if cur is None:
                raise ConcurrentChange(f"job {job_id} no longer exists")
            changed = {
                f for f in data if _JOB_FIELDS[f] in sets and cur[_JOB_FIELDS[f]] != sets[_JOB_FIELDS[f]]
            }
            if not sets:
                return
            merged = {k: sets.get(k, cur[k]) for k in ("company", "title", "location", "url")}
            sets |= {
                "url_norm": norm_url(merged["url"]),
                "dup_key": dup_key(merged["company"], merged["title"], merged["location"]),
                "updated_at": at,
            }
            if cur["column_key"] == "queue" and changed & _RESCREEN_ON:
                sets |= {
                    "processing_status": "awaiting_screening",
                    "status_detail": None,
                    "review_reasons": None,
                }
            cols = ", ".join(f"{k} = ?" for k in sets)
            conn.execute(f"UPDATE jobs SET {cols} WHERE id = ?", (*sets.values(), job_id))

    def move_job(
        self,
        job_id: int,
        src: str,
        dst: str,
        *,
        actor: str,
        rejection_outcome: str | None,
        note: str | None,
        at: str,
        reason: str | None = None,
        offer_outcome: str | None = None,
    ) -> None:
        with connect(self.db_path) as conn, transaction(conn):
            cur = conn.execute("SELECT column_key FROM jobs WHERE id = ?", (job_id,)).fetchone()
            if cur is None or cur["column_key"] != src:
                raise ConcurrentChange(f"job {job_id} is no longer in {src}")  # API turns this into 409
            sets: dict[str, Any] = {"column_key": dst, "updated_at": at}
            if dst == "rejected":
                sets |= {"rejection_outcome": rejection_outcome, "rejected_from": src}
            elif src == "rejected":  # reopen: history keeps the event
                sets |= {"rejection_outcome": None, "rejected_from": None}
            if dst == "offer":
                sets |= {"offer_outcome": offer_outcome or "pending", "offer_decided_at": None}
                if offer_outcome in ("accepted", "declined"):
                    sets["offer_decided_at"] = at
            elif dst == "interview" and src == "offer":  # reopened: the offer no longer stands
                sets |= {"offer_outcome": None, "offer_decided_at": None}
            if dst != "queue":
                sets["processing_status"] = "none" if dst != "to_apply" else "ready"
            else:  # re-screen / re-run (§7.8, FR-18)
                sets |= {
                    "processing_status": "awaiting_screening",
                    "status_detail": None,
                    "review_reasons": None,
                }
            if dst == "removed":
                sets |= {"removal_reason": reason, "removal_detail": note}
            cols = ", ".join(f"{k} = ?" for k in sets)
            conn.execute(f"UPDATE jobs SET {cols} WHERE id = ?", (*sets.values(), job_id))
            conn.execute(
                "INSERT INTO stage_events"
                " (job_id, from_column, to_column, at, actor, rejection_outcome, reason, note)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (job_id, src, dst, at, actor, rejection_outcome, reason, note),
            )

    def close_job(self, job_id: int, src: str, outcome: str, note: str | None, at: str) -> None:
        """D9: the card keeps its column and leaves the board for the Archive drawer."""
        with connect(self.db_path) as conn, transaction(conn):
            cur = conn.execute(
                "SELECT column_key, closed_outcome FROM jobs WHERE id = ?", (job_id,)
            ).fetchone()
            if cur is None or cur["column_key"] != src or cur["closed_outcome"] is not None:
                raise ConcurrentChange(f"job {job_id} is no longer open in {src}")
            self._close(conn, job_id, src, outcome, note, at)

    def set_offer(self, job_id: int, outcome: str, note: str | None, at: str) -> None:
        """TP 3.4 (007): accepted also closes the card (same transaction); declined stays open."""
        with connect(self.db_path) as conn, transaction(conn):
            cur = conn.execute(
                "SELECT column_key, closed_outcome FROM jobs WHERE id = ?", (job_id,)
            ).fetchone()
            if cur is None or cur["column_key"] != "offer" or cur["closed_outcome"] is not None:
                raise ConcurrentChange(f"job {job_id} is no longer an open offer")
            conn.execute(
                "UPDATE jobs SET offer_outcome = ?, offer_decided_at = ?, updated_at = ? WHERE id = ?",
                (outcome, None if outcome == "pending" else at, at, job_id),
            )
            if outcome == "accepted":
                self._close(conn, job_id, "offer", "accepted", note, at)

    @staticmethod
    def _close(
        conn: sqlite3.Connection, job_id: int, src: str, outcome: str, note: str | None, at: str
    ) -> None:
        conn.execute(
            "UPDATE jobs SET closed_outcome = ?, closed_at = ?, processing_status = 'none', updated_at = ?"
            " WHERE id = ?",
            (outcome, at, at, job_id),
        )
        conn.execute(
            "INSERT INTO stage_events"
            " (job_id, from_column, to_column, at, actor, closed_outcome, reason, note)"
            " VALUES (?, ?, ?, ?, 'user', ?, 'closed', ?)",
            (job_id, src, src, at, outcome, note),
        )

    def apply_import_status(self, job_id: int, status: str, at: str) -> None:
        """TP 4.3 mapping: write the stage events in order (reason import_status), clear the flag."""
        final, rejection, closed, offer = _IMPORT_MAP[status]
        with connect(self.db_path) as conn, transaction(conn):
            cur = conn.execute(
                "SELECT column_key, import_status, closed_outcome FROM jobs WHERE id = ?", (job_id,)
            ).fetchone()
            if cur is None or cur["import_status"] is None or cur["closed_outcome"] is not None:
                raise ConcurrentChange(f"job {job_id} is not an imported application with unknown status")
            col = cur["column_key"]
            if final == "removed":
                path = ["removed"]
            elif final == "rejected":
                path = [*_REJECT_PATH[rejection or "rejected_direct"], "rejected"]
            else:
                path = list(_LADDER[1 : _LADDER.index(final) + 1])
            if col in _LADDER:  # skip stages the card is already at or past
                path = [
                    t for t in path if t in ("rejected", "removed") or _LADDER.index(t) > _LADDER.index(col)
                ]
            sets: dict[str, Any] = {"import_status": None, "updated_at": at}
            src = col
            for dst in path:
                conn.execute(
                    "INSERT INTO stage_events"
                    " (job_id, from_column, to_column, at, actor, rejection_outcome, reason)"
                    " VALUES (?, ?, ?, ?, 'user', ?, 'import_status')",
                    (job_id, src, dst, at, rejection if dst == "rejected" else None),
                )
                src = dst
            if path:
                sets["column_key"] = src
            if src == "rejected":
                sets |= {"rejection_outcome": rejection, "rejected_from": path[-2] if len(path) > 1 else col}
            if src == "removed":
                sets |= {"removal_reason": "manual"}
            if offer:
                sets |= {"offer_outcome": offer, "offer_decided_at": at if offer != "pending" else None}
            cols = ", ".join(f"{k} = ?" for k in sets)
            conn.execute(f"UPDATE jobs SET {cols} WHERE id = ?", (*sets.values(), job_id))
            if closed:
                self._close(conn, job_id, src, closed, None, at)

    def insert_imported_job(
        self, draft: JobDraft, import_key: str, captured_at: str, resume_score: int | None
    ) -> int | None:
        """A past application from the Twin tracker (PL-D7). Returns None when `import_key` exists."""
        with connect(self.db_path) as conn, transaction(conn):
            if conn.execute("SELECT 1 FROM jobs WHERE import_key = ?", (import_key,)).fetchone():
                return None
            job_id = conn.execute(
                "INSERT INTO jobs (title, company, location, url, url_norm, dup_key, source, captured_at,"
                " column_key, processing_status, import_key, import_status, resume_score, updated_at)"
                " VALUES (?, ?, ?, '', '', ?, 'twin_import', ?, 'applied', 'none', ?, 'unknown', ?, ?)",
                (
                    draft.title,
                    draft.company,
                    draft.location,
                    dup_key(draft.company, draft.title, draft.location),
                    captured_at,
                    import_key,
                    resume_score,
                    captured_at,
                ),
            ).lastrowid
            conn.execute(
                "INSERT INTO stage_events (job_id, from_column, to_column, at, actor, reason)"
                " VALUES (?, NULL, 'applied', ?, 'user', 'import')",
                (job_id, captured_at),
            )
        assert job_id is not None
        return job_id

    def import_keys(self) -> set[str]:
        with connect(self.db_path) as conn:
            return {r[0] for r in conn.execute("SELECT import_key FROM jobs WHERE import_key IS NOT NULL")}

    def latest_generation_run_uid(self, job_id: int) -> str | None:
        with connect(self.db_path) as conn:
            row = conn.execute(
                "SELECT run_uid FROM pipeline_runs WHERE job_id = ? AND kind = 'generation'"
                " AND status = 'succeeded' ORDER BY id DESC LIMIT 1",
                (job_id,),
            ).fetchone()
        return row["run_uid"] if row else None

    def claim(self, job_id: int, from_status: str, to_status: str) -> bool:
        """Move a job from one status to the next only if it is still there: one worker per job."""
        with connect(self.db_path) as conn:
            n = conn.execute(
                "UPDATE jobs SET processing_status = ?, status_detail = NULL, updated_at = ?"
                " WHERE id = ? AND processing_status = ?",
                (to_status, datetime.now(UTC).isoformat(), job_id, from_status),
            ).rowcount
        return n == 1

    def set_status(self, job_id: int, status: str, detail: str | None = None) -> None:
        with connect(self.db_path) as conn:
            conn.execute(
                "UPDATE jobs SET processing_status = ?, status_detail = ?, updated_at = ? WHERE id = ?",
                (status, detail, datetime.now(UTC).isoformat(), job_id),
            )

    # ---------- review actions (FR-18a, D17) ----------

    def approve_review(self, job_id: int, at: str) -> None:
        """Needs review → awaiting_generation; the reasons are cleared.

        A senior title held before screening has no score yet: approving it screens the job, once.
        """
        with connect(self.db_path) as conn:
            n = conn.execute(
                "UPDATE jobs SET review_reasons = NULL, status_detail = NULL, updated_at = ?,"
                " title_review_approved = CASE WHEN fit_total IS NULL"
                "   AND review_reasons LIKE '%gate_unclear:seniority_title:%' THEN 1"
                "   ELSE title_review_approved END,"
                " processing_status = CASE WHEN fit_total IS NULL"
                "   AND review_reasons LIKE '%gate_unclear:seniority_title:%' THEN 'awaiting_screening'"
                "   ELSE 'awaiting_generation' END"
                " WHERE id = ? AND processing_status = 'needs_review'",
                (at, job_id),
            ).rowcount
        if n == 0:
            raise ConcurrentChange(f"job {job_id} is not awaiting review")

    def override_gate(self, job_id: int, note: str | None, at: str) -> None:
        """Generate anyway: Removed (gate_failed) → Queue, awaiting_generation, gate_override = 1."""
        with connect(self.db_path) as conn, transaction(conn):
            cur = conn.execute(
                "SELECT column_key, removal_reason FROM jobs WHERE id = ?", (job_id,)
            ).fetchone()
            if cur is None or cur["column_key"] != "removed" or cur["removal_reason"] != "gate_failed":
                raise ConcurrentChange(f"job {job_id} is not removed by a gate")
            conn.execute(
                "UPDATE jobs SET column_key = 'queue', processing_status = 'awaiting_generation',"
                " status_detail = NULL, review_reasons = NULL, gate_override = 1, updated_at = ?"
                " WHERE id = ?",
                (at, job_id),
            )
            conn.execute(
                "INSERT INTO stage_events (job_id, from_column, to_column, at, actor, reason, note)"
                " VALUES (?, 'removed', 'queue', ?, 'user', 'gate_override', ?)",
                (job_id, at, note),
            )

    def retry_target(self, job_id: int) -> str | None:
        """The status Retry returns a failed job to (plan §9.4), or None when Retry does not apply."""
        job = self.get_job(job_id)
        if job is None:
            return None
        status = job["processing_status"]
        if status == "screening_failed":
            return "awaiting_screening"
        if status in ("generation_failed", "needs_attention"):
            return "awaiting_generation"
        if status == "spend_cap_reached":
            with connect(self.db_path) as conn:
                run = conn.execute(
                    "SELECT kind FROM pipeline_runs WHERE job_id = ? ORDER BY id DESC LIMIT 1", (job_id,)
                ).fetchone()
            return "awaiting_generation" if run and run["kind"] != "screening" else "awaiting_screening"
        return None

    def retry(self, job_id: int, from_status: str, to_status: str, at: str) -> None:
        with connect(self.db_path) as conn:
            n = conn.execute(
                "UPDATE jobs SET processing_status = ?, status_detail = NULL, updated_at = ?"
                " WHERE id = ? AND processing_status = ?",
                (to_status, at, job_id, from_status),
            ).rowcount
        if n == 0:
            raise ConcurrentChange(f"job {job_id} changed; reload and retry")

    # ---------- pipeline runs (§9.6) ----------

    def start_run(self, job_id: int, kind: str) -> int:
        with connect(self.db_path) as conn:
            run_id = conn.execute(
                "INSERT INTO pipeline_runs (job_id, kind, status, started_at) VALUES (?, ?, 'running', ?)",
                (job_id, kind, datetime.now(UTC).isoformat()),
            ).lastrowid
        assert run_id is not None
        return run_id

    def start_generation_run(
        self, job_id: int, kind: str = "generation", seed: dict[str, Any] | None = None
    ) -> int:
        """A new generation (or section regeneration) run. When the previous run of that kind failed or was
        paused (Retry) and was for the same request (`seed`), its completed step outputs are carried over so
        those steps are not paid for again (§9.6, architecture §12)."""
        seed = seed or {}
        with connect(self.db_path) as conn, transaction(conn):
            prev = conn.execute(
                "SELECT status, outputs, profile_hashes FROM pipeline_runs"
                " WHERE job_id = ? AND kind = ? ORDER BY id DESC LIMIT 1",
                (job_id, kind),
            ).fetchone()
            prev_out = _json(prev["outputs"], {}) if prev is not None else {}
            carry = (
                prev is not None
                and prev["status"] in ("failed", "paused")
                and all(prev_out.get(k) == v for k, v in seed.items())
            )
            outputs = prev["outputs"] if carry else (json.dumps(seed) if seed else None)
            run_id = conn.execute(
                "INSERT INTO pipeline_runs (job_id, kind, status, outputs, profile_hashes, started_at)"
                " VALUES (?, ?, 'running', ?, ?, ?)",
                (
                    job_id,
                    kind,
                    outputs,
                    prev["profile_hashes"] if carry else None,
                    datetime.now(UTC).isoformat(),
                ),
            ).lastrowid
        assert run_id is not None
        return run_id

    def set_run_uid(self, run_id: int, uid: str) -> None:
        with connect(self.db_path) as conn:
            conn.execute("UPDATE pipeline_runs SET run_uid = ? WHERE id = ?", (uid, run_id))

    def set_run_step(self, run_id: int, step: str) -> None:
        with connect(self.db_path) as conn:
            conn.execute("UPDATE pipeline_runs SET step = ? WHERE id = ?", (step, run_id))

    def get_run_outputs(self, run_id: int) -> dict[str, Any]:
        with connect(self.db_path) as conn:
            row = conn.execute("SELECT outputs FROM pipeline_runs WHERE id = ?", (run_id,)).fetchone()
        return _json(row["outputs"] if row else None, {})

    def save_run_outputs(self, run_id: int, outputs: dict[str, Any]) -> None:
        with connect(self.db_path) as conn:
            conn.execute("UPDATE pipeline_runs SET outputs = ? WHERE id = ?", (json.dumps(outputs), run_id))

    def save_profile_hashes(self, run_id: int, opened: dict[str, str]) -> None:
        with connect(self.db_path) as conn, transaction(conn):
            row = conn.execute("SELECT profile_hashes FROM pipeline_runs WHERE id = ?", (run_id,)).fetchone()
            merged = _json(row["profile_hashes"] if row else None, {}) | opened
            conn.execute(
                "UPDATE pipeline_runs SET profile_hashes = ? WHERE id = ?", (json.dumps(merged), run_id)
            )

    def finish_run(self, run_id: int, status: str, error: str | None = None) -> None:
        with connect(self.db_path) as conn:
            conn.execute(
                "UPDATE pipeline_runs SET status = ?, error = ?, finished_at = ? WHERE id = ?",
                (status, error, datetime.now(UTC).isoformat(), run_id),
            )

    def apply_screening(self, job_id: int, *, lane, report, score, route, at: datetime) -> bool:
        """Write the whole screening outcome in one transaction (§10.4).

        Skipped (returns False) when the job left `screening` meanwhile: the user edited it (re-queued)
        or moved it, and a stale result must not overwrite that.
        """
        ts = at.isoformat()
        gates = [
            {
                "gate": g.gate,
                "outcome": g.outcome,
                "category": g.category,
                "evidenceLine": g.evidence_line,
                "decidedBy": g.decided_by,
                "note": g.note,
            }
            for g in report.gates
        ]
        flags = [{"kind": f.kind, "detail": f.detail} for f in report.flags]
        breakdown = screening_breakdown(score) if score is not None else None
        sets: dict[str, Any] = {
            "lane_primary": lane.primary,
            "lane_secondary": lane.secondary,
            "gate_results": json.dumps(gates),
            "soft_flags": json.dumps(flags),
            "fit_total": score.capability.low if score is not None else None,
            "fit_high": score.capability.high if score is not None else None,
            "fit_breakdown": json.dumps(breakdown) if breakdown else None,
            "updated_at": ts,
        }
        if route.to == "removed":
            sets |= {
                "column_key": "removed",
                "processing_status": "none",
                "status_detail": None,
                "review_reasons": None,
                "removal_reason": route.reason,
                "removal_detail": route.detail,
            }
        elif route.to == "review":
            sets |= {
                "processing_status": "needs_review",
                "status_detail": describe_review(route.review_reasons),
                "review_reasons": json.dumps(route.review_reasons),
            }
        else:
            sets |= {
                "processing_status": "awaiting_generation",
                "status_detail": None,
                "review_reasons": None,
            }
        cols = ", ".join(f"{k} = ?" for k in sets)
        with connect(self.db_path) as conn, transaction(conn):
            n = conn.execute(
                f"UPDATE jobs SET {cols}"
                " WHERE id = ? AND processing_status = 'screening' AND column_key = 'queue'",
                (*sets.values(), job_id),
            ).rowcount
            if n and route.to == "removed":
                conn.execute(
                    "INSERT INTO stage_events (job_id, from_column, to_column, at, actor, reason, note)"
                    " VALUES (?, 'queue', 'removed', ?, 'system', ?, ?)",
                    (job_id, ts, route.reason, route.detail),
                )
        return bool(n)

    # ---------- generation (§10.5) ----------

    def assign_stem(self, job_id: int, base: str, taken_on_disk) -> str:
        """The job's stem, assigned once: `base`, or `base_2`, `base_3`… when another job (or a folder on disk
        that no job owns) already has it (§7.10)."""
        with connect(self.db_path) as conn, transaction(conn):
            cur = conn.execute("SELECT stem FROM jobs WHERE id = ?", (job_id,)).fetchone()
            if cur is not None and cur["stem"]:
                return cur["stem"]
            n, stem = 1, base
            while conn.execute(
                "SELECT 1 FROM jobs WHERE stem = ? AND id != ?", (stem, job_id)
            ).fetchone() or taken_on_disk(stem):
                n += 1
                stem = f"{base}_{n}"
            conn.execute("UPDATE jobs SET stem = ? WHERE id = ?", (stem, job_id))
        return stem

    def remove_generating(self, job_id: int, reason: str, detail: str, at: str) -> None:
        """Kit-step gate failure (A.2 stop condition): Queue → Removed with the GATE FAILED line."""
        with connect(self.db_path) as conn, transaction(conn):
            n = conn.execute(
                "UPDATE jobs SET column_key = 'removed', processing_status = 'none', status_detail = NULL,"
                " removal_reason = ?, removal_detail = ?, updated_at = ?"
                " WHERE id = ? AND column_key = 'queue' AND processing_status = 'generating'",
                (reason, detail, at, job_id),
            ).rowcount
            if n:
                conn.execute(
                    "INSERT INTO stage_events (job_id, from_column, to_column, at, actor, reason, note)"
                    " VALUES (?, 'queue', 'removed', ?, 'system', ?, ?)",
                    (job_id, at, reason, detail),
                )

    _OUTCOME_COLS = frozenset({"truthfulness", "resume_score", "keyword_coverage"})

    def finish_generation(self, job_id: int, status: str, detail: str | None, **cols: Any) -> bool:
        """End of a generation attempt that did not reach To Apply (needs_attention). Written only while the
        job is still generating in Queue, so a card the user moved meanwhile is left alone."""
        assert set(cols) <= self._OUTCOME_COLS
        sets = {"processing_status": status, "status_detail": detail, **cols}
        sets["updated_at"] = datetime.now(UTC).isoformat()
        with connect(self.db_path) as conn:
            n = conn.execute(
                f"UPDATE jobs SET {', '.join(f'{k} = ?' for k in sets)}"
                " WHERE id = ? AND processing_status = 'generating' AND column_key = 'queue'",
                (*sets.values(), job_id),
            ).rowcount
        return bool(n)

    def finalize_ready(self, job_id: int, resume_score: int, keyword_coverage: int, at: str) -> bool:
        """Truthful and at or above the send threshold: Queue → To Apply, status ready (§10.5 finalize)."""
        with connect(self.db_path) as conn, transaction(conn):
            n = conn.execute(
                "UPDATE jobs SET column_key = 'to_apply', processing_status = 'ready', status_detail = NULL,"
                " truthfulness = 'PASS', resume_score = ?, keyword_coverage = ?, updated_at = ?"
                " WHERE id = ? AND column_key = 'queue' AND processing_status = 'generating'",
                (resume_score, keyword_coverage, at, job_id),
            ).rowcount
            if n:
                conn.execute(
                    "INSERT INTO stage_events (job_id, from_column, to_column, at, actor, reason)"
                    " VALUES (?, 'queue', 'to_apply', ?, 'system', 'generated')",
                    (job_id, at),
                )
        return bool(n)

    # ---------- card: verdict, outlook, access badge, first move (§7.6, D16) ----------

    def save_card(
        self,
        job_id: int,
        *,
        verdict: str,
        outlook_band: str,
        inputs: dict,
        view: dict,
        company_type: str,
        first_move: dict,
        referral_helpful: bool,
    ) -> None:
        with connect(self.db_path) as conn:
            conn.execute(
                "UPDATE jobs SET verdict = ?, likelihood_band = ?, likelihood_total = NULL,"
                " likelihood_json = ?, company_type = ?, first_move = ?, referral_first = ?,"
                " keyword_coverage = ?, updated_at = ? WHERE id = ?",
                (
                    verdict,
                    outlook_band,
                    json.dumps({"inputs": inputs, "view": view}),
                    company_type,
                    json.dumps(first_move),
                    int(referral_helpful),
                    inputs.get("coverage_pct"),
                    datetime.now(UTC).isoformat(),
                    job_id,
                ),
            )

    def card_inputs(self, job_id: int) -> dict | None:
        job = self.get_job(job_id)
        stored = _json(job["likelihood_json"] if job else None, None)
        return stored.get("inputs") if isinstance(stored, dict) else None

    def jobs_for_contact(self, contact_id: int) -> list[int]:
        """Jobs whose card depends on this contact: linked to it, or at its company (§9.5)."""
        contact = self.get_contact(contact_id)
        with connect(self.db_path) as conn:
            ids = [
                r["job_id"]
                for r in conn.execute("SELECT job_id FROM job_contacts WHERE contact_id = ?", (contact_id,))
            ]
            if contact and contact.company:
                key = company_key(contact.company)
                ids += [
                    r["id"]
                    for r in conn.execute("SELECT id, company FROM jobs")
                    if company_key(r["company"]) == key
                ]
        return list(dict.fromkeys(ids))

    def add_artifact(self, job_id: int, kind: str, path: str, origin: str, sha256: str, at: str) -> int:
        """Record one artifact version; returns the version number (1, 2, …) for that kind."""
        with connect(self.db_path) as conn, transaction(conn):
            row = conn.execute(
                "SELECT COALESCE(MAX(version), 0) AS v FROM artifacts WHERE job_id = ? AND kind = ?",
                (job_id, kind),
            ).fetchone()
            version = int(row["v"]) + 1
            conn.execute(
                "INSERT INTO artifacts (job_id, kind, version, path, origin, sha256, created_at)"
                " VALUES (?, ?, ?, ?, ?, ?, ?)",
                (job_id, kind, version, path, origin, sha256, at),
            )
        return version

    def current_artifacts(self, job_id: int) -> dict[str, dict[str, Any]]:
        """The current (highest) version of each artifact kind: version, path (relative to data/), origin."""
        with connect(self.db_path) as conn:
            rows = conn.execute(
                "SELECT kind, version, path, origin FROM artifacts a WHERE job_id = ? AND version ="
                " (SELECT MAX(version) FROM artifacts b WHERE b.job_id = a.job_id AND b.kind = a.kind)",
                (job_id,),
            ).fetchall()
        return {r["kind"]: dict(r) for r in rows}

    def set_artifact_path(self, job_id: int, kind: str, version: int, path: str) -> None:
        """A version moved into .versions/ (plan §8): its row follows the file."""
        with connect(self.db_path) as conn:
            conn.execute(
                "UPDATE artifacts SET path = ? WHERE job_id = ? AND kind = ? AND version = ?",
                (path, job_id, kind, version),
            )

    # ---------- manual edit (§11.5) and regenerate (FR-15) ----------

    def save_edit_result(
        self, job_id: int, *, resume_score: int, truthfulness: str, banner: str | None, promote: bool, at: str
    ) -> None:
        """Store the re-check of a manual edit. The card is never demoted (FR-14): a card in To Apply stays
        there with the banner. `promote` moves a Queue card that needed attention to To Apply, because the
        edited resume is now truthful and at or above the threshold."""
        with connect(self.db_path) as conn, transaction(conn):
            if promote:
                n = conn.execute(
                    "UPDATE jobs SET column_key = 'to_apply', processing_status = 'ready',"
                    " status_detail = NULL, truthfulness = ?, resume_score = ?, updated_at = ?"
                    " WHERE id = ? AND column_key = 'queue' AND processing_status = 'needs_attention'",
                    (truthfulness, resume_score, at, job_id),
                ).rowcount
                if n:
                    conn.execute(
                        "INSERT INTO stage_events (job_id, from_column, to_column, at, actor, reason)"
                        " VALUES (?, 'queue', 'to_apply', ?, 'user', 'manual_edit')",
                        (job_id, at),
                    )
                    return
            conn.execute(
                "UPDATE jobs SET truthfulness = ?, resume_score = ?, status_detail = ?, updated_at = ?"
                " WHERE id = ?",
                (truthfulness, resume_score, banner, at, job_id),
            )

    def request_regeneration(self, job_id: int, request: str, at: str) -> bool:
        """FR-15: To Apply → Queue (a user re-run) or stay in Queue; `awaiting_generation` with the request
        ('all' or a section name) the worker reads. False when the job changed meanwhile."""
        with connect(self.db_path) as conn, transaction(conn):
            row = conn.execute(
                "SELECT column_key, processing_status FROM jobs WHERE id = ?", (job_id,)
            ).fetchone()
            if row is None or row["processing_status"] in ("awaiting_generation", "generating"):
                return False
            conn.execute(
                "UPDATE jobs SET column_key = 'queue', processing_status = 'awaiting_generation',"
                " status_detail = NULL, regenerate_request = ?, updated_at = ? WHERE id = ?",
                (request, at, job_id),
            )
            if row["column_key"] != "queue":
                conn.execute(
                    "INSERT INTO stage_events (job_id, from_column, to_column, at, actor, reason)"
                    " VALUES (?, ?, 'queue', ?, 'user', ?)",
                    (job_id, row["column_key"], at, f"regenerate:{request}"),
                )
        return True

    def clear_regeneration(self, job_id: int) -> None:
        with connect(self.db_path) as conn:
            conn.execute("UPDATE jobs SET regenerate_request = NULL WHERE id = ?", (job_id,))

    def run_status(self, run_id: int) -> str | None:
        with connect(self.db_path) as conn:
            row = conn.execute("SELECT status FROM pipeline_runs WHERE id = ?", (run_id,)).fetchone()
        return row["status"] if row else None

    def last_outputs_with(self, job_id: int, kind: str, key: str) -> dict[str, Any] | None:
        """Outputs of the newest run of `kind` that stored step `key` (a section regeneration reuses it)."""
        with connect(self.db_path) as conn:
            rows = conn.execute(
                "SELECT outputs FROM pipeline_runs WHERE job_id = ? AND kind = ? ORDER BY id DESC",
                (job_id, kind),
            ).fetchall()
        for r in rows:
            out = _json(r["outputs"], {})
            if key in out:
                return out
        return None

    # ---------- spend (§10.1a) ----------

    def month_spend(self, now: datetime | None = None) -> tuple[float, int]:
        """(USD, calls) since the first of the current month, UTC."""
        start = (now or datetime.now(UTC)).replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        with connect(self.db_path) as conn:
            row = conn.execute(
                "SELECT COALESCE(SUM(cost_usd), 0) AS usd, COUNT(*) AS n FROM llm_calls"
                " WHERE at >= ? AND status != 'cap_blocked'",
                (start.isoformat(),),
            ).fetchone()
        return float(row["usd"]), int(row["n"])

    def month_spend_usd(self) -> float:
        return self.month_spend()[0]

    def month_spend_breakdown(self, now: datetime | None = None) -> list[dict[str, Any]]:
        """Month-to-date spend per step (`llm_calls.purpose`) and model, most expensive first."""
        start = (now or datetime.now(UTC)).replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        with connect(self.db_path) as conn:
            rows = conn.execute(
                "SELECT purpose, provider, model, COUNT(*) AS calls, SUM(cost_usd) AS usd FROM llm_calls"
                " WHERE at >= ? AND status != 'cap_blocked'"
                " GROUP BY purpose, provider, model ORDER BY usd DESC, purpose, model",
                (start.isoformat(),),
            ).fetchall()
        return [dict(r) for r in rows]

    def resume_spend_capped(self, at: str) -> int:
        """Jobs paused by the monthly cap go back to the step they were paused in (raised cap, §20)."""
        with connect(self.db_path) as conn:
            ids = [
                r["id"]
                for r in conn.execute("SELECT id FROM jobs WHERE processing_status = 'spend_cap_reached'")
            ]
        resumed = 0
        for job_id in ids:
            target = self.retry_target(job_id)
            if target is None:
                continue
            try:
                self.retry(job_id, "spend_cap_reached", target, at)
            except ConcurrentChange:  # the user retried or moved it meanwhile
                continue
            resumed += 1
        return resumed

    # ---------- funnel (§9.7) ----------

    def funnel(
        self,
        *,
        date_from: str | None = None,
        date_to: str | None = None,
        source: str | None = None,
        lane: str | None = None,
        company: str | None = None,
    ) -> dict[str, Any]:
        """Counts from `stage_events`, so reopened or moved cards still count where they have been.

        Dates are inclusive calendar days (UTC) compared on the first 10 characters of `at`.
        """
        p = {
            "from": date_from or "0000-01-01",
            "to": date_to or "9999-12-31",
            "source": source or None,
            "lane": lane or None,
            "company": company or None,
        }
        jobs_filter = (
            " AND j.import_status IS NULL"  # imported rows with unknown status are not counted
            " AND (:source IS NULL OR j.source = :source)"
            " AND (:lane IS NULL OR j.lane_primary = :lane)"
            " AND (:company IS NULL OR j.company = :company)"
        )
        events = (
            " FROM stage_events se JOIN jobs j ON j.id = se.job_id"
            " WHERE substr(se.at, 1, 10) BETWEEN :from AND :to" + jobs_filter
        )
        with connect(self.db_path) as conn:
            reached = dict(
                conn.execute(
                    "SELECT se.to_column, COUNT(DISTINCT se.job_id)" + events + " GROUP BY se.to_column", p
                ).fetchall()
            )
            rejected = dict(
                conn.execute(
                    "SELECT se.rejection_outcome, COUNT(*)"
                    + events
                    + " AND se.to_column = 'rejected' GROUP BY se.rejection_outcome",
                    p,
                ).fetchall()
            )
            removed = dict(
                conn.execute(
                    "SELECT se.reason, COUNT(*)"
                    + events
                    + " AND se.to_column = 'removed' GROUP BY se.reason",
                    p,
                ).fetchall()
            )
            closed = dict(
                conn.execute(
                    "SELECT se.closed_outcome, COUNT(*)"
                    + events
                    + " AND se.closed_outcome IS NOT NULL GROUP BY se.closed_outcome",
                    p,
                ).fetchall()
            )
            offers = dict(
                conn.execute(
                    "SELECT j.offer_outcome, COUNT(DISTINCT j.id)"
                    + events
                    + " AND se.to_column = 'offer' AND j.offer_outcome IS NOT NULL GROUP BY j.offer_outcome",
                    p,
                ).fetchall()
            )
            borderline = conn.execute(
                "SELECT COUNT(*) FROM jobs j WHERE j.processing_status = 'needs_review'"
                " AND j.closed_outcome IS NULL" + jobs_filter,
                p,
            ).fetchone()[0]
            options = {
                "sources": [r[0] for r in conn.execute("SELECT DISTINCT source FROM jobs ORDER BY source")],
                "lanes": [
                    r[0]
                    for r in conn.execute(
                        "SELECT DISTINCT lane_primary FROM jobs WHERE lane_primary IS NOT NULL"
                        " ORDER BY lane_primary"
                    )
                ],
                "companies": [
                    r[0]
                    for r in conn.execute("SELECT DISTINCT company FROM jobs ORDER BY company COLLATE NOCASE")
                ],
            }
        return {
            "reached": reached,
            "rejected": rejected,
            "removed": removed,
            "closed": closed,
            "offers": offers,
            "borderlineAwaiting": borderline,
            "options": options | {"laneLabels": {k: self.lane_labels.get(k, k) for k in options["lanes"]}},
        }

    # ---------- start-up ----------

    def fail_orphaned_runs(self) -> None:
        """Runs left 'running' by a crash become failed; their jobs become *_failed (§9.6)."""
        now = datetime.now(UTC).isoformat()
        with connect(self.db_path) as conn, transaction(conn):
            conn.execute(
                "UPDATE pipeline_runs SET status = 'failed', error = 'service restarted', finished_at = ?"
                " WHERE status = 'running'",
                (now,),
            )
            for status, failed in (("screening", "screening_failed"), ("generating", "generation_failed")):
                conn.execute(
                    "UPDATE jobs SET processing_status = ?, status_detail = 'service restarted',"
                    " updated_at = ? WHERE processing_status = ?",
                    (failed, now, status),
                )

    # ---------- settings ----------

    def settings(self) -> dict[str, str]:
        with connect(self.db_path) as conn:
            return {r["key"]: r["value"] for r in conn.execute("SELECT key, value FROM settings")}

    def update_settings(self, changes: dict[str, str]) -> None:
        with connect(self.db_path) as conn, transaction(conn):
            conn.executemany(
                "INSERT INTO settings (key, value) VALUES (?, ?)"
                " ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                list(changes.items()),
            )

    def ensure_default_settings(self, rules: Rules) -> None:
        s = rules.scoring
        defaults: dict[str, Any] = {
            "fit.passCutoff": s.routing.passCutoff,
            "fit.reviewBandFloor": s.routing.reviewBandFloor,
            "resume.sendThreshold": s.resume.sendThreshold,
            "verdict.freshPostingHours": s.verdict.freshPostingHours,
            "spend.monthlyCapUsd": 15,
            "twin.root": os.environ.get("TWIN_ROOT", ""),
            "twin.gitCommit": "true",
            "ui.underTheHood": "false",
            "dev.enabled": "false",
            "obs.payloadRetentionDays": 90,
            "obs.logRetentionDays": 30,
            "obs.eventsRetentionDays": 180,
            "obs.logMaxMb": 20,
            "obs.maxDiskMb": 500,
            "insights.minGroupSize": 20,
        }
        defaults |= SCAN_DEFAULTS
        for group, (model, effort) in GROUP_DEFAULTS.items():
            defaults |= {f"provider.{group}": "anthropic", f"model.{group}": model, f"effort.{group}": effort}
        with connect(self.db_path) as conn, transaction(conn):
            conn.executemany(
                "INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)",
                [(k, str(v)) for k, v in defaults.items()],
            )

    # ---------- contacts (FR-7, FR-8) ----------

    def list_contacts(self, company: str | None = None) -> list[Contact]:
        with connect(self.db_path) as conn:
            rows = conn.execute("SELECT * FROM contacts ORDER BY name, id").fetchall()
        out = [_contact(r) for r in rows]
        if company:
            out = [c for c in out if company_key(c.company) == company_key(company)]
        return out

    def get_contact(self, contact_id: int) -> Contact | None:
        with connect(self.db_path) as conn:
            row = conn.execute("SELECT * FROM contacts WHERE id = ?", (contact_id,)).fetchone()
        return _contact(row) if row else None

    def insert_contact(self, c: ContactIn, at: str) -> int:
        values = {col: getattr(c, f) for f, col in _CONTACT_FIELDS.items()} | {
            "created_at": at,
            "updated_at": at,
        }
        cols = ", ".join(values)
        marks = ", ".join("?" for _ in values)
        with connect(self.db_path) as conn:
            cid = conn.execute(
                f"INSERT INTO contacts ({cols}) VALUES ({marks})", tuple(values.values())
            ).lastrowid
        assert cid is not None
        return cid

    def update_contact(self, contact_id: int, patch: ContactPatch, at: str) -> None:
        sets = {
            _CONTACT_FIELDS[f]: v for f, v in patch.model_dump(exclude_unset=True).items() if v is not None
        }
        sets["updated_at"] = at
        cols = ", ".join(f"{k} = ?" for k in sets)
        with connect(self.db_path) as conn:
            conn.execute(f"UPDATE contacts SET {cols} WHERE id = ?", (*sets.values(), contact_id))

    def delete_contact(self, contact_id: int) -> None:
        with connect(self.db_path) as conn:
            conn.execute("DELETE FROM contacts WHERE id = ?", (contact_id,))

    def link_contact(self, job_id: int, contact_id: int) -> None:
        with connect(self.db_path) as conn:
            conn.execute(
                "INSERT OR IGNORE INTO job_contacts (job_id, contact_id) VALUES (?, ?)", (job_id, contact_id)
            )

    def unlink_contact(self, job_id: int, contact_id: int) -> None:
        with connect(self.db_path) as conn:
            conn.execute("DELETE FROM job_contacts WHERE job_id = ? AND contact_id = ?", (job_id, contact_id))

    def contacts_for_job(self, job_id: int) -> list[Contact]:
        with connect(self.db_path) as conn:
            rows = conn.execute(
                "SELECT c.* FROM contacts c JOIN job_contacts jc ON jc.contact_id = c.id"
                " WHERE jc.job_id = ? ORDER BY c.name, c.id",
                (job_id,),
            ).fetchall()
        return [_contact(r) for r in rows]

    def contact_statuses_for(self, job_id: int) -> list[str]:
        """Linked contacts plus contacts whose company matches the job's (§9.5)."""
        job = self.get_job(job_id)
        if job is None:
            return []
        linked = {c.id: c.status for c in self.contacts_for_job(job_id)}
        same = {c.id: c.status for c in self.list_contacts(job["company"])}
        return list((same | linked).values())


def screening_breakdown(score) -> dict[str, Any]:
    """The stored scoring v2 record: capability range, the checked evidence map, and preferences."""
    cap, a, pref = score.capability, score.assessment, score.preferences

    def req(i) -> dict[str, Any]:
        return {
            "requirement": i.requirement,
            "importance": i.importance,
            "label": i.label,
            "jdQuote": i.jd_quote,
            "provingQuote": i.proving_quote if i.proof_file else None,
            "proofFile": i.proof_file,
            "gapNote": i.gap_note,
            "note": i.note,
        }

    return {
        "version": "v2",
        "policyVersion": score.policy_version,
        "rulesVersion": score.rules_version,
        "total": cap.low,
        "high": cap.high,
        "insufficient": cap.insufficient,
        "thin": cap.thin,
        "criteria": [
            {
                "key": c.key,
                "label": c.label,
                "points": c.low,
                "high": c.high,
                "max": c.max,
                "justification": c.justification,
            }
            for c in cap.criteria
        ],
        "counts": cap.counts,
        "requirements": [req(i) for i in a.scored + a.preferred],
        "droppedRequirements": [d.requirement for d in a.dropped],
        "duplicates": a.duplicates,
        "preferences": [
            {
                "key": p.key,
                "label": p.label,
                "rating": p.rating,
                "points": p.points,
                "max": p.max,
                "justification": p.justification,
            }
            for p in pref.items
        ],
        "preferenceScore": pref.score,
        "preferenceMax": pref.max,
    }


def _breakdown(raw: str | None) -> dict[str, Any] | None:
    """Rows scored before v2 have no version: they keep their old criteria, labelled v1."""
    b = _json(raw, None)
    if b is not None:
        b.setdefault("version", "v1")
    return b


def _card_view(raw: str | None) -> dict[str, Any] | None:
    stored = _json(raw, None)
    return stored.get("view") if isinstance(stored, dict) else None


_SUMMARY_SELECT = (
    "SELECT j.*, (SELECT COUNT(*) FROM job_contacts jc WHERE jc.job_id = j.id) AS contact_count,"
    " (SELECT MIN(se.at) FROM stage_events se WHERE se.job_id = j.id AND se.to_column = 'applied')"
    " AS applied_at FROM jobs j"
)

_VIEWS = {
    "in_progress": "j.column_key IN ('queue','to_apply') AND j.closed_outcome IS NULL",
    "applied": "j.column_key IN ('applied','screening','interview','offer') AND j.closed_outcome IS NULL",
    "board": "(j.closed_outcome IS NULL OR j.column_key IN ('rejected','offer'))",
}
DEFAULT_SEND_THRESHOLD = 85

# ImportedStatus → (ladder stage to walk to, final column, rejection outcome, closed outcome, offer outcome)
_LADDER = ("applied", "screening", "interview", "offer")
_IMPORT_MAP: dict[str, tuple[str, str | None, str | None, str | None]] = {
    # status: (final column, rejection_outcome, closed_outcome, offer_outcome)
    "Not applied": ("removed", None, None, None),
    "Applied": ("applied", None, None, None),
    "Screen": ("screening", None, None, None),
    "Interview": ("interview", None, None, None),
    "Offer": ("offer", None, None, "pending"),
    "Accepted": ("offer", None, "accepted", "accepted"),
    "Rejected - no response": ("rejected", "rejected_direct", None, None),
    "Rejected after screen": ("rejected", "rejected_after_screen", None, None),
    "Rejected after interview": ("rejected", "rejected_after_interview", None, None),
    "Closed - business needs": ("applied", None, "closed_business_needs", None),
    "Withdrew": ("applied", None, "withdrew", None),
    "Skipped": ("removed", None, None, None),
}
_REJECT_PATH = {
    "rejected_direct": (),
    "rejected_after_screen": ("screening",),
    "rejected_after_interview": ("screening", "interview"),
}


def _threshold(conn: sqlite3.Connection) -> int:
    row = conn.execute("SELECT value FROM settings WHERE key = 'resume.sendThreshold'").fetchone()
    try:
        return int(row["value"]) if row else DEFAULT_SEND_THRESHOLD
    except (TypeError, ValueError):
        return DEFAULT_SEND_THRESHOLD


def _job_dict(
    r: sqlite3.Row,
    same_company: Counter[str],
    lane_labels: dict[str, str],
    threshold: int = DEFAULT_SEND_THRESHOLD,
) -> dict[str, Any]:
    step_states, next_step = steps(
        StepFacts(
            column=r["column_key"],
            processing_status=r["processing_status"],
            resume_score=r["resume_score"],
            threshold=threshold,
            tier=None,  # Phase E fills
            base_resume_path=None,
            applied_at=r["applied_at"],
        )
    )
    return {
        "offerOutcome": r["offer_outcome"],
        "importStatus": r["import_status"],
        "appliedAt": r["applied_at"],
        "steps": step_states,
        "nextStep": next_step,
        "tier": None,
        "id": r["id"],
        "title": r["title"],
        "company": r["company"],
        "location": r["location"],
        "workMode": r["work_mode"],
        "column": r["column_key"],
        "processingStatus": r["processing_status"],
        "statusDetail": r["status_detail"],
        "reviewReasons": _json(r["review_reasons"], []),
        "fitTotal": r["fit_total"],
        "fitHigh": r["fit_high"],
        "likelihoodBand": r["likelihood_band"],
        "verdict": r["verdict"],
        "referralFirst": bool(r["referral_first"]),
        "firstMove": _json(r["first_move"], None),
        "resumeScore": r["resume_score"],
        "truthfulness": r["truthfulness"],
        "softFlags": _json(r["soft_flags"], []),
        "postedAt": r["posted_at"],
        "capturedAt": r["captured_at"],
        "contactCount": r["contact_count"],
        "laneLabel": lane_labels.get(r["lane_primary"] or ""),
        "sameCompanyCount": max(same_company[company_key(r["company"])] - 1, 0),
        "rejectionOutcome": r["rejection_outcome"],
        "closedOutcome": r["closed_outcome"],
        "url": r["url"],
        "jdText": r["jd_text"],
        "salaryMin": r["salary_min"],
        "salaryMax": r["salary_max"],
        "salaryCurrency": r["salary_currency"],
        "postedAtDateOnly": bool(r["posted_at_date_only"]),
        "signals": r["signals"],
        "source": r["source"],
        "employmentType": r["employment_type"],
        "rejectedFrom": r["rejected_from"],
        "closedAt": r["closed_at"],
        "removalReason": r["removal_reason"],
        "removalDetail": r["removal_detail"],
        "gateOverride": bool(r["gate_override"]),
        "laneSecondaryLabel": lane_labels.get(r["lane_secondary"] or ""),
        "gateResults": _json(r["gate_results"], []),
        "fitBreakdown": _breakdown(r["fit_breakdown"]),
        "card": _card_view(r["likelihood_json"]),
        "stem": r["stem"],
        "notes": r["notes"],
        "updatedAt": r["updated_at"],
    }


def _contact(r: sqlite3.Row) -> Contact:
    return Contact(
        id=r["id"],
        name=r["name"],
        title=r["title"],
        company=r["company"],
        profileUrl=r["profile_url"],
        notes=r["notes"],
        status=r["status"],
        createdAt=r["created_at"],
        updatedAt=r["updated_at"],
    )
