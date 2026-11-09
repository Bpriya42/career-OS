"""Jobs: capture, board, detail, edit, move and close (plan §9.4, FR-1…FR-5, FR-16…FR-18)."""

import logging
from datetime import UTC, datetime
from typing import Literal

from fastapi import APIRouter, HTTPException, Request
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from career_os.db.repo import ConcurrentChange
from career_os.db.repos.obs import ObsRepo
from career_os.domain.board import CLOSABLE_FROM, can_move, derive_rejection_outcome
from career_os.domain.contracts.jobs import ImportStatusBody, MoveBody, OfferBody
from career_os.domain.dedupe import dup_key, norm_url
from career_os.domain.models import Job, JobCreate, JobDetail, JobDraft, JobPatch, JobSummary
from career_os.domain.types import Column
from career_os.obs import decisions, feedback
from career_os.worker.card import refresh_card

router = APIRouter(prefix="/jobs", tags=["jobs"])
log = logging.getLogger("career_os.api")


class JobOut(BaseModel):
    job: Job


class JobList(BaseModel):
    jobs: list[JobSummary]


class Duplicates(BaseModel):
    detail: str
    duplicates: list[JobSummary]


STAGE_OF = {"screening": "screen", "interview": "interview", "offer": "offer", "rejected": "rejected"}


def _record_outcome(repo, job_id: int, stage: str, outcome: str | None, src: str | None) -> None:
    """F:outcome: a user move or decision that tells us how an application went."""
    feedback.record(
        repo,
        "outcome",
        subject_type="job",
        subject_id=job_id,
        run_uid=repo.latest_generation_run_uid(job_id),
        detail={"stage": stage, "outcome": outcome, "from": src},
    )


@router.post("", status_code=201, response_model=JobOut, responses={409: {"model": Duplicates}})
def create(body: JobCreate, request: Request) -> JobOut | JSONResponse:
    repo = request.app.state.repo
    draft = JobDraft.model_validate(body.model_dump(exclude={"force"}))
    if not body.force:
        url = str(draft.url) if draft.url else ""
        dups = repo.find_duplicates(norm_url(url), dup_key(draft.company, draft.title, draft.location))
        if dups:
            content = Duplicates(detail="duplicate", duplicates=dups)
            return JSONResponse(status_code=409, content=jsonable_encoder(content))
    job_id = repo.insert_job(draft, datetime.now(UTC).isoformat())
    log.info("job %s captured", job_id)
    return JobOut(job=repo.get_job_model(job_id))


@router.get("")
def list_jobs(
    request: Request,
    column: Column | None = None,
    q: str | None = None,
    view: Literal["in_progress", "applied", "board", "all"] = "all",
    importStatus: Literal["unknown"] | None = None,
) -> JobList:
    return JobList(jobs=request.app.state.repo.list_jobs(column, q, view, importStatus))


@router.get("/{job_id}")
def get(job_id: int, request: Request) -> JobDetail:
    repo = request.app.state.repo
    job = repo.get_job_model(job_id) or _404()
    return JobDetail(
        job=job,
        stageEvents=repo.stage_events(job_id),
        contacts=repo.contacts_for_job(job_id),
        artifacts=repo.job_artifacts(job_id),
        runs=repo.job_runs(job_id),
    )


@router.patch("/{job_id}")
def patch(job_id: int, body: JobPatch, request: Request) -> JobOut:
    repo = request.app.state.repo
    repo.get_job(job_id) or _404()
    try:
        repo.update_job_fields(job_id, body, datetime.now(UTC).isoformat())
    except ConcurrentChange as e:
        raise HTTPException(409, str(e)) from e
    if {"postedAt", "postedAtDateOnly"} & body.model_fields_set:  # freshness → first move (no model call)
        refresh_card(repo, request.app.state.rules, job_id)
    return JobOut(job=repo.get_job_model(job_id))


