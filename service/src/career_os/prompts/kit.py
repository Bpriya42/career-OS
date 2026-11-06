"""Kit prompt (plan §16.3, Appendix A.4 steps 2–4). Instructions only; personal values come from settings.

The warm path is not asked for (it comes from contacts), and the verdict is computed in code.
"""

from career_os.domain.models import Job
from career_os.profile import ProfileSettings
from career_os.prompts.screening import bucket_guide, fmt_salary, importance_guide, jd_block
from career_os.rules import ScoringRules


def kit_prompt(
    job: Job,
    lane_text: str,
    settings: ProfileSettings,
    scoring: ScoringRules,
    research: str,
    *,
    keyword_retry_count: int | None = None,
) -> str:
    km = scoring.keywordMap
    soft_hint = (
        f"\n   If Transferable proof exists, the usual surface is: {settings.defaultSoftProofHint}"
        if settings.defaultSoftProofHint
        else ""
    )
    proof_candidates = (
        f"\n   Candidate proof links to choose from: {', '.join(settings.proofLinkCandidates)}"
        if settings.proofLinkCandidates
        else ""
    )
    retry = (
        f"\nYour previous keyword map had {keyword_retry_count} must-have keywords; it must have "
        f"{km.minKeywords}–{km.maxKeywords}. Redo the whole kit with a keyword map in that range.\n"
        if keyword_retry_count is not None
        else ""
    )
    return f"""Build the application kit for this role (candidate_archetype.md, Appendix steps 2–4). Return only the requested JSON. The scoring definitions below come from the system's rules; where candidate_archetype.md describes scoring differently, these definitions win.
{retry}
ROLE: {job.title} at {job.company}
Location: {job.location or "Not specified"} | Arrangement: {job.workMode}
Salary: {fmt_salary(job)} (candidate floor ${settings.salaryFloorUsd:,}, target ${settings.salaryTargetUsd:,})
Employment type: {job.employmentType or "Not specified"}
Key signals: {job.signals or "None noted"}
Lane: {lane_text}
Candidate work-authorisation facts (current, from the candidate): {settings.workAuthorization.notes}

<company_research>
{research}
</company_research>

{jd_block(job.jdText)}

STEP 2 — GATES → EVIDENCE → FIT, strictly in order.
2a. gates: classify location, experience and workAuthorization exactly as in screening: pick the category, quote the exact JD line (null only for silent). If lines conflict, pick the strictest. Do not decide pass or fail; code does.
2b. evidence: every requirement addressed to the applicant, one per JD bullet, with jdQuote verbatim from the JD and importance:
{importance_guide(scoring)}
    Label Direct / Transferable / Unknown / Missing with the exact proving bullet copied character-for-character from a <file> opened in this run (give its path as sourceFile). A Direct or Transferable label with no verbatim quote is invalid. For Transferable, gapNote names the bridge.
2b-soft. softAsks: every soft or stakeholder ask (customer-facing work, workshops, discovery, demos, communication). Label it, quote the proving bullet, and give honest resume wording in resumeSurface. Never invent "customer workshops". Prefer "usability testing / user studies / demos".{soft_hint}
2c. fit buckets: write each justification first, then choose the bucket it supports. Read each list top to bottom and choose the FIRST bucket whose description fits; if torn, choose the lower one.
{bucket_guide(scoring)}
    aiSignals: named tools, models or systems in the JD (not the word "AI").
2d. judgement: competition for this posting; coverageGapClosable (can phrasing swaps from real bullets bring must-have keyword coverage to {km.targetCoveragePct}%?); companyType. Classify the company as seed_series_a, growth, big_tech (big tech or a high-profile AI lab) or other, using the research above; say other when the research cannot tell. Do not give a verdict, a likelihood score or a warm path: the system computes them.

STEP 3 — JD KEYWORD MAP (ATS).
- {km.minKeywords}–{km.maxKeywords} exact must-have keywords in the JD's own wording, plus any nice-to-have / preferred / "a plus" items as tier "bonus".
- Each keyword is covered (with a proving bullet, verbatim, and its sourceFile) or not covered.
- Scoring rules: the denominator is must-haves only; OR-groups count as one (give every member the same group id); bonus items never lower the %; only clauses addressed to the applicant are requirements (company or product marketing sentences never are). Do not report a percentage; the system computes it.
- phrasingSwaps: the before/after swaps needed to reach at least {km.targetCoveragePct}%. "before" is a real bullet copied verbatim from a <file>; "after" carries the JD keyword with the same claim and every number unchanged (wording, not facts). Never add a keyword a bullet does not genuinely demonstrate.
- cannotCover: keywords that cannot honestly be covered.

STEP 4 — REFERENCE BLOCK.
- proofLinks: proof links for the 3 strongest claims (url null and note "no public proof" for a headline claim with no public proof).{proof_candidates}
- outreachHook: one or two sentences tying the strongest proof to what this company is building now (use the research).
- pitch60s: a 60-second spoken pitch for this role, from the ground-truth files only.
"""  # noqa: E501


from career_os.obs.prompts import PromptSpec  # noqa: E402

PROMPT = PromptSpec(
    id="kit",
    version="1",
    module=__name__,
    includes=("career_os.prompts.preamble", "career_os.prompts.screening"),
)
