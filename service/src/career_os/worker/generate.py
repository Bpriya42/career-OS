"""Generation (plan §10.5, Appendix A Phases 1–3).

Every step goes through `RunContext.step`: its status is written before it starts and its output after, so
Retry resumes at the failed step and reuses earlier outputs without paying for them again. Model outputs are
stored raw; every check on them is code and is simply re-run on Retry.
"""

import json
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from pathlib import Path

from career_os.db.repos.truth import TruthRepo
from career_os.domain.capability import Assessment, CapabilityBreakdown
from career_os.domain.card import CardInputs, card_outlook, card_verdict
from career_os.domain.gates import GateResult, apply_proof_rule
from career_os.domain.kit import (
    CheckedKeyword,
    CheckedSoftAsk,
    CheckedSwap,
    check_keywords,
    check_soft_asks,
    check_swaps,
    coverage_pct,
    three_proof_links,
)
from career_os.domain.lanes import classify_lane
from career_os.domain.likelihood import ACCESS_LABEL, access_from_contacts
from career_os.domain.preferences import PreferenceSummary
from career_os.domain.provenance import classify
from career_os.domain.slug import stem_for
from career_os.domain.truth import ClaimIn, code_stage0
from career_os.latex.checks import item_texts, items_with_sections, restore_preamble, static_checks
from career_os.latex.fit import Compiler, EditRequest, FitResult, cleanup, fit_loop
from career_os.latex.order import reorder_sections
from career_os.llm.client import Llm, Subject, Traced
from career_os.llm.context import ground_truth_system
from career_os.llm.schemas import (
    AuditResult,
    ExperienceReading,
    FitEdit,
    KitGates,
    KitResult,
    LocationReading,
    ResumeFix,
    ResumeResult,
    ScoreResult,
    WorkAuthReading,
)
from career_os.obs import feedback
from career_os.profile import Profile, load_profile
from career_os.prompts import audit as audit_mod
from career_os.prompts import fit_edit as fit_edit_mod
from career_os.prompts import fix as fix_mod
from career_os.prompts import kit as kit_mod
from career_os.prompts import regenerate as regenerate_mod
from career_os.prompts import research as research_mod
from career_os.prompts import resume as resume_mod
from career_os.prompts import scoring as scoring_mod
from career_os.prompts.audit import audit_prompt
from career_os.prompts.fit_edit import fit_edit_prompt
from career_os.prompts.fix import autofix_prompt, truth_fix_prompt
from career_os.prompts.kit import kit_prompt
from career_os.prompts.regenerate import section_prompt
from career_os.prompts.research import research_prompt
from career_os.prompts.resume import resume_prompt
from career_os.prompts.scoring import scoring_prompt
from career_os.render.kit import KitView, render_kit
from career_os.render.scorecard import format_points, render_scorecard, render_with_autofix, scorecard_total
from career_os.worker.card import refresh_card
from career_os.worker.screen import model_gates, score_evidence
from career_os.worker.steps import RunContext, StepFailed, run_guarded
from career_os.worker.versions import ALL_KINDS, RESUME_KINDS, archive_current, record

COMPETITION_LABEL = {
    "niche_under_7d": "niche company, posted under 7 days ago",
    "mid_or_7_21d": "mid-size company, or posted 7–21 days ago",
    "bigtech_or_21d_plus": "big tech, or posted over 21 days ago",
}


@dataclass
class Gen:
    """Everything one generation attempt shares between steps."""

    cfg: object
    rules: object
    repo: object
    ctx: RunContext
    llm: Llm
    job: object
    profile: Profile
    lanes: list[str]
    lane_text: str
    system_text: str
    fact_files: dict[str, str]
    folder: Path
    stem: str
    now: datetime
    compiler: Compiler | None = None  # tests inject a fake pdflatex
    origin: str = "generated"  # "regenerated" when the user asked for it (FR-15)
    opened: dict[str, str] = field(default_factory=dict)  # profile file -> sha256, stored on every call row


