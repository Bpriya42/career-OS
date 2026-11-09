"""Resume truth contracts (TP §4.4, provenance part). Mirrors truth.ts."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

LineClass = Literal["traced", "reworded", "no_source"]
Resolution = Literal["removed", "replaced", "contested"]


class DiffToken(BaseModel):
    op: Literal["eq", "del", "ins"]
    text: str


class ResumeLine(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    lineNo: int
    section: str
    text: str
    cls: LineClass = Field(alias="class")
    sourcePath: str | None
    sourceText: str | None
    diff: list[DiffToken] | None
    numbersOk: bool
    keywordsAdded: list[str]
    resolution: Resolution | None


class ProvenanceCounts(BaseModel):
    traced: int
    reworded: int
    noSource: int


class Provenance(BaseModel):
    jobId: int
    artifactId: int
    version: int
    lines: list[ResumeLine]
    counts: ProvenanceCounts
    downloadBlocked: bool
    score: int | None
    threshold: int
    pageFillPct: int | None
    keywordPct: int | None


class LineCandidate(BaseModel):
    text: str
    sourcePath: str
    score: float


class LineCandidates(BaseModel):
    lineNo: int
    candidates: list[LineCandidate]


class RemoveLineBody(BaseModel):
    baseVersion: int


class ReplaceLineBody(BaseModel):
    baseVersion: int
    sourcePath: str
    sourceText: str


class Gap(BaseModel):
    key: str
    requirement: str
    suggestion: str
    status: Literal["open", "contested", "closed"]
    contestId: int | None


class GapList(BaseModel):
    gaps: list[Gap]
