from __future__ import annotations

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
    regex: str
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


class FitRules(BaseModel):
    capability: dict[str, int]  # {"max": 30, "missingCap": 20}
    responsibilities: Bucketed
    titleLane: Bucketed
    seniorityYoe: Bucketed
    logistics: dict[str, int | dict[str, int]]
    domainDepth: dict[str, int | list[list[int]]]

    def maxima(self) -> dict[str, int]:
        return {
            "capability": self.capability["max"],
            "responsibilities": self.responsibilities.max,
            "titleLane": self.titleLane.max,
            "seniorityYoe": self.seniorityYoe.max,
            "logistics": int(self.logistics["max"]),  # type: ignore[arg-type]
            "domainDepth": int(self.domainDepth["max"]),  # type: ignore[arg-type]
        }


class LikelihoodRules(BaseModel):
    directMustHaves: dict[str, int]
    atsCoverage: dict[str, int | list[list[int]]]
    seniority: dict[str, int]
    warmPath: dict[str, int]
    competition: dict[str, int]
    bands: list[tuple[int, str]]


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
    fit: FitRules
    likelihood: LikelihoodRules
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


class NetworkingRules(BaseModel):
    companyTypes: dict[CompanyType, str]
    firstMoves: list[FirstMove]
    targetOrder: list[str]


class ModelPrice(BaseModel):
    input: float
    output: float
    cacheRead: float
    cacheWrite5m: float


class Pricing(BaseModel):
    models: dict[str, ModelPrice]
    webSearchPer1000: dict[str, float]


class Rules(BaseModel):
    lanes: LanesRules
    gates: GatesRules
    scoring: ScoringRules
    pricing: Pricing
    networking: NetworkingRules


def load_rules(rules_dir: Path) -> Rules:
    def read(name: str) -> str:
        return (rules_dir / name).read_text(encoding="utf-8")

    return Rules(
        lanes=LanesRules.model_validate_json(read("lanes.json")),
        gates=GatesRules.model_validate_json(read("gates.json")),
        scoring=ScoringRules.model_validate_json(read("scoring.json")),
        pricing=Pricing.model_validate_json(read("pricing.json")),
        networking=NetworkingRules.model_validate_json(read("networking.json")),
    )
