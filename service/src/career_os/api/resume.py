"""Resume review (plan §9.4, §11.5, FR-12…FR-15): manual edit and regenerate.

The route runs pdflatex and two model calls before it answers (`def`, so FastAPI runs it in its thread pool).
"""

import dataclasses
import logging
from datetime import UTC, datetime
from typing import Literal

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from career_os.domain.models import Job
from career_os.latex.fit import LatexUnavailable
from career_os.llm.client import Llm, LlmError, SpendCapReached
from career_os.obs import feedback
from career_os.twin_paths import effective_twin_root
from career_os.worker.resume_edit import BUSY, EditError, apply_manual_edit, job_lock

router = APIRouter(prefix="/jobs", tags=["resume"])
log = logging.getLogger("career_os.api")


class ResumeEdit(BaseModel):
    tex: str
    baseVersion: int
    confirmPreamble: bool = False


class CompileOut(BaseModel):
    ok: bool
    pages: int | None
    fill: float | None
    overflow: bool | None
    bottomWhitespaceIn: float | None


class ScoreRows(BaseModel):
    ats: int
    evidence: int
    impact: int
    relevance: int
    verbs: int
    format: int


class ScorecardOut(BaseModel):
    version: int
    total: int
    threshold: int
    truthfulness: str
    banner: str | None
    rows: ScoreRows


class ResumeEditOut(BaseModel):
    version: int
    compile: CompileOut
    scorecard: ScorecardOut
    warnings: list[str]
    failures: list[str]


class Conflict(BaseModel):
    """409: a stale baseVersion, or a confirmation the user must give (`needsConfirm`)."""

    detail: str
    needsConfirm: str | bool | None = None
    warnings: list[str] = []


def llm_for(request: Request) -> Llm:
    """The app's model façade; tests put one with a stub provider on `app.state.llm`."""
    st = request.app.state
    return st.llm or Llm(st.repo, st.rules.pricing, st.repo.settings)


def effective_cfg(request: Request):
    """The app config with the Twin folder the user set in Settings (ADR-0022), for profile loading."""
    st = request.app.state
    return dataclasses.replace(st.cfg, twin_root=effective_twin_root(st.cfg, st.repo.settings()))


def refusal(e: EditError) -> JSONResponse:
    return JSONResponse(status_code=e.status, content={"detail": e.detail, **e.extra})


@router.put(
    "/{job_id}/resume",
    response_model=ResumeEditOut,
    responses={
        404: {"description": "no such job, or no resume yet"},
        409: {"model": Conflict},
        422: {"description": "the LaTeX did not compile; nothing was saved"},
        502: {"description": "a model call failed; nothing was saved"},
        503: {"description": "pdflatex missing or the monthly spend cap reached; nothing was saved"},
    },
)
def edit_resume(job_id: int, body: ResumeEdit, request: Request) -> ResumeEditOut | JSONResponse:
    st = request.app.state
    cfg = effective_cfg(request)
    try:
        with job_lock(job_id):
            previous = st.repo.current_artifacts(job_id).get("tex")
            before = (cfg.data_dir / previous["path"]).read_text(encoding="utf-8") if previous else None
            out = apply_manual_edit(
                cfg,
                st.rules,
                st.repo,
                job_id,
                body.tex,
                body.baseVersion,
                body.confirmPreamble,
                llm_for(request),
                st.compiler,
            )
    except EditError as e:
        return refusal(e)
    except (LatexUnavailable, SpendCapReached) as e:
        return JSONResponse(status_code=503, content={"detail": str(e)})
    except LlmError as e:
        return JSONResponse(status_code=502, content={"detail": str(e)})
    if before is not None:
        feedback.record(
            st.repo,
            "edited",
            subject_type="job",
            subject_id=job_id,
            before=before,
            after=body.tex,
            detail={"via": "put_resume", "version": out["version"]},
        )
    log.info("job %s resume edited: version %s", job_id, out["version"])
    return ResumeEditOut.model_validate(out)


# ---------- regenerate (FR-15) ----------

Section = Literal["EDUCATION", "EXPERIENCE", "PROJECTS", "PUBLICATION", "SKILLS"]


class RegenerateBody(BaseModel):
    scope: Literal["all", "section"]
    section: Section | None = None
    confirmOverwrite: bool = False


class RegenerateOut(BaseModel):
    job: Job


@router.post(
    "/{job_id}/regenerate",
    response_model=RegenerateOut,
    responses={
        404: {"description": "no such job"},
        409: {"model": Conflict},
        422: {"description": "nothing to regenerate here"},
    },
)
def regenerate(job_id: int, body: RegenerateBody, request: Request) -> RegenerateOut | JSONResponse:
    """Queues a new generation of the whole resume or one section. The current resume is replaced only when
    the user confirmed it (`confirmOverwrite`) if it is a manual edit; it stays in the version history."""
    st = request.app.state
    repo, cfg = st.repo, st.cfg
    try:
        with job_lock(job_id):
            row = repo.get_job(job_id)
            if row is None:
                raise EditError(404, "job not found")
            if body.scope == "section" and body.section is None:
                raise EditError(422, "choose the section to regenerate")
            if row["processing_status"] in BUSY:
                raise EditError(409, "a generation is already running for this job")
            if row["column_key"] not in ("queue", "to_apply") or not row["stem"]:
                raise EditError(422, "Regenerate is for generated resumes in Queue or To Apply")
            current = repo.current_artifacts(job_id)
            tex = current.get("tex")
            if body.scope == "section":
                if tex is None:
                    raise EditError(422, "no resume to regenerate a section of; use Regenerate whole resume")
                text = (cfg.data_dir / tex["path"]).read_text(encoding="utf-8")
                if "\\resumesection{" + body.section + "}" not in text:
                    raise EditError(422, f"the resume has no {body.section} section")
            if tex is not None and tex["origin"] == "manual_edit" and not body.confirmOverwrite:
                raise EditError(
                    409,
                    f"Version {tex['version']} is your manual edit. Regenerating replaces it as the current "
                    "resume; your edit stays in the version history.",
                    needsConfirm=True,
                )
            req = body.section if body.scope == "section" else "all"
            if not repo.request_regeneration(job_id, req, datetime.now(UTC).isoformat()):
                raise EditError(409, "the job changed meanwhile; reload")
            feedback.record(
                repo,
                "regenerated",
                subject_type="job",
                subject_id=job_id,
                detail={
                    "scope": body.scope,
                    "section": body.section,
                    "confirmedOverwrite": body.confirmOverwrite,
                },
            )
    except EditError as e:
        return refusal(e)
    log.info("job %s regenerate requested: %s", job_id, body.scope)
    return RegenerateOut(job=repo.get_job_model(job_id))
