"""Resume review (plan §9.4, §11.5, FR-12…FR-15): manual edit.

The route runs pdflatex and two model calls before it answers (`def`, so FastAPI runs it in its thread pool).
"""

import logging

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from career_os.latex.fit import LatexUnavailable
from career_os.llm.client import Llm, LlmError, SpendCapReached
from career_os.worker.resume_edit import EditError, apply_manual_edit, job_lock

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
    try:
        with job_lock(job_id):
            out = apply_manual_edit(
                st.cfg,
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
    log.info("job %s resume edited: version %s", job_id, out["version"])
    return ResumeEditOut.model_validate(out)