def traced(g: "Gen", group: str, prompt, schema, user: str, max_tokens: int = 16000) -> Traced:
    """One traced structured call on the generation system text (TP ADR-0029)."""
    return g.llm.structured(
        group=group,
        prompt=prompt,
        subject=Subject("job", g.job.id),
        run_uid=g.ctx.run_uid,
        pipeline_run_id=g.ctx.run_id,
        twin_hashes=g.opened,
        system_text=g.system_text,
        user=user,
        schema=schema,
        max_tokens=max_tokens,
    )


MANUAL_EDIT_KEPT = "Resume was edited by hand; use Regenerate to replace it"


def run_generation(
    cfg, rules, repo, job_id: int, llm: Llm | None = None, compiler: Compiler | None = None
) -> None:
    job = repo.get_job_model(job_id)
    if job is None:
        return
    if not repo.claim(job_id, "awaiting_generation", "generating"):
        return  # another worker took it, or the user moved it meanwhile
    request = repo.get_job(job_id)["regenerate_request"]  # None, "all" or a section name
    current_tex = repo.current_artifacts(job_id).get("tex")
    if current_tex is not None and current_tex["origin"] == "manual_edit" and request is None:
        # FR-15: a manual edit is replaced only after the user confirmed Regenerate. Whatever else sent the
        # job here (Retry, a re-screen after a JD edit) stops before any model call or file change.
        repo.finish_generation(job_id, "needs_attention", MANUAL_EDIT_KEPT)
        return
    section = request if request not in (None, "all") else None
    if section is not None:
        run_id = repo.start_generation_run(job_id, "regenerate_section", seed={"request": section})
    else:
        run_id = repo.start_generation_run(job_id)
    ctx = RunContext(
        repo,
        run_id,
        job_id,
        failed_status="generation_failed",
        kind="regenerate_section" if section is not None else "generation",
    )
    model = llm or Llm(repo, rules.pricing, repo.settings)

    def body() -> None:
        g = _setup(cfg, rules, repo, ctx, model, job)
        g.compiler = compiler
        if request is not None:
            g.origin = "regenerated"
        if section is not None:
            regenerate_section(g, section)
            return
        archive_current(cfg, repo, job_id, ALL_KINDS)  # earlier versions → .versions/ before any write
        research = research_step(ctx, model, job)
        kit = kit_step(g, research)
        if kit.stop:
            return  # A.2 stop condition: no resume for a role that fails a hard gate
        draft = resume_step(g, kit)
        draft = truthful_draft(g, draft, "audit", "truth_fix", "reaudit")
        if draft is None:
            return  # needs_attention: Truthfulness FAIL after the one fix
        fitted = fit_step(g, draft, "fit")
        if fitted is None:
            return  # needs_attention: page fit not reached, or a fitted line failed Stage 0
        score_and_finalize(g, kit, fitted)

    run_guarded(ctx, body)
    if request is not None and repo.run_status(run_id) == "succeeded":
        repo.clear_regeneration(job_id)  # kept while failed or paused, so Retry continues the same request


def regenerate_section(g: Gen, section: str) -> None:
    """FR-15, one section: the stored kit (no new research or kit call), the current tex with that section
    rewritten by the model, then the same Stage 0, page fit, scoring and finalize as a full generation."""
    gen = g.repo.last_outputs_with(g.job.id, "generation", "kit")
    if gen is None or "research" not in gen:
        raise StepFailed("no application kit to regenerate from; use Regenerate whole resume")
    archive_current(g.cfg, g.repo, g.job.id, RESUME_KINDS)  # the kit stays current
    base = g.repo.current_artifacts(g.job.id).get("tex")
    if base is None:
        raise StepFailed("no resume to regenerate a section of; use Regenerate whole resume")
    tex = (g.cfg.data_dir / base["path"]).read_text(encoding="utf-8")
    kit = check_kit(g, gen["research"], KitResult.model_validate(gen["kit"]["kit"]), gen["kit"]["notes"])

    def go() -> dict:
        res = traced(
            g,
            "resume",
            regenerate_mod.PROMPT,
            ResumeFix,
            section_prompt(g.job, g.lane_text, kit_for_resume(kit), tex, section),
            max_tokens=32000,
        )
        return res.value.model_dump(mode="json")

    res = ResumeFix.model_validate(g.ctx.step("section", go))
    draft = Draft(
        reorder_sections(restore_preamble(res.tex, g.profile.template.text)),
        [c.model_dump() for c in res.claims],
    )
    draft = truthful_draft(g, draft, "audit", "truth_fix", "reaudit")
    if draft is None:
        return
    fitted = fit_step(g, draft, "fit")
    if fitted is None:
        return
    score_and_finalize(g, kit, fitted, kinds=RESUME_KINDS)


