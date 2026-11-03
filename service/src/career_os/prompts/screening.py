"""Screening prompt (plan §16.2). Job data goes here, in the user message, never in the cached system text.

Bucket definitions are rendered from rules/scoring.json, so the model and the arithmetic read one source.
"""

from collections.abc import Callable

from career_os.domain.lanes import LaneResult
from career_os.domain.models import Job
from career_os.profile import ProfileSettings
from career_os.rules import ScoringRules


def jd_block(jd_text: str) -> str:
    jd = jd_text.strip()
    if jd:
        return f"<job_description>\n{jd}\n</job_description>"
    return (
        "JOB DESCRIPTION: none attached. Judge from the fields above only, say so in every justification, "
        "and never invent JD requirements: return an empty mustHaves list. "
        "Gates you cannot judge pass with evidenceLine null."
    )


def fmt_salary(job: Job) -> str:
    if job.salaryMin is None and job.salaryMax is None:
        return "Not listed"
    cur = job.salaryCurrency or "USD"
    lo, hi = job.salaryMin, job.salaryMax
    if lo is not None and hi is not None and lo != hi:
        return f"{lo:,}–{hi:,} {cur}"
    return f"{(hi or lo):,} {cur}"


def bucket_guide(s: ScoringRules) -> str:
    """Every bucket the model may choose, with its definition, straight from rules/scoring.json."""
    cap, pref = s.capability, s.preference
    tables = [
        ("centralWork", "can the candidate do the central work of this role?", cap.centralWork.descriptions),
        ("scope", "scope, ownership and years compared with the candidate's record", cap.scope.descriptions),
        ("workLane", "what the day to day would be", pref.workLane.descriptions),
        ("titleLane", "the job title", pref.titleLane.descriptions),
        ("location", "work location", pref.location.descriptions),
        ("salary", "listed salary", pref.salary.descriptions),
        ("sponsorship", "visa sponsorship", pref.sponsorship.descriptions),
    ]
    lines = []
    for key, what, descriptions in tables:
        lines.append(f"   {key} ({what}):")
        lines += [f"     - {bucket}: {text}" for bucket, text in descriptions.items()]
    return "\n".join(lines)


def importance_guide(s: ScoringRules) -> str:
    return "\n".join(f"     - {k}: {v}" for k, v in s.capability.requirements.importanceDescriptions.items())


def screening_prompt(
    job: Job,
    lane: LaneResult,
    settings: ProfileSettings,
    lane_label: Callable[[str], str],
    scoring: ScoringRules,
    *,
    senior_title: bool = False,
) -> str:
    secondary = f" (secondary: {lane_label(lane.secondary)})" if lane.secondary else ""
    senior = (
        "\nThe title is senior; the candidate asked to screen it anyway. "
        "Judge scope from the responsibilities, not the title, and choose substantial_stretch "
        "or unsupported when they demand ownership the fact files do not show.\n"
        if senior_title
        else ""
    )
    return f"""Screen this role. Return only the requested JSON. The scoring definitions below come from the system's rules; where candidate_archetype.md describes scoring differently, these definitions win.

ROLE: {job.title} at {job.company}
Location: {job.location or "Not specified"} | Arrangement: {job.workMode}
Salary: {fmt_salary(job)} (candidate floor ${settings.salaryFloorUsd:,}, target ${settings.salaryTargetUsd:,})
Employment type: {job.employmentType or "Not specified"}
Key signals: {job.signals or "None noted"}
Lane (auto-classified): {lane_label(lane.primary)}{secondary}
Candidate work-authorisation facts (current, from the candidate): {settings.workAuthorization.notes}

{jd_block(job.jdText)}
{senior}
1. GATES. Classify what the JD says; do not decide pass or fail yourself.
   - location: pick one category; quote the exact JD line (null only for silent). If the stated country conflicts with other signals (currency, office tags), use us_listed_conflicting_signals.
   - experience: minYears = the low end of the required range; isHardMinimum is false for "preferred", "ideally", "nice to have"; alternativeMet is true only if the JD offers an alternative path (e.g. "or MS + 2 years", "or equivalent") that the ground-truth files show the candidate meets; quote the line.
   - workAuthorization: pick one category; if lines conflict, pick the strictest and quote it. Use the candidate's current work-authorisation facts above only to understand the wording, not to change the category.
   - statedStartDate: only if the JD states a required start date.
   The seniority-title gate is checked separately; skip it.
2. SOFT FLAGS: report single_person_ai_team or research_only only if the JD shows it.
3. REQUIREMENTS (mustHaves): list the requirements the JD actually states, addressed to the applicant (company marketing sentences are never requirements).
   - jdQuote: the JD line that states it, verbatim. A requirement without a JD line is discarded.
   - One requirement per capability: alternatives ("Python or Java", "BS or equivalent experience") are ONE requirement. Do not split one line into keyword units and do not pad the list; a short JD has few requirements.
   - importance:
{importance_guide(scoring)}
     Eligibility facts (authorisation, location, enrollment) are gates above, never requirements here.
   - label: Direct (a specific bullet proves it), Transferable (adjacent work a reasonable reviewer accepts), Unknown (the files neither prove nor rule it out), Missing (not done and cannot honestly be claimed). Missing resume wording alone is not Missing if the fact files show the experience.
   - provingQuote: a verbatim bullet from a <file> in the system prompt, with its sourceFile. Required for Direct and Transferable; code checks it and treats an unfound quote as unverified. For Direct, pick the bullet that names the skill itself (the tool, language or practice); a bullet that does not mention it is treated as unverified.
   - gapNote: for Transferable, name the bridge: what the candidate did, how it maps, what is left to learn. For Missing or Unknown, the gap.
4. BUCKETS: choose exactly one bucket for each, with a one-line justification each (justifications.requirements summarises the evidence map; justifications.logistics covers location, salary and sponsorship). Do not compute totals; the system does the arithmetic.
{bucket_guide(scoring)}
   salary: read the JD text as well as the Salary field above; a pay range stated anywhere in the JD counts as listed (compare its top with the candidate's floor and target).
   aiSignals: named tools, models or systems in the JD (not the word "AI").
"""  # noqa: E501
