"""Contest a gap (TP section 4.4, PRE-3): check what the candidate says against the Master Resume, propose a
new fact, and on confirm write it to the Twin (dated, "added by you") and rewrite the resume line.

Routes are `def`, so FastAPI runs them in its thread pool. Model calls happen only in the match fallback
and in the rewrite; the Twin file is written only after the rewritten line has passed the Stage 0 code check.
"""

import hashlib
import json
import logging
from datetime import UTC, date, datetime

from fastapi import APIRouter, HTTPException, Request

from career_os.api.errors import ApiError
from career_os.api.resume import effective_cfg, llm_for
from career_os.api.truth import _ensure_lines, _facts, _job, _keywords, _provenance
from career_os.db.repos.contests import ContestRepo
from career_os.db.repos.truth import TruthRepo
from career_os.domain import contest as dc
from career_os.domain.contracts.contests import (
    ContestConfirm,
    ContestConfirmOut,
    ContestIn,
    ContestOut,
    MasterSection,
    MasterSections,
    ProposedAddition,
    TwinChangeOut,
)
from career_os.domain.lanes import classify_lane
from career_os.domain.truth import ClaimIn, code_stage0
from career_os.domain.verify import normalise, verify_quote
from career_os.latex.checks import item_texts, replace_item
from career_os.latex.fit import LatexUnavailable
from career_os.llm.client import LlmError, SpendCapReached, Subject
from career_os.llm.context import ground_truth_system
from career_os.llm.schemas import ContestMatch, ContestRewrite
from career_os.obs import feedback
from career_os.obs.trace import new_run_uid
from career_os.profile import ProfileError, load_profile
from career_os.prompts.contest_match import PROMPT as MATCH_PROMPT
from career_os.prompts.contest_match import contest_match_prompt
from career_os.prompts.contest_rewrite import PROMPT as REWRITE_PROMPT
from career_os.prompts.contest_rewrite import contest_rewrite_prompt
from career_os.twin_paths import TWIN_FILES
from career_os.twin_write import StaleTwinFile, TwinWrite, write_and_log
from career_os.worker.resume_edit import EditError, apply_manual_edit, job_lock

router = APIRouter(tags=["contests"])
log = logging.getLogger(__name__)

REJECTED_CONFIRM = "This needs a change before it can be added."
STALE = "Your Master Resume changed since the check. Check again."
CAP = "The monthly model spend cap is reached. Raise it in Settings, then try again."


def _profile(request: Request):
    cfg = effective_cfg(request)
    try:
        return load_profile(cfg.profile_dir, request.app.state.rules.lanes, twin_root=cfg.twin_root), cfg
    except ProfileError as e:
        raise HTTPException(503, str(e)) from e


def _lane_keys(request: Request, row) -> list[str]:
    if row["lane_primary"]:
        return [row["lane_primary"]] + ([row["lane_secondary"]] if row["lane_secondary"] else [])
    lane = classify_lane(request.app.state.rules.lanes, row["title"], row["signals"])
    return [lane.primary] + ([lane.secondary] if lane.secondary else [])


def _structured(request: Request, job_id: int, run_uid: str, prompt, user: str, schema, profile, row):
    """One model call on the outreach group; the system text is the ground truth (Master Resume and lanes)."""
    system, opened = ground_truth_system(profile, _lane_keys(request, row))
    try:
        return llm_for(request).structured(
            group="outreach",
            prompt=prompt,
            subject=Subject("job", job_id),
            run_uid=run_uid,
            system_text=system,
            user=user,
            schema=schema,
            twin_hashes=opened,
            max_tokens=2000,
        )
    except SpendCapReached as e:
        raise ApiError(409, CAP, "spend_cap") from e
    except LlmError as e:
        raise ApiError(502, f"The model call failed ({e}). Nothing was saved; try again.") from e


def _gap(request: Request, job_id: int, row, body: ContestIn) -> tuple[str | None, str, int | None]:
    """(gap_key, gap_text, resume_line_id) for the red line or requirement being contested."""
    if (body.lineNo is None) == (body.gapKey is None):
        raise HTTPException(422, "Give exactly one of lineNo and gapKey.")
    line_no, key = body.lineNo, body.gapKey
    if key and key.startswith("line:") and key[5:].isdigit():
        line_no, key = int(key[5:]), None
    if line_no is not None:
        art = TruthRepo(request.app.state.repo).current_tex(job_id)
        if art is None:
            raise HTTPException(404, "no resume for this job yet")
        rows = _ensure_lines(request, job_id, row, art)
        if not 0 <= line_no < len(rows):
            raise HTTPException(404, "no such line")
        return (
            f"line:{line_no}",
            rows[line_no]["text"],
            ContestRepo(request.app.state.repo).line_id(art["id"], line_no),
        )
    job = request.app.state.repo.get_job_model(job_id)
    for r in job.fitBreakdown.requirements if job and job.fitBreakdown else []:
        if "req:" + hashlib.sha256(r.requirement.encode("utf-8")).hexdigest()[:8] == key:
            return key, r.requirement, None
    raise HTTPException(422, "That gap is not on this job.")


