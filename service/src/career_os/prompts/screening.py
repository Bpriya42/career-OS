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
3. REQUIREMENTS (mustHaves): follow these steps in order, so the same JD always gives the same list.
   a. Find the bullets addressed to the applicant: sections headed Requirements, Qualifications, Minimum / Basic qualifications, What you bring, What you'll need, Must have, and Preferred / Nice to have / Bonus / Plus. If the JD has none of these headings, use the responsibility bullets. Company marketing sentences are never requirements.
   b. One requirement per bullet, in the JD's order. Alternatives inside a bullet ("Python or Java", "BS or equivalent experience") stay ONE requirement. Split a bullet only when it joins two unrelated skills with "and". Merge only exact repeats. Never add requirements the bullets do not state; a short JD has few requirements.
   c. jdQuote: that bullet's line, verbatim. A requirement without a JD line is discarded.
   d. importance:
{importance_guide(scoring)}
      Eligibility facts (age, authorisation, location, enrollment, years of experience) are gates above, never requirements here.
   e. label, decided from the words of the bullets, not from an overall impression:
      - Direct: a fact-file bullet names the same technology or practice (or a standard synonym, e.g. Postgres for SQL).
      - Transferable: a bullet shows a different tool for the same job (Vue vs React, Java vs Python, GCP vs AWS) or the same work in another setting; name the bridge in gapNote.
      - Unknown: the files neither show it nor rule it out.
      - Missing: the files show nothing like it and it cannot honestly be claimed.
      Missing resume wording alone is not Missing if the fact files show the experience.
   f. provingQuote: the verbatim bullet from a <file> in the system prompt that you based the label on, with its sourceFile. Required for Direct and Transferable; code checks it and treats an unfound quote as unverified. For Direct, the bullet must name the skill itself; one that does not is treated as unverified.
   g. gapNote: for Transferable, the bridge: what the candidate did, how it maps, what is left to learn. For Missing or Unknown, the gap.
4. BUCKETS: write each justification first, then choose the bucket it supports (justifications.requirements summarises the evidence map; justifications.logistics covers location, salary and sponsorship). Do not compute totals; the system does the arithmetic.
   - Read each list top to bottom and choose the FIRST bucket whose description fits.
   - If you are torn between two buckets, choose the lower one.
   - Choose centralWork from your own requirement rows: it must agree with how the core rows were labelled.
{bucket_guide(scoring)}
   salary: read the JD text as well as the Salary field above; a pay range stated anywhere in the JD counts as listed (compare its top with the candidate's floor and target).
   aiSignals: named tools, models or systems in the JD (not the word "AI").
"""  # noqa: E501


from career_os.obs.prompts import PromptSpec  # noqa: E402

PROMPT = PromptSpec(id="screening", version="1", module=__name__, includes=("career_os.prompts.preamble",))
