"""GET /tasks and /tasks/{id}. Tolerant of a missing `worker_tasks` table until Phase B creates it."""

from fastapi import APIRouter, HTTPException, Query, Request

from career_os.db.repos.platform import PlatformRepo
from career_os.domain.contracts.platform import TaskKind, TaskList, TaskOut, TaskStatus

router = APIRouter(tags=["tasks"])


@router.get("/tasks", response_model=TaskList)
def list_tasks(
    request: Request,
    kind: TaskKind | None = None,
    status: TaskStatus | None = None,
    limit: int = Query(default=20, ge=1, le=200),
) -> TaskList:
    rows = PlatformRepo(request.app.state.repo).list_tasks(kind, status, limit)
    return TaskList(tasks=[TaskOut(**r) for r in rows])


@router.get("/tasks/{task_id}", response_model=TaskOut)
def get_task(task_id: int, request: Request) -> TaskOut:
    row = PlatformRepo(request.app.state.repo).get_task(task_id)
    if row is None:
        raise HTTPException(404, "Task not found")
    return TaskOut(**row)
