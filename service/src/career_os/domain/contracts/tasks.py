"""Task contracts (TP §4.2). Mirrors TaskOut in shared/types/common.ts."""

from typing import Any

from pydantic import BaseModel

from career_os.domain.types import TaskKind, TaskStatus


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