@router.post("/{job_id}/move", responses={409: {"description": "the card moved since it was read"}})
def move(job_id: int, body: MoveBody, request: Request) -> JobOut:
    repo = request.app.state.repo
    job = repo.get_job(job_id) or _404()
    src: Column = job["column_key"]
    now = datetime.now(UTC).isoformat()
    if job["closed_outcome"] is not None:
        raise HTTPException(422, "card is closed")

    try:
        if body.closedOutcome:
            if src not in CLOSABLE_FROM:
                raise HTTPException(422, f"cannot close a card in {src}")
            repo.close_job(job_id, src, body.closedOutcome, body.note, now)
            return JobOut(job=repo.get_job_model(job_id))

        if body.to is None or not can_move(src, body.to):
            raise HTTPException(422, f"move {src} → {body.to} is not allowed")
        if src == "removed" and body.to == "to_apply" and not repo.has_ready_resume(job_id):
            raise HTTPException(422, "no ready resume; use Re-screen")

        outcome = (body.rejectionOutcome or derive_rejection_outcome(src)) if body.to == "rejected" else None
        reason = "manual" if body.to == "removed" else None
        offer_outcome = (body.offerOutcome or "pending") if body.to == "offer" else None
        repo.move_job(
            job_id,
            src,
            body.to,
            actor="user",
            rejection_outcome=outcome,
            note=body.note,
            at=now,
            reason=reason,
            offer_outcome=offer_outcome,
        )
        if offer_outcome == "accepted":  # accepted also closes the card (TP 3.4, 007)
            repo.set_offer(job_id, "accepted", body.note, now)
    except ConcurrentChange as e:
        raise HTTPException(409, str(e)) from e
    if body.to in STAGE_OF:
        _record_outcome(repo, job_id, STAGE_OF[body.to], outcome or offer_outcome, src)
    return JobOut(job=repo.get_job_model(job_id))


@router.post("/{job_id}/offer", responses={409: {"description": "the card is no longer an open offer"}})
def offer(job_id: int, body: OfferBody, request: Request) -> JobOut:
    """Offer decision: accepted closes the card; declined stays open in Offer."""
    repo = request.app.state.repo
    job = repo.get_job(job_id) or _404()
    if job["column_key"] != "offer" or job["closed_outcome"] is not None:
        raise HTTPException(422, "only an open card in Offer can take an offer decision")
    try:
        repo.set_offer(job_id, body.outcome, body.note, datetime.now(UTC).isoformat())
    except ConcurrentChange as e:
        raise HTTPException(409, str(e)) from e
    _record_outcome(repo, job_id, "offer", body.outcome, "offer")
    return JobOut(job=repo.get_job_model(job_id))


@router.patch(
    "/{job_id}/import-status", responses={409: {"description": "the card changed since it was read"}}
)
def import_status(job_id: int, body: ImportStatusBody, request: Request) -> JobOut:
    """PL-D7: set the real status of an imported past application (TP 4.3 mapping)."""
    repo = request.app.state.repo
    job = repo.get_job(job_id) or _404()
    if job["import_status"] is None:
        raise HTTPException(422, "this card is not an imported application with an unknown status")
    try:
        repo.apply_import_status(job_id, body.status, datetime.now(UTC).isoformat())
    except ConcurrentChange as e:
        raise HTTPException(409, str(e)) from e
    after = repo.get_job(job_id)
    stage = STAGE_OF.get(after["column_key"]) or (
        "closed" if after["closed_outcome"] else after["column_key"]
    )
    outcome = after["rejection_outcome"] or after["offer_outcome"] or after["closed_outcome"]
    _record_outcome(repo, job_id, stage, outcome, job["column_key"])
    return JobOut(job=repo.get_job_model(job_id))


def _404():
    raise HTTPException(404, "job not found")


class NoteBody(BaseModel):
    note: str | None = None


