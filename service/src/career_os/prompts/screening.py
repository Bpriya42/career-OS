"""Screening prompt (plan §16.2). Job data goes here, in the user message, never in the cached system text."""

from collections.abc import Callable

from career_os.domain.lanes import LaneResult
from career_os.domain.models import Job
from career_os.profile import ProfileSettings


def jd_block(jd_text: str) -> str:
    jd = jd_text.strip()
    if jd:
        return f"<job_description>\n{jd}\n</job_description>"
    return (
        "JOB DESCRIPTION: none attached. Judge from the fields above only, say so in every justification, "
        "and never invent JD requirements. Gates you cannot judge pass with evidenceLine null."
    )


def fmt_salary(job: Job) -> str:
    if job.salaryMin is None and job.salaryMax is None:
        return "Not listed"
    cur = job.salaryCurrency or "USD"
    lo, hi = job.salaryMin, job.salaryMax
    if lo is not None and hi is not None and lo != hi:
        return f"{lo:,}–{hi:,} {cur}"
    return f"{(hi or lo):,} {cur}"


def screening_prompt(
    job: Job, lane: LaneResult, settings: ProfileSettings, lane_label: Callable[[str], str]
) -> str:
    secondary = f" (secondary: {lane_label(lane.secondary)})" if lane.secondary else ""
    return f"""Screen this role against candidate_archetype.md Stages 1–3. Return only the requested JSON.

ROLE: {job.title} at {job.company}
Location: {job.location or "Not specified"} | Arrangement: {job.workMode}
Salary: {fmt_salary(job)}
Employment type: {job.employmentType or "Not specified"}
Key signals: {job.signals or "None noted"}
Lane (auto-classified): {lane_label(lane.primary)}{secondary}
Candidate work-authorisation facts (current, from the candidate): {settings.workAuthorization.notes}

{jd_block(job.jdText)}

1. GATES. Classify what the JD says; do not decide pass or fail yourself.
   - location: pick one category; quote the exact JD line (null only for silent). If the stated country conflicts with other signals (currency, office tags), use us_listed_conflicting_signals.
   - experience: minYears = the low end of the required range; isHardMinimum is false for "preferred", "ideally", "nice to have"; alternativeMet is true only if the JD offers an alternative path (e.g. "or MS + 2 years", "or equivalent") that the ground-truth files show the candidate meets; quote the line.
   - workAuthorization: pick one category; if lines conflict, pick the strictest and quote it. Use the candidate's current work-authorisation facts above only to understand the wording, not to change the category.
   - statedStartDate: only if the JD states a required start date.
   The seniority-title gate is checked separately; skip it.
2. SOFT FLAGS: report single_person_ai_team or research_only only if the JD shows it.
3. EVIDENCE MAP: every must-have requirement (only clauses addressed to the applicant; company marketing sentences are never requirements). Label Direct / Transferable / Unknown / Missing with a verbatim proving bullet.
4. FIT BUCKETS: choose the bucket for each criterion exactly as defined in Stage 3, with a one-line justification each. Do not compute totals; the system does the arithmetic.
"""  # noqa: E501