def _setup(cfg, rules, repo, ctx: RunContext, llm: Llm, job) -> Gen:
    row = repo.get_job(job.id)
    if row["lane_primary"]:
        primary, secondary = row["lane_primary"], row["lane_secondary"]
    else:
        lane = classify_lane(rules.lanes, job.title, job.signals)
        primary, secondary = lane.primary, lane.secondary
    lanes = [primary] + ([secondary] if secondary else [])
    labels = {k: v.label for k, v in rules.lanes.lanes.items()}
    lane_text = labels[primary] + (f" (secondary: {labels[secondary]})" if secondary else "")
    profile = load_profile(cfg.profile_dir, rules.lanes, twin_root=cfg.twin_root)
    # One system text for every generation call, so the whole ground truth is one cached prefix (§10.3).
    system_text, opened = ground_truth_system(
        profile, lanes, standards=True, rubric=True, template=True, gold=True
    )
    repo.save_profile_hashes(ctx.run_id, opened)
    fact_files = {
        profile.master.rel_path: profile.master.text,
        **{profile.lanes[k].rel_path: profile.lanes[k].text for k in lanes},
    }
    now = datetime.now(UTC)
    cfg.apps_dir.mkdir(parents=True, exist_ok=True)
    stem = repo.assign_stem(
        job.id,
        stem_for(now, job.company, job.title),
        lambda s: (cfg.apps_dir / s).exists(),  # a folder no job owns any more is never reused
    )
    folder = cfg.apps_dir / stem
    folder.mkdir(parents=True, exist_ok=True)
    return Gen(
        cfg,
        rules,
        repo,
        ctx,
        llm,
        job,
        profile,
        lanes,
        lane_text,
        system_text,
        fact_files,
        folder,
        stem,
        now,
        opened=opened,
    )


# ---------- 1. research ----------


def research_step(ctx: RunContext, llm: Llm, job) -> dict:
    """A.4 step 1: 4–6 cited sentences, with "could not verify" where true. Stored as a step output."""

    def go() -> dict:
        r = llm.research(
            prompt=research_mod.PROMPT,
            subject=Subject("job", job.id),
            run_uid=ctx.run_uid,
            pipeline_run_id=ctx.run_id,
            user=research_prompt(job),
        ).value
        return {"text": r.text, "citations": [list(c) for c in r.citations]}

    return ctx.step("research", go)


# ---------- 2. kit ----------


@dataclass(frozen=True)
class KitOutcome:
    raw: KitResult
    gates: list[GateResult]
    gate_failed: str | None
    capability: CapabilityBreakdown
    assessment: Assessment
    preferences: PreferenceSummary
    keywords: list[CheckedKeyword]
    coverage: int
    soft_asks: list[CheckedSoftAsk]
    swaps: list[CheckedSwap]
    card: CardInputs
    view: KitView
    stop: bool = False


