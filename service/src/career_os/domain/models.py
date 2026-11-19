"""JobDraft (what capture sends, plan §7.2) and the API response models (§9.4, §18).

Field names are camelCase because these models are the JSON contract with the extension
(`extension/src/types.ts` mirrors them by hand; `tests/api/test_openapi_contract.py` snapshots them).
"""

from datetime import datetime
from typing import Literal

from pydantic import AnyHttpUrl, BaseModel, Field, field_validator

from career_os.domain.contracts.jobs import JobStep, JobSteps
from career_os.domain.types import (
    ClosedOutcome,
    Column,
    ContactStatus,
    GateName,
    OfferOutcome,
    ProcessingStatus,
    RejectionOutcome,
    Source,
    Verdict,
    WorkMode,
)
from career_os.rules import FirstMove


class JobDraft(BaseModel):
    title: str = Field(min_length=1)
    company: str = Field(min_length=1)
    location: str = ""
    workMode: WorkMode = "unknown"
    url: AnyHttpUrl | None = None
    jdText: str = ""
    salaryMin: int | None = Field(default=None, gt=0)
    salaryMax: int | None = Field(default=None, gt=0)
    salaryCurrency: str | None = Field(default=None, min_length=3, max_length=3)
    postedAt: datetime | None = None  # manual entry allowed (FR-3)
    postedAtDateOnly: bool = False  # page gave a date with no time (D14 freshness rule)
    signals: str = ""  # "key signals": feeds lane classification
    source: Source
    employmentType: str = ""

    @field_validator("title", "company", "location", "signals", "employmentType")
    @classmethod
    def strip(cls, v: str) -> str:
        return v.strip()


class JobCreate(JobDraft):
    """`POST /jobs` body: a draft plus `force` to save past a duplicate warning (FR-5)."""

    force: bool = False


class JobPatch(BaseModel):
    """`PATCH /jobs/{id}`: any subset of the draft fields plus notes (FR-3). Source is fixed at capture."""

    title: str | None = Field(default=None, min_length=1)
    company: str | None = Field(default=None, min_length=1)
    location: str | None = None
    workMode: WorkMode | None = None
    url: AnyHttpUrl | None = None
    jdText: str | None = None
    salaryMin: int | None = Field(default=None, gt=0)
    salaryMax: int | None = Field(default=None, gt=0)
    salaryCurrency: str | None = Field(default=None, min_length=3, max_length=3)
    postedAt: datetime | None = None
    postedAtDateOnly: bool | None = None
    signals: str | None = None
    employmentType: str | None = None
    notes: str | None = None

    @field_validator("title", "company", "location", "signals", "employmentType")
    @classmethod
    def strip(cls, v: str | None) -> str | None:
        return v.strip() if v is not None else None


class SoftFlagOut(BaseModel):
    kind: str
    detail: str


class GateOut(BaseModel):
    """One gate as screening decided it (plan §6.2); `evidenceLine` is the verified JD line."""

    gate: GateName
    outcome: Literal["pass", "fail", "unclear"]
    category: str
    evidenceLine: str | None
    decidedBy: Literal["code", "model"]
    note: str


class FitCriterionOut(BaseModel):
    key: str
    label: str
    points: int  # v2: low end of the range
    high: int | None = None  # v2 only
    max: int
    justification: str


class RequirementOut(BaseModel):
    """One row of the checked evidence map (scoring v2)."""

    requirement: str
    importance: Literal["core", "supporting", "preferred"]
    label: Literal["Direct", "Transferable", "Unverified", "Unknown", "Missing"]
    jdQuote: str | None
    provingQuote: str | None  # only when code found it in a fact file
    proofFile: str | None
    gapNote: str
    note: str


class PreferenceOut(BaseModel):
    key: str
    label: str
    rating: Literal["Preferred", "Acceptable", "Unknown", "Outside preference"]
    points: int
    max: int
    justification: str


class FitBreakdownOut(BaseModel):
    """v1: the old combined fit score (kept as history). v2: capability range plus separate preferences."""

    version: Literal["v1", "v2"]
    total: int
    criteria: list[FitCriterionOut]
    policyVersion: str | None = None
    rulesVersion: str | None = None
    high: int | None = None
    insufficient: bool = False
    thin: bool = False  # few core/supporting requirements: preferred items were counted at reduced weight
    counts: dict[str, int] = {}
    requirements: list[RequirementOut] = []
    droppedRequirements: list[str] = []
    duplicates: int = 0
    preferences: list[PreferenceOut] = []
    preferenceScore: int | None = None
    preferenceMax: int | None = None


