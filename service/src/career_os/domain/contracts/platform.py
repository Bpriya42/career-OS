"""Platform contracts (TP §4.2): status, estimate, tasks, copy signal. Mirrors platform.ts."""

from typing import Literal

from pydantic import BaseModel

from career_os.domain.contracts.tasks import TaskList, TaskOut  # noqa: F401  (moved in WP B2)
from career_os.domain.types import TaskKind, TaskStatus  # noqa: F401

AgentState = Literal["idle", "screening", "building", "scanning", "working"]
EstimateAction = Literal[
    "screen", "tailor", "cover_letter", "answer", "note", "followup", "contest", "resume_edit", "eval_replay"
]
CopyTarget = Literal["contact_step", "followup", "job_question", "cover_letter"]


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


class CopySignal(BaseModel):
    targetType: CopyTarget
    targetId: int
    text: str
