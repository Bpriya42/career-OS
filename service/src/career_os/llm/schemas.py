"""Structured-output schemas (plan §10.4). No length/range constraints: counts are checked in code."""

from datetime import date
from typing import Literal

from pydantic import BaseModel, Field

LocationCategory = Literal[
    "us_onsite",
    "us_hybrid",
    "us_remote",
    "remote_includes_us",
    "us_state_restricted",
    "silent",
    "us_listed_conflicting_signals",
    "multi_country_unclear",
    "outside_us",
    "remote_non_us_only",
]
WorkAuthCategory = Literal[
    "silent",
    "authorized_to_work_only",
    "sponsorship_available",
    "no_h1b_sponsorship",
    "sponsorship_case_by_case",
    "no_sponsorship_this_role",
    "no_sponsorship_now_or_future",
    "us_citizenship_required",
    "security_clearance_required",
    "itar_us_person_required",
    "green_card_required",
]


class LocationReading(BaseModel):
    category: LocationCategory
    evidenceLine: str | None = Field(
        description="Exact JD line, verbatim. Null only when category is silent."
    )


class WorkAuthReading(BaseModel):
    category: WorkAuthCategory = Field(description="If lines conflict, the strictest category.")
    evidenceLine: str | None = Field(
        description="Exact JD line, verbatim. Null only when category is silent."
    )


class ExperienceReading(BaseModel):
    minYears: int | None = Field(description="Low end of the required range; null if no number is given")
    isHardMinimum: bool = Field(description="True if required; false if preferred/ideally/nice to have")
    includesInternships: bool
    alternativeMet: bool = Field(
        description="JD offers an alternative path (e.g. 'or MS + 2 years', 'or equivalent') "
        "that the candidate meets per the ground-truth files"
    )
    ambiguous: bool = Field(description="True when the JD asks for experience without a number")
    evidenceLine: str | None


class ModelSoftFlag(BaseModel):
    kind: Literal["single_person_ai_team", "research_only"]
    detail: str


class MustHave(BaseModel):
    """Field order is the order the model writes them: the evidence comes before the label it supports."""

    requirement: str = Field(
        description="One requirement per JD bullet; alternatives such as 'Python or Java' are one requirement"
    )
    jdQuote: str = Field(description="The JD line that states this requirement, verbatim")
    importance: Literal["core", "supporting", "preferred"]
    provingQuote: str | None = Field(description="Verbatim bullet from a <file> in the system prompt")
    sourceFile: str | None = Field(description="The path attribute of that <file>")
    gapNote: str = Field(
        description="For Transferable: the bridge (what was done, how it maps, what is left)"
    )
    label: Literal["Direct", "Transferable", "Unknown", "Missing"]


class Justifications(BaseModel):
    requirements: str
    centralWork: str
    scope: str
    workLane: str
    titleLane: str
    logistics: str
    domainDepth: str


class FitBuckets(BaseModel):
    """Justifications first, so each bucket is chosen after its reason is written."""

    justifications: Justifications
    centralWork: Literal["direct", "strong_related", "partial", "unsupported"]
    scope: Literal["comparable", "next_step", "substantial_stretch", "unsupported"]
    workLane: Literal["building_shipping_ai", "mostly_building", "half_off_target", "mostly_off_target"]
    titleLane: Literal["exact_target_role", "adjacent_engineering", "generic_engineering", "other"]
    location: Literal["remote_us_or_target_metro", "hybrid_us", "onsite_us"]
    salary: Literal["at_or_above_target", "between_floor_and_target", "unlisted", "below_floor"]
    sponsorship: Literal["available_or_routine", "unstated"]
    aiSignals: list[str] = Field(description="Named tools/models/systems in the JD, not the word AI")


class ScreeningResult(BaseModel):
    location: LocationReading
    experience: ExperienceReading
    workAuthorization: WorkAuthReading
    statedStartDate: date | None = Field(description="Start date the JD requires, if stated")
    softFlags: list[ModelSoftFlag]
    mustHaves: list[MustHave]
    fit: FitBuckets


# ---------- generation (plan §10.5) ----------


class KitGates(BaseModel):
    """The kit step re-reads the three model gates with the stronger model (A.4 step 2a)."""

    location: LocationReading
    experience: ExperienceReading
    workAuthorization: WorkAuthReading


class SoftAsk(BaseModel):
    ask: str = Field(
        description="Soft or stakeholder ask from the JD (customer-facing, demos, communication)"
    )
    label: Literal["Direct", "Transferable", "Missing"]
    provingQuote: str | None
    sourceFile: str | None
    resumeSurface: str | None = Field(description="Honest resume wording that surfaces the proof, or null")


