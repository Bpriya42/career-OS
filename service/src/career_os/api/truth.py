"""Resume truth (TP §4.4, provenance part): per-line provenance, remove / replace a line, candidates, gaps.

Remove and replace are manual edits of the resume: they build the new tex with `remove_item` / `replace_item`
and go through `apply_manual_edit` (compile, Stage 0, audit, score) under the per-job lock of PUT /resume.
Routes are `def`, so FastAPI runs them in its thread pool.
"""

import hashlib
import logging
import re

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse

from career_os.api.errors import ApiError
from career_os.api.resume import effective_cfg, llm_for, refusal
from career_os.db.repos.truth import TruthRepo
from career_os.domain.contracts.truth import (
    Gap,
    GapList,
    LineCandidate,
    LineCandidates,
    Provenance,
    ProvenanceCounts,
    RemoveLineBody,
    ReplaceLineBody,
    ResumeLine,
)
from career_os.domain.lanes import classify_lane
from career_os.domain.provenance import candidate_lines, keywords_added, rank_candidates
from career_os.domain.verify import verify_quote
from career_os.latex.checks import item_texts, remove_item, replace_item
from career_os.latex.fit import LatexUnavailable
from career_os.llm.client import LlmError, SpendCapReached
from career_os.obs import feedback
from career_os.profile import ProfileError, load_profile
from career_os.worker.generate import store_provenance
from career_os.worker.resume_edit import EditError, apply_manual_edit, job_lock

router = APIRouter(tags=["truth"])
log = logging.getLogger(__name__)

NOT_A_FACT = "That line is not in your Master Resume or lane files."
_FILL = re.compile(r"~(\d+)% via PAGE METRICS")


# ---------- shared helpers ----------


def _job(request: Request, job_id: int):
    row = request.app.state.repo.get_job(job_id)
    if row is None:
        raise HTTPException(404, "job not found")
    return row


def _facts(request: Request, row) -> dict[str, str]:
    """The Master Resume and the job's lane files, read from the effective Twin folder."""
    st = request.app.state
    cfg = effective_cfg(request)
    try:
        profile = load_profile(cfg.profile_dir, st.rules.lanes, twin_root=cfg.twin_root)
    except ProfileError as e:
        raise HTTPException(503, str(e)) from e
    if row["lane_primary"]:
        lanes = [row["lane_primary"]] + ([row["lane_secondary"]] if row["lane_secondary"] else [])
    else:
        lane = classify_lane(st.rules.lanes, row["title"], row["signals"])
        lanes = [lane.primary] + ([lane.secondary] if lane.secondary else [])
    return {
        profile.master.rel_path: profile.master.text,
        **{profile.lanes[k].rel_path: profile.lanes[k].text for k in lanes if k in profile.lanes},
    }


def _keywords(repo, job_id: int) -> list[str]:
    out = repo.last_outputs_with(job_id, "generation", "kit")
    return [k["keyword"] for k in (out or {}).get("kit", {}).get("kit", {}).get("keywords", [])]


def _tex_text(cfg, art) -> str:
    path = (cfg.data_dir / art["path"]).resolve()
    if cfg.data_dir.resolve() not in path.parents or not path.is_file():
        raise HTTPException(404, "tex file is missing")
    return path.read_text(encoding="utf-8")


def _llm_call_id(repo, job_id: int) -> int | None:
    """The model call behind the resume's score, when the run outputs still name it."""
    for key in ("rescore", "score"):
        out = repo.last_outputs_with(job_id, "generation", key)
        if out and isinstance(out.get(key), dict) and out[key].get("llmCallId"):
            return int(out[key]["llmCallId"])
    return None


def _ensure_lines(request: Request, job_id: int, row, art) -> list[dict]:
    """Stored rows of the artifact; computed now (no claims: manual rules) when the resume predates A9."""
    truth = TruthRepo(request.app.state.repo)
    lines = truth.lines(art["id"])
    if not lines:
        cfg = effective_cfg(request)
        store_provenance(
            request.app.state.repo,
            job_id,
            art["version"],
            _tex_text(cfg, art),
            None,
            _facts(request, row),
            _keywords(request.app.state.repo, job_id),
        )
        lines = truth.lines(art["id"])
    return lines


