"""Screening (plan §10.4): code gates first ($0), then one cheap model call, then code decides."""

from datetime import UTC, datetime

from career_os.domain.fit import FitInputs, MustHaveCounts, compute_fit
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
from career_os.domain.routing import route_after_screening
from career_os.domain.verify import verify_quote
from career_os.llm.client import Llm
from career_os.llm.context import ground_truth_system
from career_os.llm.schemas import ExperienceReading, LocationReading, ScreeningResult, WorkAuthReading
from career_os.profile import ProfileSettings, load_profile
from career_os.prompts.screening import screening_prompt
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
    ctx = RunContext(repo, run_id, job_id, failed_status="screening_failed")

    def body() -> None:
        now = datetime.now(UTC)
        settings = repo.settings()
        pass_cutoff, review_floor = int(settings["fit.passCutoff"]), int(settings["fit.reviewBandFloor"])
        lane = classify_lane(rules.lanes, job.title, job.signals)
        title_gate, title_flags = seniority_title_gate(rules.gates, job.title)
        if not title_gate.passed:
            report = GateReport([title_gate], title_flags)
            route = route_after_screening(report, None, [], pass_cutoff, review_floor)
            repo.apply_screening(job_id, lane=lane, report=report, fit=None, route=route, at=now)
            return

        profile = load_profile(cfg.profile_dir, rules.lanes)
        lanes = [lane.primary] + ([lane.secondary] if lane.secondary else [])
        system_text, opened = ground_truth_system(profile, lanes)
        repo.save_profile_hashes(run_id, opened)
        model = llm or Llm(repo, rules.pricing, repo.settings)
        labels = {k: v.label for k, v in rules.lanes.lanes.items()}
        res = ctx.step(
            "screen",
            lambda: model.structured(
                step="screening",
                run_id=run_id,
                purpose="screening",
                system_text=system_text,
                user=screening_prompt(job, lane, profile.settings, labels.__getitem__),
                schema=ScreeningResult,
            ).model_dump(mode="json"),
        )
        res = ScreeningResult.model_validate(res)
        no_jd = not job.jdText.strip()
        if no_jd:  # §6.2.2: with no JD every model gate is silent → pass
            res = _silent_gates(res)

        # gates: category → outcome, then the proof rule
        entry = any(x in f" {job.title.lower()} " for x in ENTRY_TITLE)
        exp_outcome, exp_cat = experience_outcome(rules.gates, res.experience, entry)
        wa = res.workAuthorization
        gates = [
            title_gate,
            GateResult(
                "location",
                map_category(rules.gates, "location", res.location.category),
                res.location.category,
                res.location.evidenceLine,
                "model",
            ),
            GateResult("experience_required", exp_outcome, exp_cat, res.experience.evidenceLine, "model"),
            GateResult(
                "work_authorization",
                map_category(rules.gates, "work_authorization", wa.category),
                wa.category,
                wa.evidenceLine,
                "model",
            ),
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

        # evidence → fit
        fact_files = {
            profile.master.rel_path: profile.master.text,
            **{profile.lanes[k].rel_path: profile.lanes[k].text for k in lanes},
        }
        counts = {"Direct": 0, "Transferable": 0, "Unknown": 0, "Missing": 0}
        for mh in res.mustHaves:
            label = mh.label
            if (
                label in ("Direct", "Transferable")
                and verify_quote(mh.provingQuote, mh.sourceFile, fact_files) is None
            ):
                label = "Unknown"
            counts[label] += 1
        fit = compute_fit(rules.scoring.fit, inputs_from(res, counts, job, profile.settings))

        route = route_after_screening(report, fit.total, holds(rules.gates, flags), pass_cutoff, review_floor)
        repo.apply_screening(job_id, lane=lane, report=report, fit=fit, route=route, at=now)

    run_guarded(ctx, body)


def inputs_from(res: ScreeningResult, counts: dict[str, int], job: Job, s: ProfileSettings) -> FitInputs:
    """Buckets from the model; salary from code when the job has a structured USD salary."""
    salary = res.fit.salary
    top = job.salaryMax or job.salaryMin
    if top is not None and (job.salaryCurrency or "USD") == "USD":
        if top >= s.salaryTargetUsd:
            salary = "at_or_above_target"
        elif top >= s.salaryFloorUsd:
            salary = "between_floor_and_target"
        else:
            salary = "below_floor"
    return FitInputs(
        must_haves=MustHaveCounts(
            counts["Direct"], counts["Transferable"], counts["Unknown"], counts["Missing"]
        ),
        responsibilities=res.fit.responsibilities,
        title_lane=res.fit.titleLane,
        seniority_yoe=res.fit.seniorityYoe,
        location=res.fit.location,
        salary=salary,
        sponsorship=res.fit.sponsorship,
        ai_signal_count=len(res.fit.aiSignals),
        justifications=res.fit.justifications.model_dump(),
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