@router.get(
    "/master-resume/sections",
    response_model=MasterSections,
    responses={503: {"description": "the Twin folder or its Master Resume is missing"}},
)
def master_sections(request: Request) -> MasterSections:
    profile, _ = _profile(request)
    return MasterSections(
        sections=[MasterSection(key=k, heading=h, kind=kd) for k, h, kd in dc.sections(profile.master.text)]
    )


@router.post(
    "/jobs/{job_id}/contests",
    response_model=ContestOut,
    responses={
        404: {"description": "no such job, resume or line"},
        409: {"description": "the monthly spend cap is reached (code spend_cap)"},
        422: {"description": "not exactly one of lineNo / gapKey, or an unknown section"},
        503: {"description": "the Twin folder is missing"},
    },
)
def create_contest(job_id: int, body: ContestIn, request: Request) -> ContestOut:
    st = request.app.state
    row = _job(request, job_id)
    gap_key, gap_text, line_id = _gap(request, job_id, row, body)
    profile, _ = _profile(request)
    master, path = profile.master.text, profile.master.rel_path
    secs = {k: (h, kd) for k, h, kd in dc.sections(master)}
    if body.where != "new" and body.where not in secs:
        raise HTTPException(422, "Pick a section of your Master Resume, or choose Something new.")
    today = date.today()
    run_uid, call_ids = new_run_uid(), []
    what = " ".join(body.whatYouDid.split())
    heading = secs[body.where][0] if body.where != "new" else dc.ADDITIONAL
    result, matched, reason, problems = "new_fact", None, None, []

    if body.where != "new":
        # 1. the numeric-claim rule: every number must already be in the section the candidate points at
        problems = dc.unsupported_numbers(what, "\n".join(dc.section_lines(master, body.where)))
        if problems:
            result = "rejected"
            reason = (
                f"The number {problems[0]} is not in that section of your Master Resume. "
                "Choose Something new to add it as a new fact."
            )
        else:
            # 2. local match first (no model call); the cheap-model fallback only when it finds nothing
            matched = dc.best_local_match(what, dc.section_lines(master, body.where))
            if matched is None:
                out = _structured(
                    request,
                    job_id,
                    run_uid,
                    MATCH_PROMPT,
                    contest_match_prompt(what, heading),
                    ContestMatch,
                    profile,
                    row,
                )
                call_ids.append(out.llm_call_id)
                kept = [q for q in out.value.quotes[:3] if verify_quote(q, path, {path: master}) is not None]
                matched = dc.line_of(master, kept[0]) if kept else None
            if matched is not None:
                result = "match"

    proposed = None
    if result == "new_fact":
        sentence = dc.first_sentence(what)
        proposed = {
            "section": heading,
            "text": sentence,
            "dated": today.isoformat(),
            "baseSha": profile.master.sha256,
        }
    c_id = ContestRepo(st.repo).insert(
        job_id=job_id,
        resume_line_id=line_id,
        gap_key=gap_key,
        gap_text=gap_text,
        what_you_did=what,
        where_ref=body.where,
        proof_url=body.proofUrl,
        result=result,
        matched_path=path if matched else None,
        matched_text=matched,
        proposed_text=json.dumps(proposed) if proposed else None,
        reason=reason,
        run_uid=run_uid,
    )
    feedback.record(
        st.repo,
        "gap_contested",
        llm_call_id=call_ids[0] if call_ids else None,
        subject_type="job",
        subject_id=job_id,
        run_uid=run_uid,
        detail={"result": result, "where": body.where, "hasProof": bool(body.proofUrl)},
    )
    return ContestOut(
        id=c_id,
        result=result,  # type: ignore[arg-type]
        matchedPath=path if matched else None,
        matchedText=matched,
        proposedAddition=ProposedAddition(**{k: proposed[k] for k in ("section", "text", "dated")})
        if proposed
        else None,
        reason=reason,
        numberProblems=problems,
        llmCallIds=call_ids,
    )