def ensure_current_lines(request: Request, job_id: int) -> None:
    """Make sure the current tex has stored line rows, so the PDF block sees resumes that predate A9.

    When the Twin folder can't be read (503 from `_facts`) it logs a warning and returns without blocking.
    """
    art = TruthRepo(request.app.state.repo).current_tex(job_id)
    if art is None:
        return
    try:
        _ensure_lines(request, job_id, _job(request, job_id), art)
    except HTTPException as e:
        if e.status_code != 503:
            raise
        log.warning("provenance not computed for job %s before the PDF check: %s", job_id, e.detail)


def _provenance(request: Request, job_id: int, version: int | None = None) -> Provenance:
    st = request.app.state
    repo, truth = st.repo, TruthRepo(st.repo)
    row = _job(request, job_id)
    art = truth.artifact(job_id, "tex", version)
    if art is None:
        raise HTTPException(404, "no resume for this job yet")
    current = truth.current_tex(job_id)
    is_current = current is not None and current["id"] == art["id"]
    rows = _ensure_lines(request, job_id, row, art)
    kw = _keywords(repo, job_id)
    lines = [
        ResumeLine(
            lineNo=r["line_no"],
            section=r["section"],
            text=r["text"],
            cls=r["class"],
            sourcePath=r["source_path"],
            sourceText=r["source_text"],
            diff=r["diff"],
            numbersOk=bool(r["numbers_ok"]),
            keywordsAdded=keywords_added(r["text"], r["source_text"], kw),
            resolution=r["resolution"],
        )
        for r in rows
    ]
    count = lambda c: sum(1 for ln in lines if ln.cls == c)  # noqa: E731
    fill = None
    if is_current:
        card = truth.artifact(job_id, "scorecard")
        if card is not None:
            path = effective_cfg(request).data_dir / card["path"]
            m = _FILL.search(path.read_text(encoding="utf-8")) if path.is_file() else None
            fill = int(m.group(1)) if m else None
    return Provenance(
        jobId=job_id,
        artifactId=art["id"],
        version=art["version"],
        lines=lines,
        counts=ProvenanceCounts(
            traced=count("traced"), reworded=count("reworded"), noSource=count("no_source")
        ),
        downloadBlocked=truth.has_unresolved_red(job_id),
        score=row["resume_score"] if is_current else None,
        threshold=int(repo.settings()["resume.sendThreshold"]),
        pageFillPct=fill,
        keywordPct=row["keyword_coverage"] if is_current else None,
    )


def _line(rows: list[dict], line_no: int) -> dict:
    if not 0 <= line_no < len(rows):
        raise HTTPException(404, "no such line")
    return rows[line_no]


def _edit_line(request: Request, job_id: int, line_no: int, base_version: int, build, resolution: str, after):
    """Remove or replace one line through the manual-edit pipeline; returns the new Provenance."""
    st = request.app.state
    truth = TruthRepo(st.repo)
    cfg = effective_cfg(request)
    row = _job(request, job_id)
    art = truth.current_tex(job_id)
    if art is None:
        raise HTTPException(404, "no resume for this job yet")
    rows = _ensure_lines(request, job_id, row, art)
    old = _line(rows, line_no)
    if base_version != art["version"]:
        raise ApiError(409, f"resume changed since version {base_version}; reload", "stale")
    after_text = after(old)  # may raise a 422 before anything runs
    try:
        with job_lock(job_id):
            tex = _tex_text(cfg, art)
            if len(item_texts(tex)) != len(rows):
                raise ApiError(409, "resume changed since you opened it; reload", "stale")
            out = apply_manual_edit(
                cfg, st.rules, st.repo, job_id, build(tex), base_version, True, llm_for(request), st.compiler
            )
    except EditError as e:
        return refusal(e)
    except (LatexUnavailable, SpendCapReached) as e:
        return JSONResponse(status_code=503, content={"detail": str(e)})
    except LlmError as e:
        return JSONResponse(status_code=502, content={"detail": str(e)})
    truth.set_resolution(art["id"], line_no, resolution)
    feedback.record(
        st.repo,
        "edited",
        llm_call_id=_llm_call_id(st.repo, job_id),
        subject_type="job",
        subject_id=job_id,
        before=old["text"],
        after=after_text,
        detail={"via": f"line_{resolution}", "lineNo": line_no, "version": out["version"]},
    )
    return _provenance(request, job_id)


# ---------- endpoints ----------


@router.get(
    "/jobs/{job_id}/resume/provenance",
    response_model=Provenance,
    responses={404: {"description": "no such job, or no resume yet"}},
)
def get_provenance(job_id: int, request: Request, version: int | None = None) -> Provenance:
    return _provenance(request, job_id, version)