class KitJudgement(BaseModel):
    """Judgement inputs for the outlook and first move. The verdict itself is computed in code."""

    competition: Literal["niche_under_7d", "mid_or_7_21d", "bigtech_or_21d_plus"]
    coverageGapClosable: bool = Field(
        description="True if phrasing swaps from real bullets can bring must-have keyword coverage "
        "to the target"
    )
    companyType: Literal["seed_series_a", "growth", "big_tech", "other"] = Field(
        description="seed_series_a: seed or Series A. growth: unicorn, post-Series C or pre-IPO. "
        "big_tech: big tech or high-profile AI lab. other: anything else or unknown. Use the research above."
    )


class Keyword(BaseModel):
    keyword: str = Field(description="Exact JD wording")
    group: str | None = Field(description="Same id for every member of an OR-group, else null")
    tier: Literal["must", "bonus"]
    covered: bool
    provingQuote: str | None
    sourceFile: str | None


class PhrasingSwap(BaseModel):
    keyword: str
    before: str = Field(description="A real bullet, verbatim from a <file>")
    after: str = Field(description="The same bullet with the JD keyword; same claim and same numbers")
    sourceFile: str


class ProofLink(BaseModel):
    claim: str
    url: str | None
    note: str


class KitResult(BaseModel):
    gates: KitGates
    evidence: list[MustHave]
    softAsks: list[SoftAsk]
    fit: FitBuckets
    judgement: KitJudgement
    keywords: list[Keyword]
    phrasingSwaps: list[PhrasingSwap]
    cannotCover: list[str]
    proofLinks: list[ProofLink]
    outreachHook: str
    pitch60s: str


class PassAItem(BaseModel):
    original: str
    rewritten: str
    keywordsInjected: list[str]
    sourceFile: str


class PassBItem(BaseModel):
    candidate: str
    adds: str
    earnsSpace: bool
    sourceFile: str


class PassC(BaseModel):
    quantDensity: str
    outcomeChaining: str
    themeLeads: str
    adjustments: list[str]


class Claim(BaseModel):
    resumeText: str = Field(description="The bullet or line as it appears in the resume, as plain text")
    sourceQuote: str = Field(description="Verbatim text from a ground-truth <file> it is based on")
    sourceFile: str


class ResumeResult(BaseModel):
    passA: list[PassAItem]
    passB: list[PassBItem]
    passC: PassC
    sectionOrder: list[Literal["EDUCATION", "EXPERIENCE", "PROJECTS", "PUBLICATION", "SKILLS"]]
    tex: str = Field(description="Complete .tex document. Preamble copied byte-for-byte from the template.")
    claims: list[Claim]


class AuditFailure(BaseModel):
    resumeText: str = Field(description="The exact resume text that fails")
    reason: str


class AuditResult(BaseModel):
    """Stage 0 checks code cannot make: scope, dates, publication, GPA, skills, removed bullets."""

    failures: list[AuditFailure]
    verdict: Literal["PASS", "FAIL"]


class ResumeFix(BaseModel):
    """A fix pass: the whole tex plus the full, updated claims list."""

    tex: str
    claims: list[Claim]
    unchanged: bool = Field(
        description="True if fixing would require inventing facts, so nothing was changed"
    )
    note: str


FitAction = Literal[
    "syntax",
    "drop_optional_entry",
    "remove_bullet",
    "tighten_bullet",
    "add_optional_entry",
    "add_bullet",
    "lengthen_bullet",
    "expand_skills",
    "add_certifications",
]


class FitChange(BaseModel):
    text: str = Field(description="The resume line as plain text (no LaTeX)")
    sourceQuote: str = Field(description="Verbatim ground-truth line it comes from")
    sourceFile: str
    added: bool = Field(description="True for a line put on the page, false for a line taken off")


class FitEdit(BaseModel):
    action: FitAction
    tex: str = Field(description="The whole .tex after the edit; preamble unchanged")
    changes: list[FitChange]


class ScoreResult(BaseModel):
    """The five judged rubric rows. Format discipline is computed by the system from PAGE METRICS."""

    ats: int = Field(description="ATS parsability & keywords, 0-30")
    evidence: int = Field(description="Evidence & quantification, 0-20")
    impact: int = Field(description="Impact & XYZ structure, 0-15")
    relevance: int = Field(description="Relevance ordering, 0-15")
    verbs: int = Field(description="Verb & language quality, 0-10")
    keywordMatchPct: int = Field(description="Must-have keyword match you observed on the page, 0-100")
    uncovered: list[str] = Field(description="Must-haves from the JD still uncovered (no verified evidence)")
    softSurfaced: list[str]
    softUnsourced: list[str]
    weakest: str = Field(description="The weakest criterion's label")
    weakestNote: str = Field(description="One line on what would raise it")


class ContestMatch(BaseModel):
    quotes: list[str] = Field(
        description="Up to 3 lines copied verbatim from the Master Resume; empty if none"
    )


class ContestRewrite(BaseModel):
    line: str = Field(description="The one-line resume bullet, plain text")
    sourceQuote: str = Field(description="The supporting source line, copied verbatim")


class OutreachDraft(BaseModel):
    text: str = Field(description="The message, plain text, within the character limit")
    factsUsed: list[str] = Field(description="Each supplied fact line the message relies on, copied verbatim")