@router.post(
    "/contests/{contest_id}/confirm",
    response_model=ContestConfirmOut,
    responses={
        404: {"description": "no such contest"},
        409: {"description": "the Master Resume or the resume changed (code stale), or the cap is reached"},
        422: {"description": "rejected contest, or the rewritten line failed the Stage 0 check"},
        502: {"description": "a model call failed; nothing was saved"},
        503: {"description": "pdflatex or the Twin folder is missing"},
    },
)
def confirm_contest(contest_id: int, body: ContestConfirm, request: Request) -> ContestConfirmOut:
    st = request.app.state
    repo, truth, contests = st.repo, TruthRepo(st.repo), ContestRepo(st.repo)
    c = contests.get(contest_id)
    if c is None:
        raise HTTPException(404, "contest not found")
    if c["result"] == "rejected":
        raise ApiError(422, REJECTED_CONFIRM, "not_allowed")
    if c["resolved_at"]:
        raise ApiError(409, "This contest was already confirmed.", "stale")
    job_id = c["job_id"]
    row = _job(request, job_id)
    profile, cfg = _profile(request)
    facts = _facts(request, row)
    master_path = TWIN_FILES["master"]
    master = profile.master.text

    # the target line (None for a requirement gap, which only adds the fact to the Master Resume)
    art, target = truth.current_tex(job_id), None
    if c["resume_line_id"] is not None:
        key = truth.line_key(c["resume_line_id"])
        if key is None or art is None or key[0] != art["id"]:
            raise ApiError(409, "The resume changed since the check. Check again.", "stale")
        target = key[1]

    addition = None
    if c["result"] == "new_fact":
        prop = json.loads(c["proposed_text"])
        text = (body.editedText or "").strip() or prop["text"]
        addition = dc.addition_text(text, date.fromisoformat(prop["dated"]), c["proof_url"])
        source_line, source_path = addition[2:], master_path
        already = normalise(addition) in normalise(master)  # a retry after a write that was kept
        if not already and profile.master.sha256 != prop["baseSha"]:
            raise ApiError(409, STALE, "stale")
        new_master = master if already else dc.insert_under(master, prop["section"], addition)
        facts = {**facts, master_path: new_master}
    else:
        source_line, source_path = c["matched_text"], c["matched_path"]
        if verify_quote(source_line, source_path, facts) is None:
            raise ApiError(409, STALE, "stale")

    run_uid, rewrite_id, new_line = c["run_uid"], None, None
    try:
        with job_lock(job_id):
            if target is not None:
                tex = (cfg.data_dir / art["path"]).read_text(encoding="utf-8")
                rows = _ensure_lines(request, job_id, row, art)
                if len(item_texts(tex)) != len(rows):
                    raise ApiError(409, "The resume changed since the check. Check again.", "stale")
                old = rows[target]
                out = _structured(
                    request,
                    job_id,
                    run_uid,
                    REWRITE_PROMPT,
                    contest_rewrite_prompt(
                        old["text"], _keywords(repo, job_id), source_line, c["what_you_did"]
                    ),
                    ContestRewrite,
                    profile,
                    row,
                )
                rewrite_id, new_line = out.llm_call_id, " ".join(out.value.line.split())
                fails = code_stage0(
                    [ClaimIn(new_line, out.value.sourceQuote, source_path)], [new_line], facts
                )
                if fails:
                    raise ApiError(
                        422, f"That wording is not supported by your Master Resume: {fails[0]}", "not_allowed"
                    )
            change_id = None
            if addition is not None and already:
                # a retry after the write was kept: link the change the first attempt logged
                change_id = contests.latest_contest_change(job_id, f"add fact to {prop['section']}")
            if addition is not None and not already:
                try:
                    _, change_id = write_and_log(
                        repo,
                        cfg.twin_root,
                        TwinWrite(
                            rel_path=master_path,
                            new_text=new_master,
                            base_sha=prop["baseSha"],
                            source="contest",
                            summary=f"add fact to {prop['section']}",
                            section=prop["section"],
                            job_id=job_id,
                        ),
                        commit=repo.settings()["twin.gitCommit"] == "true",
                    )
                except StaleTwinFile as e:
                    raise ApiError(409, STALE, "stale") from e
            if target is not None:
                apply_manual_edit(
                    cfg,
                    st.rules,
                    repo,
                    job_id,
                    replace_item(tex, target, new_line),
                    art["version"],
                    True,
                    llm_for(request),
                    st.compiler,
                )
                truth.set_resolution(art["id"], target, "contested")
    except EditError as e:
        raise ApiError(e.status, e.detail, "busy" if e.status == 409 else None) from e
    except LatexUnavailable as e:
        raise ApiError(503, str(e), "dependency_missing") from e
    except SpendCapReached as e:
        raise ApiError(409, CAP, "spend_cap") from e
    except LlmError as e:
        raise ApiError(502, f"The model call failed ({e}). Nothing was saved; try again.") from e

    contests.resolve(contest_id, change_id, datetime.now(UTC).isoformat())
    feedback.record(
        repo,
        "gap_contested",
        llm_call_id=rewrite_id,
        subject_type="job",
        subject_id=job_id,
        run_uid=run_uid,
        detail={"result": c["result"], "twinChange": change_id},
    )
    ch = contests.twin_change(change_id) if change_id else None
    return ContestConfirmOut(
        provenance=_provenance(request, job_id),
        twinChange=TwinChangeOut(
            id=ch["id"],
            path=ch["path"],
            source=ch["source"],
            section=ch["section"],
            summary=ch["summary"],
            gitStatus=ch["git_status"],
            gitCommit=ch["git_commit"],
            createdAt=ch["created_at"],
        )
        if ch
        else None,
    )
