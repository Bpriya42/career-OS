"""Screening (plan §10.4): code gates first ($0), then one cheap model call, then code decides."""

from dataclasses import dataclass
from datetime import UTC, datetime
from types import SimpleNamespace

from career_os.domain.capability import (
    Assessment,
    CapabilityBreakdown,
    Requirement,
    assess_requirements,
    compute_capability,
)
from career_os.domain.decision import Decision
from career_os.domain.gates import (
    GateReport,
    GateResult,
    SoftFlag,
    apply_proof_rule,
    code_soft_flags,
    experience_outcome,
    holds,
    map_category,
    seniority_title_gate,
    start_date_flag,
)
from career_os.domain.lanes import classify_lane
from career_os.domain.models import Job
from career_os.domain.preferences import (
    PreferenceInputs,
    PreferenceSummary,
    compute_preferences,
    salary_bucket,
)
from career_os.domain.routing import route_after_screening, route_title_gate
from career_os.llm.client import Llm, Subject
from career_os.llm.context import ground_truth_system
from career_os.llm.schemas import ExperienceReading, LocationReading, ScreeningResult, WorkAuthReading
from career_os.obs import decisions
from career_os.profile import ProfileSettings, load_profile
from career_os.prompts.screening import PROMPT as SCREENING_PROMPT
from career_os.prompts.screening import screening_prompt
from career_os.rules import rule_ref
from career_os.worker.steps import RunContext, run_guarded

ENTRY_TITLE = ("new grad", "entry", "junior", "associate", "early career", "university grad", " i ", " 1 ")
NO_JD = SoftFlag("no_jd_text", "No JD text — screened on title only")


def run_screening(cfg, rules, repo, job_id: int, llm: Llm | None = None) -> None:
    job = repo.get_job_model(job_id)  # JobDraft + db fields
    if job is None:
        return
    if not repo.claim(job_id, "awaiting_screening", "screening"):
        return  # another worker took it, or the user moved it meanwhile
    run_id = repo.start_run(job_id, "screening")
    ctx = RunContext(repo, run_id, job_id, failed_status="screening_failed", kind="screening")

    def body() -> None:
        now = datetime.now(UTC)
        settings = repo.settings()
        pass_cutoff, review_floor = int(settings["fit.passCutoff"]), int(settings["fit.reviewBandFloor"])
        lane = classify_lane(rules.lanes, job.title, job.signals)
        title_gate, title_flags = seniority_title_gate(rules.gates, job.title)
        senior = title_gate.outcome == "unclear"
        if senior and repo.get_job(job_id)["title_review_approved"]:
            title_gate = GateResult(
                "seniority_title", "pass", title_gate.category, job.title, "code", "approved by user"
            )
            title_flags.append(SoftFlag("senior_title", f"Approved for screening: {job.title}"))
        if not title_gate.passed:  # removed, or held for review, before any model call
            report = GateReport([title_gate], title_flags)
            route = route_title_gate(title_gate)
            repo.apply_screening(job_id, lane=lane, report=report, score=None, route=route, at=now)
            _record_routing(repo, rules, job_id, report, None, route, pass_cutoff, review_floor)
            return

        profile = load_profile(cfg.profile_dir, rules.lanes, twin_root=cfg.twin_root)
        lanes = [lane.primary] + ([lane.secondary] if lane.secondary else [])
        system_text, opened = ground_truth_system(profile, lanes)
        repo.save_profile_hashes(run_id, opened)
        model = llm or Llm(repo, rules.pricing, repo.settings)
        labels = {k: v.label for k, v in rules.lanes.lanes.items()}
        res = ctx.step(
            "screen",
            lambda: model.structured(
                group="screening",
                prompt=SCREENING_PROMPT,
                subject=Subject("job", job_id),
                run_uid=ctx.run_uid,
                pipeline_run_id=run_id,
                twin_hashes=opened,
                system_text=system_text,
                user=screening_prompt(
                    job, lane, profile.settings, labels.__getitem__, rules.scoring, senior_title=senior
                ),
                schema=ScreeningResult,
            ).value.model_dump(mode="json"),
        )
        res = ScreeningResult.model_validate(res)
        no_jd = not job.jdText.strip()
        if no_jd:  # §6.2.2: with no JD every model gate is silent → pass
            res = _silent_gates(res)

        # gates: category → outcome, then the proof rule
        gates = [
            title_gate,
            *model_gates(rules, job.title, res.location, res.experience, res.workAuthorization),
        ]
        flags: list[SoftFlag] = [
            *title_flags,
            *code_soft_flags(rules.gates, job, profile.settings.salaryFloorUsd, now),
        ]
        flags += [SoftFlag(f.kind, f.detail) for f in res.softFlags]
        if no_jd:
            flags.append(NO_JD)
        checked = []
        for g in gates:
            g2, extra = apply_proof_rule(g, job.jdText)
            checked.append(g2)
            if extra:
                flags.append(extra)
        if res.fit.salary == "below_floor" and not any(f.kind == "salary_below_floor" for f in flags):
            flags.append(SoftFlag("salary_below_floor", "JD salary below floor (model reading)"))
        sd = start_date_flag(res.statedStartDate, profile.settings.availableFrom)
        if sd:
            flags.append(sd)
        report = GateReport(checked, flags)

        # evidence → capability; preferences beside it, never in it
        fact_files = {
            profile.master.rel_path: profile.master.text,
            **{profile.lanes[k].rel_path: profile.lanes[k].text for k in lanes},
        }
        score = score_screening(rules, res, job, profile.settings, fact_files)
        route = route_after_screening(
            report, score.capability, holds(rules.gates, flags), pass_cutoff, review_floor
        )
        repo.apply_screening(job_id, lane=lane, report=report, score=score, route=route, at=now)
        _record_routing(repo, rules, job_id, report, score, route, pass_cutoff, review_floor)

    run_guarded(ctx, body)


