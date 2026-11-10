"""GET /tasks and /tasks/{id}, read from `worker_tasks` (TP §4.2)."""

import json

from fastapi import APIRouter, HTTPException, Query, Request

from career_os.db.repos.tasks import TasksRepo
from career_os.domain.contracts.tasks import TaskList, TaskOut
from career_os.domain.types import TaskKind, TaskStatus

router = APIRouter(tags=["tasks"])


def to_out(r) -> TaskOut:
    result = r["result"]
    return TaskOut(
        id=r["id"],
        kind=r["kind"],
        status=r["status"],
        requestedAt=r["requested_at"],
        startedAt=r["started_at"],
        finishedAt=r["finished_at"],
        error=r["error"],
        result=json.loads(result) if result else None,
    )


@router.get("/tasks", response_model=TaskList)
def list_tasks(
    request: Request,
    kind: TaskKind | None = None,
    status: TaskStatus | None = None,
    limit: int = Query(default=20, ge=1, le=200),
) -> TaskList:
    rows = TasksRepo(request.app.state.repo).list(kind, status, limit)
    return TaskList(tasks=[to_out(r) for r in rows])


@router.get("/tasks/{task_id}", response_model=TaskOut)
def get_task(task_id: int, request: Request) -> TaskOut:
    row = TasksRepo(request.app.state.repo).get(task_id)
    if row is None:
        raise HTTPException(404, "Task not found")
    return to_out(row)
