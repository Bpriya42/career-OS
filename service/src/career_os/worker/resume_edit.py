"""Manual resume edit (plan §11.5, FR-12, FR-14) and the version moves shared with regeneration (FR-15).

The edit is compiled and re-checked in a staging folder first; only when every step has succeeded do the
current files move into `.versions/` and the new ones take their place. A failed compile or model call
therefore leaves the current version exactly as it was, and the user's text is still in the editor.

The card is never demoted by an edit: a score below the threshold or a Truthfulness FAIL is shown as a banner
(`status_detail`) on a card that stays where it is.
"""

import os
import shutil
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from typing import Any

from career_os.db.repos.truth import TruthRepo
from career_os.domain.lanes import classify_lane
from career_os.domain.page_metrics import FillReport, parse_page_metrics
from career_os.domain.truth import ClaimIn, manual_stage0
from career_os.domain.verify import normalise
from career_os.latex.checks import entry_texts, item_texts, static_checks
from career_os.latex.fit import Compiler, run_compile
from career_os.llm.client import Llm, Subject
from career_os.llm.context import ground_truth_system
from career_os.llm.schemas import AuditResult, ScoreResult
from career_os.obs.trace import new_run_uid
from career_os.profile import load_profile
from career_os.prompts.audit import PROMPT as AUDIT_PROMPT
from career_os.prompts.audit import audit_prompt
from career_os.prompts.scoring import PROMPT as SCORING_PROMPT
from career_os.prompts.scoring import scoring_prompt
from career_os.render.scorecard import format_points, render_manual_edit, render_scorecard
from career_os.worker.generate import clamp_scores, store_provenance
from career_os.worker.versions import RESUME_KINDS, archive_current, record

PREAMBLE_PROBLEM = "preamble differs from the template"
BUSY = ("awaiting_generation", "generating")


class EditError(Exception):
    """A refusal the API returns as is: HTTP status, a plain sentence, and extra JSON fields."""

    def __init__(self, status: int, detail: str, **extra: Any):
        super().__init__(detail)
        self.status, self.detail, self.extra = status, detail, extra


# ---------- one edit or regenerate request per job at a time ----------

_guard = threading.Lock()
_locks: dict[int, threading.Lock] = {}


@contextmanager
def job_lock(job_id: int) -> Iterator[None]:
    with _guard:
        lock = _locks.setdefault(job_id, threading.Lock())
    if not lock.acquire(blocking=False):
        raise EditError(409, "another change to this resume is being processed; wait for it to finish")
    try:
        yield
    finally:
        lock.release()


# ---------- the edit ----------


def _carried_claims(repo, job_id: int, version: int, items: list[str]) -> list[ClaimIn]:
    """Items identical (normalised) to a traced/reworded line of the stored lines of `version`, as claims that
    point at the line's recorded source, so provenance of the new version keeps them as they were."""
    truth = TruthRepo(repo)
    art = truth.artifact(job_id, "tex", version)
    if art is None:
        return []
    ok = {
        normalise(ln["text"]): ln
        for ln in truth.lines(art["id"])
        if ln["class"] in ("traced", "reworded") and ln["source_text"] and ln["source_path"]
    }
    out: dict[str, ClaimIn] = {}
    for t in items:
        ln = ok.get(normalise(t))
        if ln is not None:
            out[normalise(t)] = ClaimIn(t, ln["source_text"], ln["source_path"])
    return list(out.values())


def _no_metrics(pages: int | None) -> FillReport:
    """The scorecard's format note when the user removed the PAGE METRICS line (format scores 1)."""
    return FillReport(0.0, 0.0, pages or 1, False, 0.0, 0.0, False)


