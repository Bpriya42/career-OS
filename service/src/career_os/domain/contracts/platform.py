"""Platform contracts (TP §4.2): status, estimate, tasks, copy signal. Mirrors platform.ts."""

from typing import Any, Literal

from pydantic import BaseModel

AgentState = Literal["idle", "screening", "building", "scanning", "working"]
EstimateAction = Literal[
    "screen", "tailor", "cover_letter", "answer", "note", "followup", "contest", "resume_edit", "eval_replay"
]
CopyTarget = Literal["contact_step", "followup", "job_question", "cover_letter"]
TaskKind = Literal[
    "scan",
    "retry_board",
    "retry_all",
    "discover_ats",
    "discover_new",
    "company_funded",
    "linkedin_join",
    "evaluate_batch",
    "liveness",
    "housekeeping",
]
TaskStatus = Literal["queued", "running", "succeeded", "failed", "cancelled"]


class AgentOut(BaseModel):
    state: AgentState
    detail: str | None


class SpendOut(BaseModel):
    monthUsd: float
    capUsd: float


class ScanOut(BaseModel):
    lastAt: str | None
    nextAt: str | None
    running: bool


class StatusOut(BaseModel):
    agent: AgentOut
    spend: SpendOut
    scan: ScanOut
    nothingSent: Literal[True] = True


class EstimateOut(BaseModel):
    action: EstimateAction
    count: int
    usd: float
    perItemUsd: float
    model: str
    basis: Literal["history", "typical"]


class TaskOut(BaseModel):
    id: int
    kind: TaskKind
    status: TaskStatus
    requestedAt: str
    startedAt: str | None
    finishedAt: str | None
    error: str | None
    result: dict[str, Any] | None


class TaskList(BaseModel):
    tasks: list[TaskOut]


class CopySignal(BaseModel):
    targetType: CopyTarget
    targetId: int
    text: str