_EDIT_ERRORS = {
    404: {"description": "no such job, resume or line"},
    409: {"description": "stale baseVersion (code stale), or the resume is busy"},
    502: {"description": "a model call failed; nothing was saved"},
    503: {"description": "pdflatex missing or the monthly spend cap reached; nothing was saved"},
}


@router.post(
    "/jobs/{job_id}/resume/lines/{line_no}/remove",
    response_model=Provenance,
    responses=_EDIT_ERRORS,
)
def remove_line(job_id: int, line_no: int, body: RemoveLineBody, request: Request):
    return _edit_line(
        request,
        job_id,
        line_no,
        body.baseVersion,
        lambda tex: remove_item(tex, line_no),
        "removed",
        lambda old: "",
    )


@router.get(
    "/jobs/{job_id}/resume/lines/{line_no}/candidates",
    response_model=LineCandidates,
    responses={404: {"description": "no such job, resume or line"}},
)
def line_candidates(job_id: int, line_no: int, request: Request) -> LineCandidates:
    st = request.app.state
    truth = TruthRepo(st.repo)
    row = _job(request, job_id)
    art = truth.current_tex(job_id)
    if art is None:
        raise HTTPException(404, "no resume for this job yet")
    rows = _ensure_lines(request, job_id, row, art)
    red = _line(rows, line_no)
    kw = _keywords(st.repo, job_id)
    cands = candidate_lines(_facts(request, row), [r["text"] for r in rows])
    return LineCandidates(
        lineNo=line_no,
        candidates=[
            LineCandidate(text=t, sourcePath=p, score=s)
            for p, t, s in rank_candidates(red["text"], cands, kw)
        ],
    )


@router.post(
    "/jobs/{job_id}/resume/lines/{line_no}/replace",
    response_model=Provenance,
    responses={**_EDIT_ERRORS, 422: {"description": "the line is not in the Master Resume or lane files"}},
)
def replace_line(job_id: int, line_no: int, body: ReplaceLineBody, request: Request):
    row = _job(request, job_id)
    facts = _facts(request, row)

    def check(old: dict) -> str:
        if verify_quote(body.sourceText, body.sourcePath, facts) is None:
            raise ApiError(422, NOT_A_FACT, "not_allowed")
        return " ".join(body.sourceText.split())

    return _edit_line(
        request,
        job_id,
        line_no,
        body.baseVersion,
        lambda tex: replace_item(tex, line_no, body.sourceText),
        "replaced",
        check,
    )


@router.get(
    "/jobs/{job_id}/gaps",
    response_model=GapList,
    responses={404: {"description": "no such job"}},
)
def get_gaps(job_id: int, request: Request) -> GapList:
    """Missing/Unknown core and supporting requirements, then unresolved red lines."""
    st = request.app.state
    truth = TruthRepo(st.repo)
    _job(request, job_id)  # 404 when there is no such job
    job = st.repo.get_job_model(job_id)
    contests = truth.contests(job_id)  # empty until contests exist (A12)
    by_key: dict[str, dict] = {}
    for c in contests:
        if c["gap_key"]:
            by_key[c["gap_key"]] = c  # the latest wins

    def state(key: str) -> tuple[str, int | None]:
        c = by_key.get(key)
        if c is None:
            return "open", None
        if c["resolved_at"]:
            return "closed", c["id"]
        return ("open" if c["result"] == "rejected" else "contested"), c["id"]

    gaps: list[Gap] = []
    breakdown = job.fitBreakdown if job else None
    for r in breakdown.requirements if breakdown else []:
        if r.label in ("Missing", "Unknown") and r.importance in ("core", "supporting"):
            key = "req:" + hashlib.sha256(r.requirement.encode("utf-8")).hexdigest()[:8]
            status, cid = state(key)
            suggestion = r.gapNote or (
                "If you have done this, tell us what you did and where; it is added only after you confirm."
            )
            gaps.append(
                Gap(key=key, requirement=r.requirement, suggestion=suggestion, status=status, contestId=cid)
            )
    art = truth.current_tex(job_id)
    if art is not None:
        for r in truth.lines(art["id"]):
            if r["class"] == "no_source" and r["resolution"] is None:
                key = f"line:{r['line_no']}"
                status, cid = state(key)
                gaps.append(
                    Gap(
                        key=key,
                        requirement=r["text"],
                        suggestion="This line has no source in your Master Resume. Remove it, swap in a "
                        "line you already have, or tell us what you did.",
                        status=status,
                        contestId=cid,
                    )
                )
    return GapList(gaps=gaps)
