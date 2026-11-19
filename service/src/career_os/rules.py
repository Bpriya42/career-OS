from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field

LaneKey = Literal["agentic", "aiml", "fullstackai", "applied", "swe", "research", "data"]


class LaneDef(BaseModel):
    label: str
    block: int
    file: str


class LaneRule(BaseModel):
    lane: LaneKey
    points: int
    any: list[str] | None = None
    all: list[str] | None = None
    anyOf2: list[str] | None = None


class LanesRules(BaseModel):
    default: LaneKey
    order: list[LaneKey]
    lanes: dict[LaneKey, LaneDef]
    rules: list[LaneRule]


class SeniorityTitleRules(BaseModel):
    failRegex: str  # removed in code before any model call
    reviewRegex: str  # held for review in code before any model call; approving it runs screening
    exceptions: list[str]
    levelAboveEntryRegex: str


class ExperienceRules(BaseModel):
    failAtOrAboveYears: int
    useLowEndOfRange: bool


class SoftFlagRules(BaseModel):
    maxPostingAgeDays: int
    employmentTypesFlagged: list[str]
    holdForReview: list[str]


class GatesRules(BaseModel):
    seniorityTitle: SeniorityTitleRules
    experience: ExperienceRules
    location: dict[str, Literal["pass", "fail", "unclear"]]
    workAuthorization: dict[str, Literal["pass", "fail", "unclear"]]
    softFlags: SoftFlagRules


class Bucketed(BaseModel):
    max: int
    buckets: dict[str, int]
    descriptions: dict[str, str] = {}


Importance = Literal["core", "supporting", "preferred"]
PreferenceLabel = Literal["Preferred", "Acceptable", "Unknown", "Outside preference"]


class RequirementRules(BaseModel):
    max: int
    weights: dict[Literal["core", "supporting"], int]
    evidence: dict[Literal["Direct", "Transferable", "Missing"], float]  # Unknown / Unverified give a range
    thinBelow: int  # fewer scored requirements than this: preferred items count too, at reduced weight
    preferredWeightWhenThin: float
    skillAliases: dict[str, list[str]]  # requirement term → proof terms accepted as showing it
    importanceDescriptions: dict[Importance, str]


class CapabilityRules(BaseModel):
    requirements: RequirementRules
    centralWork: Bucketed
    scope: Bucketed


class PreferenceBucketed(Bucketed):
    labels: dict[str, PreferenceLabel]


class DomainDepthPreference(BaseModel):
    max: int
    bySignals: list[tuple[int, int, PreferenceLabel]]  # (min signals, points, label), highest first


class PreferenceRules(BaseModel):
    workLane: PreferenceBucketed
    titleLane: PreferenceBucketed
    location: PreferenceBucketed
    salary: PreferenceBucketed
    sponsorship: PreferenceBucketed
    domainDepth: DomainDepthPreference


Access = Literal["cold", "contact_identified", "conversation_active", "referral_committed"]
Competition = Literal["niche_under_7d", "mid_or_7_21d", "bigtech_or_21d_plus"]


class OutlookEvidence(BaseModel):
    favorableDirectShare: float
    difficultDirectShare: float


class OutlookRules(BaseModel):
    """Screening outlook: a qualitative read, never a probability and never an input to the verdict."""

    evidence: OutlookEvidence
    scope: dict[str, int]
    access: dict[Access, int]
    competition: dict[Competition, int]
    bands: list[tuple[int, str]]  # (minimum signal sum, band), highest first


class Routing(BaseModel):
    passCutoff: int = Field(ge=0, le=100)
    reviewBandFloor: int = Field(ge=0, le=100)


class Criterion(BaseModel):
    key: str
    label: str
    max: int


class ResumeRules(BaseModel):
    sendThreshold: int
    autoFixIfImpactBelow: int
    autoFixIfVerbBelow: int
    maxAutoFixPasses: int
    criteria: list[Criterion]


class PageFitRules(BaseModel):
    minFill: float
    underflowInches: float
    minFontPt: float
    minMarginIn: float
    minBulletsPerEntry: int
    maxBulletsPerEntry: int
    maxFitIterations: int


class KeywordRules(BaseModel):
    minKeywords: int
    maxKeywords: int
    targetCoveragePct: int


class VerdictRules(BaseModel):
    freshPostingHours: int


class ScoringRules(BaseModel):
    policyVersion: str
    capability: CapabilityRules
    preference: PreferenceRules
    outlook: OutlookRules
    routing: Routing
    resume: ResumeRules
    pageFit: PageFitRules
    keywordMap: KeywordRules
    verdict: VerdictRules


CompanyType = Literal["seed_series_a", "growth", "big_tech", "other"]


class FirstMove(BaseModel):
    companyType: CompanyType
    freshness: Literal["any", "fresh", "old"]
    move: str
    frame: str


StepKindRule = Literal["connection_note", "question", "stay_in_touch", "referral_ask", "nudge", "reply"]


class SequenceStepRule(BaseModel):
    seqNo: int
    kind: StepKindRule
    offsetDays: int
    after: Literal["start", "sent", "connected", "job_opens"]
    charLimit: int | None
    ask: bool
    stopIfNoReply: bool


class NetworkingLimits(BaseModel):
    connectionNoteChars: int
    messageChars: int
    referralAskChars: int


class NetworkingRules(BaseModel):
    companyTypes: dict[CompanyType, str]
    firstMoves: list[FirstMove]
    targetOrder: list[str]
    defaultSequence: list[SequenceStepRule]
    limits: NetworkingLimits


class ModelPrice(BaseModel):
    input: float
    output: float
    cacheRead: float
    cacheWrite5m: float


class Pricing(BaseModel):
    models: dict[str, ModelPrice]
    webSearchPer1000: dict[str, float]
    typicalTokens: dict[str, dict[str, int]] = {}


class Rules(BaseModel):
    lanes: LanesRules
    gates: GatesRules
    scoring: ScoringRules
    pricing: Pricing
    networking: NetworkingRules
    rulesVersion: str = ""  # short hash of scoring.json + gates.json, stored with every score
    fileVersions: dict[str, str] = {}  # rules/*.json file name -> 12-hex content hash


def load_rules(rules_dir: Path) -> Rules:
    def read(name: str) -> str:
        return (rules_dir / name).read_text(encoding="utf-8")

    return Rules(
        lanes=LanesRules.model_validate_json(read("lanes.json")),
        gates=GatesRules.model_validate_json(read("gates.json")),
        scoring=ScoringRules.model_validate_json(read("scoring.json")),
        pricing=Pricing.model_validate_json(read("pricing.json")),
        networking=NetworkingRules.model_validate_json(read("networking.json")),
        rulesVersion=rules_version(rules_dir),
        fileVersions={
            p.name: hashlib.sha256(p.read_bytes()).hexdigest()[:12] for p in sorted(rules_dir.glob("*.json"))
        },
    )


def rules_version(rules_dir: Path) -> str:
    h = hashlib.sha256()
    for name in ("scoring.json", "gates.json"):
        h.update((rules_dir / name).read_bytes())
    return h.hexdigest()[:12]


def rule_ref(rules: Rules, file: str) -> str:
    return f"{file}@{rules.fileVersions[file]}"
