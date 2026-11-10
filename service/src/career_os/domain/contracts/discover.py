"""Discover and scans contracts (TP §4.5). Mirrors shared/types/discover.ts."""

from typing import Any, Literal

from pydantic import BaseModel, Field

from career_os.domain.types import CompanyTier, TriageGroup


class ScanRunOut(BaseModel):
    id: int
    trigger: Literal["schedule", "manual", "retry"]
    status: Literal["running", "ok", "partial", "failed"]
    startedAt: str
    finishedAt: str | None
    scanned: int
    found: int
    filtered: int
    duplicates: int
    added: int
    closedDropped: int
    boardErrors: int
    costUsd: Literal[0] = 0


class ScanStatus(BaseModel):
    lastRun: ScanRunOut | None
    nextAt: str | None
    running: bool
    taskId: int | None
    companies: int
    boards: int


class ResultSignals(BaseModel):
    warmCount: int
    repostCount: int
    aboveBand: bool
    triggerContactIds: list[int]


class ScanResultRow(BaseModel):
    id: int
    title: str
    company: str
    companyId: int | None
    companyTier: CompanyTier | None
    location: str
    portal: str
    sourceLabel: str
    url: str
    postedAt: str | None
    firstSeen: str
    fresh: bool
    group: TriageGroup
    groupReason: str
    signals: ResultSignals
    jobId: int | None


class DiscoverGroups(BaseModel):
    worth: list[ScanResultRow]
    maybe: list[ScanResultRow]
    skip: list[ScanResultRow]


class EvaluateAllEstimate(BaseModel):
    count: int
    estimateUsd: float


class DiscoverOut(BaseModel):
    scan: ScanStatus
    groups: DiscoverGroups
    filteredCount: int
    evaluateAll: EvaluateAllEstimate


class FilteredReason(BaseModel):
    status: str
    label: str
    count: int


class FilteredOut(BaseModel):
    runId: int | None
    reasons: list[FilteredReason]
    rows: list[ScanResultRow]


class AlertImportOut(BaseModel):
    added: int
    already: int
    found: int
    message: str


# ---- request bodies ----


class ScanStartIn(BaseModel):
    trigger: Literal["manual"] | None = None


class EvaluateAllIn(BaseModel):
    ids: list[int] = Field(max_length=50)


class SkipIn(BaseModel):
    reason: str | None = None


class LinkedinAlertIn(BaseModel):
    text: str = Field(max_length=200_000)


class EvaluateAllResult(BaseModel):
    """`TaskOut.result` of an evaluate_batch task."""

    created: list[int]
    duplicates: list[int]
    failed: list[dict[str, Any]]