class CardOut(BaseModel):
    """What the card recommends, computed in code after the kit step (scoring v2, ADR 0015, D16)."""

    verdictReason: str
    outlookBand: str  # favorable | mixed | difficult | unknown
    outlookReasons: list[str]
    access: str  # cold | contact_identified | conversation_active | referral_committed
    accessLabel: str
    fresh: bool  # urgency only: posted within verdict.freshPostingHours
    companyType: str
    companyTypeLabel: str
    targetOrder: list[str]
    outreachHook: str
    pitch60s: str
    keywordCoverage: int


class JobSummary(BaseModel):
    """One board card (§18.2)."""

    id: int
    title: str
    company: str
    location: str
    url: str  # the posting; the title links to it
    workMode: WorkMode
    column: Column
    processingStatus: ProcessingStatus
    statusDetail: str | None
    reviewReasons: list[str]
    fitTotal: int | None  # capability, low end of the range (v1 rows: the old fit total)
    fitHigh: int | None
    likelihoodBand: str | None
    verdict: Verdict | None
    referralFirst: bool
    firstMove: FirstMove | None
    resumeScore: int | None
    truthfulness: str | None
    softFlags: list[SoftFlagOut]
    postedAt: datetime | None
    capturedAt: datetime
    contactCount: int
    laneLabel: str | None
    sameCompanyCount: int  # other open cards at this company: "Also at {company}: N cards" (D12)
    rejectionOutcome: RejectionOutcome | None
    closedOutcome: ClosedOutcome | None
    closedAt: datetime | None  # Archive drawer (D9)
    removalReason: str | None
    removalDetail: str | None  # e.g. "GATE FAILED: work_authorization — <JD line>"
    offerOutcome: OfferOutcome | None
    importStatus: Literal["unknown"] | None
    appliedAt: datetime | None  # first stage event into "applied"
    steps: JobSteps
    nextStep: JobStep
    tier: Literal["A", "B"] | None  # Phase E fills; null before


class Job(JobSummary):
    """Everything the detail view shows about one job."""

    jdText: str
    salaryMin: int | None
    salaryMax: int | None
    salaryCurrency: str | None
    postedAtDateOnly: bool
    signals: str
    source: Source
    employmentType: str
    rejectedFrom: Column | None
    gateOverride: bool
    laneSecondaryLabel: str | None
    gateResults: list[GateOut]
    fitBreakdown: FitBreakdownOut | None
    card: CardOut | None
    stem: str | None
    notes: str
    updatedAt: datetime


class StageEvent(BaseModel):
    id: int
    fromColumn: Column | None
    toColumn: Column
    at: datetime
    actor: str
    rejectionOutcome: RejectionOutcome | None
    closedOutcome: ClosedOutcome | None
    reason: str | None
    note: str | None


class ContactIn(BaseModel):
    name: str = Field(min_length=1)
    title: str = ""
    company: str = ""
    profileUrl: str = ""
    notes: str = ""
    status: ContactStatus = "not_contacted"

    @field_validator("name", "title", "company", "profileUrl")
    @classmethod
    def strip(cls, v: str) -> str:
        return v.strip()


class ContactPatch(BaseModel):
    name: str | None = Field(default=None, min_length=1)
    title: str | None = None
    company: str | None = None
    profileUrl: str | None = None
    notes: str | None = None
    status: ContactStatus | None = None


class Contact(BaseModel):
    id: int
    name: str
    title: str
    company: str
    profileUrl: str
    notes: str
    status: ContactStatus
    createdAt: datetime
    updatedAt: datetime


class ArtifactOut(BaseModel):
    id: int
    kind: str
    version: int
    origin: str
    createdAt: datetime


class RunOut(BaseModel):
    id: int
    kind: str
    step: str | None
    status: str
    error: str | None
    startedAt: datetime
    finishedAt: datetime | None


class JobDetail(BaseModel):
    job: Job
    stageEvents: list[StageEvent]
    contacts: list[Contact]
    artifacts: list[ArtifactOut]
    runs: list[RunOut]