@router.post("/{job_id}/approve", responses={409: {"description": "the job is no longer awaiting review"}})
def approve(job_id: int, request: Request) -> JobOut:
    """FR-18a: needs_review (any reason) → awaiting_generation."""
    repo = request.app.state.repo
    repo.get_job(job_id) or _404()
    try:
        repo.approve_review(job_id, datetime.now(UTC).isoformat())
    except ConcurrentChange as e:
        raise HTTPException(409, str(e)) from e
    decisions.user_chose(repo, "routing", "job", job_id, "generate")  # O:routing
    return JobOut(job=repo.get_job_model(job_id))


@router.post("/{job_id}/remove", responses={409: {"description": "the card moved since it was read"}})
def remove(job_id: int, body: NoteBody, request: Request) -> JobOut:
    """A card waiting for review → Removed (`manual_borderline`); any other removable card → `manual`."""
    repo = request.app.state.repo
    job = repo.get_job(job_id) or _404()
    src: Column = job["column_key"]
    if job["closed_outcome"] is not None or not can_move(src, "removed"):
        raise HTTPException(422, f"cannot remove a card in {src}")
    reason = "manual_borderline" if job["processing_status"] == "needs_review" else "manual"
    try:
        repo.move_job(
            job_id,
            src,
            "removed",
            actor="user",
            rejection_outcome=None,
            note=body.note,
            at=datetime.now(UTC).isoformat(),
            reason=reason,
        )
    except ConcurrentChange as e:
        raise HTTPException(409, str(e)) from e
    if src in ("queue", "to_apply"):  # O:routing: only when routing had said generate
        last = ObsRepo(repo).latest_decision("routing", "job", job_id)
        if last is not None and last["result_key"] == "generate":
            decisions.user_chose(repo, "routing", "job", job_id, "removed")
    return JobOut(job=repo.get_job_model(job_id))


@router.post("/{job_id}/override", responses={409: {"description": "the card moved since it was read"}})
def override(job_id: int, body: NoteBody, request: Request) -> JobOut:
    """Generate anyway (D17): only for Removed cards with reason `gate_failed`."""
    repo = request.app.state.repo
    job = repo.get_job(job_id) or _404()
    if job["column_key"] != "removed" or job["removal_reason"] != "gate_failed":
        raise HTTPException(422, "Generate anyway is only for cards removed by a gate")
    try:
        repo.override_gate(job_id, body.note, datetime.now(UTC).isoformat())
    except ConcurrentChange as e:
        raise HTTPException(409, str(e)) from e
    decisions.user_chose(repo, "routing", "job", job_id, "generate")  # O:routing
    return JobOut(job=repo.get_job_model(job_id))


@router.post("/{job_id}/retry", responses={409: {"description": "the job changed since it was read"}})
def retry(job_id: int, request: Request) -> JobOut:
    """From screening_failed / generation_failed / spend_cap_reached / needs_attention."""
    repo = request.app.state.repo
    job = repo.get_job(job_id) or _404()
    target = repo.retry_target(job_id)
    if target is None:
        raise HTTPException(422, f"nothing to retry in status {job['processing_status']}")
    try:
        repo.retry(job_id, job["processing_status"], target, datetime.now(UTC).isoformat())
    except ConcurrentChange as e:
        raise HTTPException(409, str(e)) from e
    log.info("job %s retry → %s", job_id, target)
    return JobOut(job=repo.get_job_model(job_id))


@router.post("/{job_id}/rescreen", responses={409: {"description": "the card moved since it was read"}})
def rescreen(job_id: int, request: Request) -> JobOut:
    """FR-18: Removed → Queue, awaiting_screening."""
    repo = request.app.state.repo
    job = repo.get_job(job_id) or _404()
    if job["column_key"] != "removed":
        raise HTTPException(422, "only Removed cards can be re-screened")
    try:
        repo.move_job(
            job_id,
            "removed",
            "queue",
            actor="user",
            rejection_outcome=None,
            note=None,
            at=datetime.now(UTC).isoformat(),
            reason="rescreen",
        )
    except ConcurrentChange as e:
        raise HTTPException(409, str(e)) from e
    decisions.user_chose(repo, "routing", "job", job_id, "rescreen")  # O:routing
    return JobOut(job=repo.get_job_model(job_id))
