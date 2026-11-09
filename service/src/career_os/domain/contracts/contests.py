"""Contest contracts (TP section 4.4, contest part). Mirrors the contest types of truth.ts."""

from typing import Literal

from pydantic import BaseModel, Field

from career_os.domain.contracts.truth import Provenance

ContestResult = Literal["match", "new_fact", "rejected"]


class MasterSection(BaseModel):
    key: str  # "master:<slug>"
    heading: str
    kind: Literal["role", "project", "coursework", "other"]


class MasterSections(BaseModel):
    sections: list[MasterSection]


class ContestIn(BaseModel):
    lineNo: int | None = None  # from a red line
    gapKey: str | None = None  # from Honest gaps (exactly one of lineNo / gapKey)
    whatYouDid: str = Field(min_length=10, max_length=1000)
    where: str  # a MasterSection.key or "new"
    proofUrl: str | None = None


class ProposedAddition(BaseModel):
    section: str
    text: str
    dated: str  # LocalDay, YYYY-MM-DD


class ContestOut(BaseModel):
    id: int
    result: ContestResult
    matchedPath: str | None
    matchedText: str | None
    proposedAddition: ProposedAddition | None
    reason: str | None
    numberProblems: list[str]
    llmCallIds: list[int]


class ContestConfirm(BaseModel):
    editedText: str | None = None  # edited wording for a new fact


class TwinChangeOut(BaseModel):
    id: int
    path: str
    source: Literal["contest", "edit", "answer_bank", "interview"]
    section: str | None
    summary: str
    gitStatus: Literal["committed", "not_committed_local_edits", "not_a_repo", "failed"]
    gitCommit: str | None
    createdAt: str


class ContestConfirmOut(BaseModel):
    provenance: Provenance
    twinChange: TwinChangeOut | None
