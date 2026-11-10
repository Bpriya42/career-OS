"""Companies and board health contracts (TP §4.6). Mirrors shared/types/companies.ts."""

from typing import Any, Literal

from pydantic import BaseModel, Field

from career_os.domain.types import BoardHealth, CompanyTier

BoardStatus = Literal["not_responding", "retrying", "moved", "working"]


class CompanyRow(BaseModel):
    id: int
    name: str
    tier: CompanyTier
    careersUrl: str
    apiUrl: str | None
    provider: str | None
    enabled: bool
    health: BoardHealth
    healthReason: str | None
    failingSince: str | None
    openRoles: int
    peopleCount: int
    source: str


class CompanyList(BaseModel):
    companies: list[CompanyRow]


class CompanyIn(BaseModel):
    name: str
    careersUrl: str | None = None
    apiUrl: str | None = None
    provider: str | None = None
    tier: CompanyTier | None = None


class CompanyPatch(BaseModel):
    name: str | None = None
    tier: CompanyTier | None = None
    careersUrl: str | None = None
    apiUrl: str | None = None
    provider: str | None = None
    enabled: bool | None = None


class ResolvedBoard(BaseModel):
    name: str
    provider: str
    careersUrl: str
    apiUrl: str | None
    openRoles: int | None


class UnresolvedBoard(BaseModel):
    name: str
    reason: str


class DiscoverBoardsResult(BaseModel):
    resolved: list[ResolvedBoard]
    unresolved: list[UnresolvedBoard]


class SkippedCompany(BaseModel):
    name: str
    reason: str


class BulkCompaniesOut(BaseModel):
    added: list[CompanyRow]
    skipped: list[SkippedCompany]


class BoardHealthRow(BaseModel):
    companyId: int
    name: str
    reason: str
    since: str | None
    status: BoardStatus
    taskId: int | None


class BoardHealthOut(BaseModel):
    failing: list[BoardHealthRow]
    working: int


class SuggestionRow(BaseModel):
    id: int
    name: str
    kind: Literal["seen", "funded"]
    detail: dict[str, Any]
    firstSeenAt: str


class SuggestionsOut(BaseModel):
    seen: list[SuggestionRow]
    funded: list[SuggestionRow]


# ---- request bodies ----


class DiscoverNamesIn(BaseModel):
    names: list[str] = Field(min_length=1, max_length=100)


class BulkCompaniesIn(BaseModel):
    entries: list[CompanyIn]


class SuggestionAddIn(BaseModel):
    tier: CompanyTier | None = None