def kit_step(g: Gen, research: dict) -> KitOutcome:
    rules = g.rules
    km = rules.scoring.keywordMap

    def call(retry_count: int | None = None) -> KitResult:
        return traced(
            g,
            "kit",
            kit_mod.PROMPT,
            KitResult,
            kit_prompt(
                g.job,
                g.lane_text,
                g.profile.settings,
                rules.scoring,
                research["text"],
                keyword_retry_count=retry_count,
            ),
        ).value

    def go() -> dict:
        res, notes = call(), []
        n = sum(1 for k in res.keywords if k.tier == "must")
        if not km.minKeywords <= n <= km.maxKeywords:  # one retry with the count stated, then accept
            res = call(n)
            n = sum(1 for k in res.keywords if k.tier == "must")
            if not km.minKeywords <= n <= km.maxKeywords:
                notes.append(
                    f"Keyword map has {n} must-have keywords (asked for {km.minKeywords}–{km.maxKeywords})."
                )
        return {"kit": res.model_dump(mode="json"), "notes": notes}

    stored = g.ctx.step("kit", go)
    out = check_kit(g, research, KitResult.model_validate(stored["kit"]), stored["notes"])
    (g.folder / f"{g.stem}_application_kit.md").write_text(render_kit(out.view), encoding="utf-8")
    refresh_card(g.repo, g.rules, g.job.id, inputs=out.card)  # verdict, outlook, badge, first move (code)
    # The user pressed Generate anyway: the kit re-check does not stop the job (§10.4).
    if out.gate_failed and not g.repo.get_job(g.job.id)["gate_override"]:
        _record_artifact(g, "kit", f"{g.stem}_application_kit.md")
        g.repo.remove_generating(g.job.id, "gate_failed", out.gate_failed, g.now.isoformat())
        return replace(out, stop=True)
    return out


def check_kit(g: Gen, research: dict, kit: KitResult, notes: list[str]) -> KitOutcome:
    """Code checks on the model's kit (§10.5, §10.7): gates and the proof rule, quotes, coverage, verdict."""
    rules, job = g.rules, g.job
    row = g.repo.get_job(job.id)
    gates_in = kit.gates if job.jdText.strip() else _silent(kit.gates)
    screened = {x["gate"]: x["outcome"] for x in _json_list(row["gate_results"])}
    gates: list[GateResult] = []
    for gr in model_gates(
        rules, job.title, gates_in.location, gates_in.experience, gates_in.workAuthorization
    ):
        checked, _ = apply_proof_rule(gr, job.jdText)
        gates.append(checked)
    failed = next((x for x in gates if x.outcome == "fail"), None)
    gate_failed = f"GATE FAILED: {failed.gate} — {failed.evidence_line or ''}" if failed else None
    # A new open question (screening had passed this gate) is a reason to verify; one the user already
    # approved in review is not (§10.4).
    gate_unclear = any(x.outcome == "unclear" and screened.get(x.gate) == "pass" for x in gates)

    score = score_evidence(rules, kit.evidence, kit.fit, job, g.profile.settings, g.fact_files)
    cap, a = score.capability, score.assessment
    keywords = check_keywords(kit.keywords, g.fact_files)
    cov = coverage_pct(keywords)
    swaps = check_swaps(kit.phrasingSwaps, g.fact_files)
    uncovered = {k.keyword for k in keywords if k.tier == "must" and not k.covered}
    fix_keywords = list(dict.fromkeys(s.keyword for s in swaps if s.ok and s.keyword in uncovered))
    soft = check_soft_asks(kit.softAsks, g.fact_files)
    weights = rules.scoring.capability.requirements.weights
    total_w = sum(weights[i.importance] for i in a.scored)
    direct_w = sum(weights[i.importance] for i in a.scored if i.label == "Direct")
    card = CardInputs(
        cap_low=cap.low,
        cap_high=cap.high,
        insufficient=cap.insufficient,
        central_unsupported=cap.central_unsupported,
        gate_failed=failed is not None,
        gate_unclear=gate_unclear,
        preferences_outside=score.preferences.outside,
        coverage_pct=cov,
        coverage_target=rules.scoring.keywordMap.targetCoveragePct,
        coverage_gap_closable=kit.judgement.coverageGapClosable and bool(fix_keywords),
        fix_keywords=fix_keywords,
        direct_share=(direct_w / total_w) if total_w else None,
        scope=kit.fit.scope,
        competition=kit.judgement.competition,
        company_type=kit.judgement.companyType,
        outreach_hook=kit.outreachHook,
        pitch60s=kit.pitch60s,
    )
    settings = g.repo.settings()
    verdict = card_verdict(card, int(settings["fit.passCutoff"]), int(settings["fit.reviewBandFloor"]))
    access = access_from_contacts(g.repo.contact_statuses_for(job.id))
    view = KitView(
        company=job.company,
        title=job.title,
        stem=g.stem,
        lane=g.lane_text,
        research=research["text"],
        citations=[tuple(c) for c in research["citations"]],
        gates=gates,
        gate_failed=gate_failed,
        capability=cap,
        assessment=a,
        soft_asks=soft,
        preferences=score.preferences,
        outlook=card_outlook(rules.scoring.outlook, card, access),
        access=ACCESS_LABEL[access],
        competition=COMPETITION_LABEL[kit.judgement.competition],
        company_type=rules.networking.companyTypes[kit.judgement.companyType],
        verdict=verdict,
        keywords=keywords,
        coverage_pct=cov,
        target_pct=card.coverage_target,
        swaps=swaps,
        cannot_cover=kit.cannotCover,
        proof_links=three_proof_links(kit.proofLinks),
        outreach_hook=kit.outreachHook,
        pitch60s=kit.pitch60s,
        notes=notes,
    )
    return KitOutcome(
        kit, gates, gate_failed, cap, a, score.preferences, keywords, cov, soft, swaps, card, view
    )