def apply_manual_edit(
    cfg,
    rules,
    repo,
    job_id: int,
    tex: str,
    base_version: int,
    confirm_preamble: bool,
    llm: Llm,
    compiler: Compiler | None = None,
) -> dict[str, Any]:
    """§11.5 steps 1–7. Returns `{version, compile, scorecard, warnings, failures}` (plan §18.4)."""
    row = repo.get_job(job_id)
    if row is None:
        raise EditError(404, "job not found")
    if row["processing_status"] in BUSY:
        raise EditError(409, "a generation is running for this job; wait for it to finish")
    current = repo.current_artifacts(job_id)
    if "tex" not in current or not row["stem"]:
        raise EditError(404, "no resume for this job yet")
    # 1. version check
    if base_version != current["tex"]["version"]:
        raise EditError(409, f"resume changed since version {base_version}; reload")
    # 2. static checks: warnings, and a preamble difference needs the user's confirmation
    profile = load_profile(cfg.profile_dir, rules.lanes, twin_root=cfg.twin_root)
    pf = rules.scoring.pageFit
    warnings = static_checks(tex, profile.template.text, pf.minBulletsPerEntry, pf.maxBulletsPerEntry)
    if PREAMBLE_PROBLEM in warnings and not confirm_preamble:
        raise EditError(
            409,
            "The preamble differs from the template (fonts, margins or macros). Confirm to keep yours.",
            needsConfirm="preamble",
            warnings=warnings,
        )

    stem = row["stem"]
    folder = cfg.apps_dir / stem
    stage = folder / ".edit"
    shutil.rmtree(stage, ignore_errors=True)
    stage.mkdir(parents=True)
    names = {k: f"{stem}_Resume{ext}" for k, ext in (("tex", ".tex"), ("pdf", ".pdf"))}
    names["scorecard"] = f"{stem}_Resume_scorecard.md"
    try:
        # 4. compile (in the staging folder; nothing current is touched yet)
        tex_path = stage / names["tex"]
        tex_path.write_text(tex, encoding="utf-8", newline="\n")
        res = run_compile(tex_path, cfg.latex_bin, f"{stem}_Resume", compiler)
        if not res.ok:
            first = res.errors[0] if res.errors else "no PDF was produced"
            raise EditError(422, f"LaTeX did not compile: {first}", errors=res.errors[:10], warnings=warnings)
        report = parse_page_metrics(res.log, res.pages, pf.underflowInches)

        # 5. Stage 0: every \item and entry line against the fact files, then the model audit
        if row["lane_primary"]:
            lanes = [row["lane_primary"]] + ([row["lane_secondary"]] if row["lane_secondary"] else [])
        else:
            lane = classify_lane(rules.lanes, row["title"], row["signals"])
            lanes = [lane.primary] + ([lane.secondary] if lane.secondary else [])
        system_text, opened = ground_truth_system(
            profile, lanes, standards=True, rubric=True, template=True, gold=True
        )
        fact_files = {
            profile.master.rel_path: profile.master.text,
            **{profile.lanes[k].rel_path: profile.lanes[k].text for k in lanes},
        }
        # carry-over: a bullet identical to a line of the previous version that was traced/reworded there
        # passes without re-judgement (it has no claims list now, and was already checked when generated)
        carried = _carried_claims(repo, job_id, current["tex"]["version"], item_texts(tex))
        carried_keys = {normalise(c.resume_text) for c in carried}
        failures = manual_stage0(
            [t for t in item_texts(tex) if normalise(t) not in carried_keys] + entry_texts(tex), fact_files
        )
        run_id = repo.start_run(job_id, "rescore")
        run_uid = new_run_uid()  # a manual edit is its own run
        repo.set_run_uid(run_id, run_uid)
        repo.save_profile_hashes(run_id, opened)
        subject = Subject("job", job_id)
        try:
            audit = llm.structured(
                group="audit",
                prompt=AUDIT_PROMPT,
                subject=subject,
                run_uid=run_uid,
                pipeline_run_id=None,
                twin_hashes=opened,
                system_text=system_text,
                user=audit_prompt(tex, manual=True),
                schema=AuditResult,
            ).value
            model_fails = [f"{f.resumeText} ({f.reason})" for f in audit.failures]
            if audit.verdict == "FAIL" and not model_fails:
                model_fails = ["model audit returned FAIL with no detail"]  # fail closed
            failures += model_fails
            truth = "FAIL" if failures else "PASS"
            # 6. re-score (model) + format row (code)
            note = (
                "Truthfulness has already passed Stage 0."
                if truth == "PASS"
                else "Stage 0 failed; the system reports that. Score the other criteria as written."
            )
            raw = llm.structured(
                group="audit",
                prompt=SCORING_PROMPT,
                subject=subject,
                run_uid=run_uid,
                pipeline_run_id=None,
                twin_hashes=opened,
                system_text=system_text,
                user=scoring_prompt(tex, row["jd_text"], int(row["keyword_coverage"] or 0), note),
                schema=ScoreResult,
            ).value
        except BaseException as e:
            repo.finish_run(run_id, "failed", str(e))
            raise

        s = clamp_scores(
            raw.model_dump(mode="json"),
            format_points(report) if report else 1,
            truth,
            failures[0] if failures else "",
        )
        threshold = int(repo.settings()["resume.sendThreshold"])
        new_version = current["tex"]["version"] + 1
        card = render_scorecard(row["company"], row["title"], s, report or _no_metrics(res.pages), threshold)
        (stage / names["scorecard"]).write_text(
            render_manual_edit(card, new_version, failures), encoding="utf-8", newline="\n"
        )

        # 3. only now: current files → .versions/, the edit becomes v(n+1) with origin manual_edit
        archive_current(cfg, repo, job_id, RESUME_KINDS)
        versions: dict[str, int] = {}
        for kind in RESUME_KINDS:
            os.replace(stage / names[kind], folder / names[kind])
            versions[kind] = record(cfg, repo, job_id, kind, folder / names[kind], "manual_edit")
    finally:
        shutil.rmtree(stage, ignore_errors=True)  # build junk and anything left from a failure

    # per-line provenance of the new resume: no claims list, each line is matched to the fact files (PRE-2)
    kit_out = repo.last_outputs_with(job_id, "generation", "kit")
    keywords = [k["keyword"] for k in (kit_out or {}).get("kit", {}).get("kit", {}).get("keywords", [])]
    store_provenance(repo, job_id, versions["tex"], tex, carried or None, fact_files, keywords, run_uid)

    # 7. never demoted: a banner when the score is below the threshold or Stage 0 failed
    total = s["total"]
    if truth == "FAIL":
        banner = f"Truthfulness FAIL — {failures[0]}"
    elif total < threshold:
        banner = f"Edited resume: {total}/100 — below {threshold}"
    else:
        banner = None
    attention = row["column_key"] == "queue" and row["processing_status"] == "needs_attention"
    promote = banner is None and attention
    repo.save_edit_result(
        job_id,
        resume_score=total,
        truthfulness=truth,
        banner=banner,
        promote=promote,
        at=datetime.now(UTC).isoformat(),
    )
    repo.finish_run(run_id, "succeeded")
    return {
        "version": versions["tex"],
        "compile": {
            "ok": True,
            "pages": report.pages if report else res.pages,
            "fill": round(report.fill, 3) if report else None,
            "overflow": report.overflow if report else None,
            "bottomWhitespaceIn": round(report.bottom_whitespace_in, 2) if report else None,
        },
        "scorecard": {
            "version": versions["scorecard"],
            "total": total,
            "threshold": threshold,
            "truthfulness": truth,
            "banner": banner,
            "rows": {k: s[k] for k in ("ats", "evidence", "impact", "relevance", "verbs", "format")},
        },
        "warnings": warnings,
        "failures": failures,
    }
