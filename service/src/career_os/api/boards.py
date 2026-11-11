"""Board health endpoints (TP §4.6)."""

import json

from fastapi import APIRouter, Request

from career_os.api.errors import ApiError
from career_os.api.tasks import to_out
from career_os.bridge.paths import RootPaths
from career_os.db.repos.companies import CompaniesRepo
from career_os.db.repos.tasks import TasksRepo
from career_os.domain.contracts.companies import BoardHealthOut, BoardHealthRow
from career_os.domain.contracts.tasks import TaskOut
from career_os.obs import events
from career_os.worker.task_handlers.boards import board_status
from career_os.worker.task_handlers.scan import HEALTHY

router = APIRouter(tags=["boards"])
BUSY = "A scan is already running. Try again when it finishes."


def _active(tasks: TasksRepo, kind: str) -> list:
    return [t for st in ("queued", "running") for t in tasks.list(kind=kind, status=st, limit=200)]


def _retry_task_for(tasks: TasksRepo, company_id: int):
    for t in _active(tasks, "retry_board"):
        if json.loads(t["args"] or "{}").get("companyId") == company_id:
            return t
    return None


def _ever_ok(request: Request) -> set[str]:
    """Company names that answered (reachable/empty) at some scan (portal-health.tsv keeps every row)."""
    path = RootPaths.for_cfg(request.app.state.cfg).portal_health
    if not path.exists():
        return set()
    out = set()
    for ln in path.read_text(encoding="utf-8").replace("\r\n", "\n").split("\n"):
        cells = ln.split("\t")
        if len(cells) >= 3 and cells[2] in HEALTHY:
            out.add(cells[1])
    return out


@router.get("/boards/health", response_model=BoardHealthOut)
def board_health(request: Request) -> BoardHealthOut:
    repo, tasks = request.app.state.repo, TasksRepo(request.app.state.repo)
    ever_ok = _ever_ok(request)
    rows = CompaniesRepo(repo).list_enabled_raw()
    failing: list[BoardHealthRow] = []
    for r in rows:
        if r["health"] != "failing":
            continue
        task = _retry_task_for(tasks, r["id"])
        status = board_status(r, r["health_reason"], task, was_ok=r["name"] in ever_ok)
        failing.append(
            BoardHealthRow(
                companyId=r["id"],
                name=r["name"],
                reason=r["health_reason"] or "The board did not respond.",
                since=r["failing_since"],
                status=status,
                taskId=task["id"] if task else None,
            )
        )
    return BoardHealthOut(failing=failing, working=sum(1 for r in rows if r["health"] == "ok"))


@router.post("/boards/retry-all", status_code=202, response_model=TaskOut)
def retry_all(request: Request) -> TaskOut:
    repo, tasks = request.app.state.repo, TasksRepo(request.app.state.repo)
    if any(_active(tasks, k) for k in ("scan", "retry_all", "retry_board")):
        raise ApiError(409, BUSY, "busy")
    task_id = tasks.enqueue("retry_all", {})
    events.emit(repo, "board_health", "retry_all", "ok", task_id=task_id)
    return to_out(tasks.get(task_id))


@router.post("/boards/{company_id}/retry", status_code=202, response_model=TaskOut)
def retry_board(company_id: int, request: Request) -> TaskOut:
    repo, tasks = request.app.state.repo, TasksRepo(request.app.state.repo)
    row = CompaniesRepo(repo).get_raw(company_id)
    if row is None:
        raise ApiError(404, "Company not found.")
    if _retry_task_for(tasks, company_id) or any(_active(tasks, k) for k in ("scan", "retry_all")):
        raise ApiError(409, BUSY, "busy")
    task_id = tasks.enqueue("retry_board", {"companyId": company_id, "company": row["name"]})
    events.emit(
        repo, "board_health", "retry", "ok", subject_type="company", subject_id=company_id, task_id=task_id
    )
    return to_out(tasks.get(task_id))