def _silent(gates: KitGates) -> KitGates:
    """§6.2.2: with no JD text every model gate is silent → pass."""
    return KitGates(
        location=LocationReading(category="silent", evidenceLine=None),
        workAuthorization=WorkAuthReading(category="silent", evidenceLine=None),
        experience=ExperienceReading(
            minYears=None,
            isHardMinimum=False,
            includesInternships=False,
            alternativeMet=False,
            ambiguous=False,
            evidenceLine=None,
        ),
    )


def _json_list(raw: str | None) -> list[dict]:
    return json.loads(raw) if raw else []


def _record_artifact(g: Gen, kind: str, name: str) -> int:
    """Records one artifact version and returns its version number."""
    return record(g.cfg, g.repo, g.job.id, kind, g.folder / name, g.origin)


def store_provenance(
    repo,
    job_id: int,
    tex_version: int,
    tex: str,
    claims: list[ClaimIn] | None,
    fact_files: dict[str, str],
    keywords: list[str],
    run_uid: str | None = None,
) -> None:
    """Classify every item of the new tex and store the rows in `resume_lines` (PRE-2). F:truth_fail with the
    line numbers is recorded once per artifact when any line has no source."""
    truth = TruthRepo(repo)
    art = truth.artifact(job_id, "tex", tex_version)
    if art is None:
        return
    first = not truth.lines(art["id"])
    lines = classify(items_with_sections(tex), claims, fact_files, keywords)
    truth.replace_lines(art["id"], lines)
    red = [ln.line_no for ln in lines if ln.cls == "no_source"]
    if red and first:
        feedback.record(
            repo,
            "truth_fail",
            subject_type="job",
            subject_id=job_id,
            run_uid=run_uid,
            detail={"lines": red, "artifactId": art["id"], "source": "provenance"},
        )


# ---------- 3. resume ----------


@dataclass(frozen=True)
class Draft:
    tex: str
    claims: list[dict]  # Claim.model_dump(): resumeText, sourceQuote, sourceFile


def kit_for_resume(kit: KitOutcome) -> dict:
    """The checked kit the resume is tailored to: only verified coverage and accepted swaps."""
    return {
        "keywords": [
            {
                "keyword": k.keyword,
                "orGroup": k.group,
                "tier": k.tier,
                "covered": k.covered,
                "proof": k.proving_quote,
            }
            for k in kit.keywords
        ],
        "mustHaveCoveragePct": kit.coverage,
        "phrasingSwaps": [
            {"keyword": s.keyword, "before": s.before, "after": s.after} for s in kit.swaps if s.ok
        ],
        "cannotCover": kit.raw.cannotCover,
        "softAsks": [
            {"ask": s.ask, "label": s.label, "proof": s.proving_quote, "resumeWording": s.resume_surface}
            for s in kit.soft_asks
        ],
        "proofLinks": [{"claim": p.claim, "url": p.url} for p in kit.view.proof_links],
        "evidence": [
            {"requirement": r.requirement, "importance": r.importance, "label": r.label}
            for r in kit.assessment.scored + kit.assessment.preferred
        ],
    }