def _record_routing(
    repo, rules, job_id: int, report, score, route, pass_cutoff: int, review_floor: int
) -> None:
    """D:routing (TP ADR-0031): the inputs and rule version behind the route."""
    decisions.record(
        repo,
        Decision(
            kind="routing",
            subject_type="job",
            subject_id=job_id,
            inputs={
                "fitTotal": score.capability.low if score is not None else None,
                "fitHigh": score.capability.high if score is not None else None,
                "gates": {g.gate: g.outcome for g in report.gates},
                "passCutoff": pass_cutoff,
                "reviewBandFloor": review_floor,
            },
            rule_ref=rule_ref(rules, "scoring.json"),
            result={"to": route.to, "reason": route.reason},
            result_key=route.to,
        ),
    )


def model_gates(rules, title: str, location, experience, wa) -> list[GateResult]:
    """The three model-classified gates, category → outcome via rules/gates.json (proof rule not applied)."""
    entry = any(x in f" {title.lower()} " for x in ENTRY_TITLE)
    exp_outcome, exp_cat = experience_outcome(rules.gates, experience, entry)
    return [
        GateResult(
            "location",
            map_category(rules.gates, "location", location.category),
            location.category,
            location.evidenceLine,
            "model",
        ),
        GateResult("experience_required", exp_outcome, exp_cat, experience.evidenceLine, "model"),
        GateResult(
            "work_authorization",
            map_category(rules.gates, "work_authorization", wa.category),
            wa.category,
            wa.evidenceLine,
            "model",
        ),
    ]


@dataclass(frozen=True)
class ScreeningScore:
    capability: CapabilityBreakdown
    assessment: Assessment
    preferences: PreferenceSummary
    policy_version: str
    rules_version: str


def score_screening(
    rules, res: ScreeningResult, job: Job, s: ProfileSettings, fact_files: dict[str, str]
) -> ScreeningScore:
    """Buckets and labels from the model; every quote checked and every point added by code."""
    return score_evidence(rules, res.mustHaves, res.fit, job, s, fact_files)


def score_evidence(
    rules, must_haves, fit, job: Job, s: ProfileSettings, fact_files: dict[str, str]
) -> ScreeningScore:
    """Shared by screening and the kit step (which re-reads the evidence with the stronger model)."""
    res = SimpleNamespace(fit=fit)
    reqs = [
        Requirement(m.requirement, m.importance, m.label, m.jdQuote, m.provingQuote, m.sourceFile, m.gapNote)
        for m in must_haves
    ]
    assessment = assess_requirements(
        reqs, job.jdText, fact_files, rules.scoring.capability.requirements.skillAliases
    )
    j = res.fit.justifications.model_dump()
    capability = compute_capability(
        rules.scoring.capability, assessment, res.fit.centralWork, res.fit.scope, j
    )
    salary = salary_bucket(
        res.fit.salary,
        job.salaryMax or job.salaryMin,
        job.salaryCurrency,
        s.salaryFloorUsd,
        s.salaryTargetUsd,
    )
    preferences = compute_preferences(
        rules.scoring.preference,
        PreferenceInputs(
            work_lane=res.fit.workLane,
            title_lane=res.fit.titleLane,
            location=res.fit.location,
            salary=salary,
            sponsorship=res.fit.sponsorship,
            ai_signal_count=len(res.fit.aiSignals),
            justifications=j,
        ),
    )
    return ScreeningScore(
        capability, assessment, preferences, rules.scoring.policyVersion, rules.rulesVersion
    )


def _silent_gates(res: ScreeningResult) -> ScreeningResult:
    return res.model_copy(
        update={
            "location": LocationReading(category="silent", evidenceLine=None),
            "workAuthorization": WorkAuthReading(category="silent", evidenceLine=None),
            "experience": ExperienceReading(
                minYears=None,
                isHardMinimum=False,
                includesInternships=False,
                alternativeMet=False,
                ambiguous=False,
                evidenceLine=None,
            ),
        }
    )