def resume_step(g: Gen, kit: KitOutcome) -> Draft:
    """A.5 Pass A / B / C / Assemble. The pass tables stay in the run outputs only (never saved as files)."""

    def go() -> dict:
        res = traced(
            g,
            "resume",
            resume_mod.PROMPT,
            ResumeResult,
            resume_prompt(g.job, g.lane_text, g.profile.settings, kit_for_resume(kit)),
            max_tokens=32000,
        )
        return res.value.model_dump(mode="json")

    res = ResumeResult.model_validate(g.ctx.step("resume", go))
    return Draft(
        reorder_sections(restore_preamble(res.tex, g.profile.template.text)),
        [c.model_dump() for c in res.claims],
    )


# ---------- 4. Stage 0: code checks, model audit, one fix ----------


def stage0_failures(g: Gen, draft: Draft) -> list[str]:
    """Static LaTeX checks plus the code part of Stage 0 (quotes, numbers, a claim for every line)."""
    pf = g.rules.scoring.pageFit
    static = static_checks(draft.tex, g.profile.template.text, pf.minBulletsPerEntry, pf.maxBulletsPerEntry)
    claims = [ClaimIn(c["resumeText"], c["sourceQuote"], c.get("sourceFile")) for c in draft.claims]
    return [f"LaTeX: {p}" for p in static] + code_stage0(claims, item_texts(draft.tex), g.fact_files)


def audit_step(g: Gen, draft: Draft, name: str) -> list[str]:
    """Code first; the model audit runs only when code passes (a code FAIL is already a FAIL)."""

    def go() -> dict:
        code = stage0_failures(g, draft)
        if code:
            return {"failures": code, "model": None}
        res = traced(g, "audit", audit_mod.PROMPT, AuditResult, audit_prompt(draft.tex)).value
        fails = [f"{f.resumeText} ({f.reason})" for f in res.failures]
        if res.verdict == "FAIL" and not fails:
            fails = ["model audit returned FAIL with no detail"]  # fail closed
        return {"failures": fails, "model": res.verdict}

    return g.ctx.step(name, go)["failures"]


def fix_step(g: Gen, draft: Draft, name: str, user: str, purpose: str) -> Draft:
    def go() -> dict:
        prompt = fix_mod.PROMPT_TRUTH_FIX if purpose == "truth_fix" else fix_mod.PROMPT_AUTOFIX
        res = traced(g, "resume", prompt, ResumeFix, user, max_tokens=32000)
        return res.value.model_dump(mode="json")

    res = ResumeFix.model_validate(g.ctx.step(name, go))
    if res.unchanged:
        return draft
    return Draft(
        reorder_sections(restore_preamble(res.tex, g.profile.template.text)),
        [c.model_dump() for c in res.claims],
    )


def truthful_draft(g: Gen, draft: Draft, audit: str, fix: str, reaudit: str) -> Draft | None:
    """Stage 0, then at most one truth fix and a re-audit. A second FAIL → needs_attention (fail closed)."""
    first_audit_cached = audit in g.ctx.outputs
    failures = audit_step(g, draft, audit)
    if not failures:
        return draft
    if not first_audit_cached:  # F:truth_fail, before the fix pass (a Retry reuses the audit: not again)
        _truth_fail(g, failures)
    draft = fix_step(g, draft, fix, truth_fix_prompt(draft.tex, draft.claims, failures), "truth_fix")
    failures = audit_step(g, draft, reaudit)
    if not failures:
        return draft
    _truth_fail(g, failures, final=True)
    write_tex(g, draft)
    _record_artifact(g, "tex", f"{g.stem}_Resume.tex")  # kept for the user to read and edit (§20)
    g.repo.finish_generation(
        g.job.id, "needs_attention", f"Truthfulness FAIL — {failures[0]}", truthfulness="FAIL"
    )
    return None


def _truth_fail(g: Gen, failures: list[str], final: bool = False) -> None:
    feedback.record(
        g.repo,
        "truth_fail",
        subject_type="job",
        subject_id=g.job.id,
        run_uid=g.ctx.run_uid,
        detail={"lines": failures, "final": final},
    )


def write_tex(g: Gen, draft: Draft) -> Path:
    path = g.folder / f"{g.stem}_Resume.tex"
    path.write_text(draft.tex, encoding="utf-8", newline="\n")
    return path


# ---------- 5. compile + page fit ----------


@dataclass(frozen=True)
class Fitted:
    draft: Draft
    fit: FitResult


def fit_step(g: Gen, draft: Draft, prefix: str, finish: bool = True) -> Fitted | None:
    """Compile and fit to one page (§11.4). Model edits are stored per iteration, so Retry replays them;
    compiling is cheap and is simply run again. Returns None on failure, after setting needs_attention
    unless `finish` is false (the auto-fix pass falls back to the version it started from)."""

    def ask(req: EditRequest) -> FitEdit:
        def go() -> dict:
            res = traced(
                g,
                "resume",
                fit_edit_mod.PROMPT,
                FitEdit,
                fit_edit_prompt(
                    req.kind, req.tex, req.report, req.errors, g.profile.settings.optionalOldestEntryLabel
                ),
                max_tokens=32000,
            )
            return res.value.model_dump(mode="json")

        edit = FitEdit.model_validate(g.ctx.step(f"{prefix}_edit_{req.n}", go))
        return edit.model_copy(update={"tex": reorder_sections(edit.tex)})

    g.ctx.mark(prefix)
    result = fit_loop(
        draft.tex,
        draft.claims,
        folder=g.folder,
        stem=g.stem,
        latex_bin=g.cfg.latex_bin,
        rules=g.rules.scoring.pageFit,
        template=g.profile.template.text,
        fact_files=g.fact_files,
        ask_edit=ask,
        compiler=g.compiler,
    )
    g.ctx.outputs[f"{prefix}_report"] = result.summary()
    g.repo.save_run_outputs(g.ctx.run_id, g.ctx.outputs)
    fitted = Draft(result.tex, result.claims)
    if not result.ok:
        if finish:
            _record_artifact(g, "tex", write_tex(g, fitted).name)  # the user can edit it (§20)
            g.repo.finish_generation(g.job.id, "needs_attention", result.detail)
        return None
    if result.changed:  # content changed during fitting: the code part of Stage 0 again (§11.4)
        failures = stage0_failures(g, fitted)
        if failures:
            if finish:
                _truth_fail(g, failures, final=True)
                g.repo.finish_generation(
                    g.job.id, "needs_attention", f"Truthfulness FAIL — {failures[0]}", truthfulness="FAIL"
                )
            return None
    return Fitted(fitted, result)


# ---------- 6. score, one auto-fix, finalize ----------

CRITERIA = {"ats": 30, "evidence": 20, "impact": 15, "relevance": 15, "verbs": 10}


def score_step(g: Gen, kit: KitOutcome, fitted: Fitted, name: str) -> dict:
    """Model-judged rows clamped to their bands; the format row from PAGE METRICS (code, §10.6)."""

    def go() -> dict:
        user = scoring_prompt(fitted.draft.tex, g.job.jdText, kit.coverage)
        res = traced(g, "audit", scoring_mod.PROMPT, ScoreResult, user)
        return res.value.model_dump(mode="json") | {"llmCallId": res.llm_call_id}

    report = fitted.fit.report
    assert report is not None
    raw = g.ctx.step(name, go)
    return clamp_scores(raw, format_points(report)) | {"llmCallId": raw.get("llmCallId")}


def clamp_scores(raw: dict, format_row: int, truthfulness: str = "PASS", detail: str = "") -> dict:
    """Model-judged rows clamped to their bands, plus the format row and truthfulness from code (§10.6)."""
    s = {k: max(0, min(mx, int(raw[k]))) for k, mx in CRITERIA.items()}
    s |= {k: raw[k] for k in ("keywordMatchPct", "uncovered", "softSurfaced", "softUnsourced")}
    s |= {"weakest": raw["weakest"], "weakestNote": raw["weakestNote"]}
    s |= {"format": format_row, "truthfulness": truthfulness, "truthfulnessDetail": detail}
    s["total"] = scorecard_total(s)
    return s


def autofix_target(s: dict, r) -> str | None:
    """Which criterion the one auto-fix pass works on, or None when no fix is needed (A.5 score gate)."""
    if s["total"] < r.sendThreshold:
        return s["weakest"]
    if s["impact"] < r.autoFixIfImpactBelow:
        return "Impact & XYZ structure (metric-first reorder)"
    if s["verbs"] < r.autoFixIfVerbBelow:
        return "Verb & language quality (dedupe repeated verbs)"
    return None


def score_and_finalize(g: Gen, kit: KitOutcome, fitted: Fitted, kinds: tuple[str, ...] = ALL_KINDS) -> None:
    rr = g.rules.scoring.resume
    threshold = int(g.repo.settings()["resume.sendThreshold"])
    rr = rr.model_copy(update={"sendThreshold": threshold})
    company, role = g.job.company, g.job.title
    before = score_step(g, kit, fitted, "score")
    before_card = render_scorecard(company, role, before, fitted.fit.report, threshold)
    final, final_fit, after_card, note = before, fitted, None, ""

    target = autofix_target(before, rr) if rr.maxAutoFixPasses >= 1 else None
    if target is not None:
        g.ctx.mark("autofix")
        kept = {p: p.read_bytes() for p in _artifact_paths(g)[1:3] if p.exists()}  # tex, pdf
        prompt = autofix_prompt(fitted.draft.tex, fitted.draft.claims, target, before["weakestNote"])
        fixed = fix_step(g, fitted.draft, "autofix", prompt, "autofix")
        refit = None if fixed is fitted.draft else fit_step(g, fixed, "autofix_fit", finish=False)
        failures = audit_step(g, refit.draft, "autofix_audit") if refit is not None else []
        if refit is not None and not failures:
            final, final_fit = score_step(g, kit, refit, "rescore"), refit
            after_card = render_scorecard(company, role, final, refit.fit.report, threshold)
        else:  # keep the truthful version it started from
            for p, data in kept.items():
                p.write_bytes(data)
            reason = (
                "returned unchanged"
                if fixed is fitted.draft
                else "page fit not reached"
                if refit is None
                else f"Stage 0 failed: {failures[0]}"
            )
            note = f"\nAuto-fix not applied ({reason}); the scorecard above stands.\n"

    kit_name, tex_path, pdf_path, card_path = _artifact_paths(g)
    tex_path.write_text(final_fit.draft.tex, encoding="utf-8", newline="\n")
    card_path.write_text(render_with_autofix(before_card, after_card) + note, encoding="utf-8")
    cleanup(g.folder)
    tex_version = None
    for kind, path in (("kit", kit_name), ("tex", tex_path), ("pdf", pdf_path), ("scorecard", card_path)):
        if kind in kinds:  # a section regeneration leaves the kit as it is
            version = _record_artifact(g, kind, path.name)
            if kind == "tex":
                tex_version = version
    if tex_version is not None:  # per-line provenance of the new resume (PRE-2)
        store_provenance(
            g.repo,
            g.job.id,
            tex_version,
            final_fit.draft.tex,
            [ClaimIn(c["resumeText"], c["sourceQuote"], c.get("sourceFile")) for c in final_fit.draft.claims],
            g.fact_files,
            [k.keyword for k in kit.raw.keywords],
            g.ctx.run_uid,
        )
    total = final["total"]
    feedback.record(
        g.repo,
        "resume_score",
        llm_call_id=final.get("llmCallId"),
        subject_type="job",
        subject_id=g.job.id,
        run_uid=g.ctx.run_uid,
        detail={"total": total, "threshold": threshold},
    )
    if total >= threshold:  # Stage 0 has passed to get here
        g.repo.finalize_ready(g.job.id, total, kit.coverage, datetime.now(UTC).isoformat())
    else:
        when = "after auto-fix" if target is not None else "(auto-fix off)"
        g.repo.finish_generation(
            g.job.id,
            "needs_attention",
            f"score {total} {when} (weakest: {final['weakest']})",
            truthfulness="PASS",
            resume_score=total,
            keyword_coverage=kit.coverage,
        )


def _artifact_paths(g: Gen) -> tuple[Path, Path, Path, Path]:
    f, s = g.folder, g.stem
    return (
        f / f"{s}_application_kit.md",
        f / f"{s}_Resume.tex",
        f / f"{s}_Resume.pdf",
        f / f"{s}_Resume_scorecard.md",
    )
