"""Scan endpoints (TP §4.5)."""

from datetime import datetime

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from career_os.api.tasks import to_out
from career_os.db.repos.scans import ScansRepo
from career_os.db.repos.tasks import TasksRepo
from career_os.domain.contracts.discover import ScanRunOut, ScanStartIn, ScanStatus
from career_os.domain.contracts.tasks import TaskOut
from career_os.obs import events
from career_os.worker import schedule

router = APIRouter(tags=["scans"])
SCAN_KINDS = ("scan", "retry_board", "retry_all")


def running_scan_task(repo):
    tasks = TasksRepo(repo)
    for kind in SCAN_KINDS:
        row = tasks.running_or_queued(kind)
        if row is not None:
            return row
    return None


def run_out(r) -> ScanRunOut:
    return ScanRunOut(
        id=r["id"],
        trigger=r["trigger"],
        status=r["status"],
        startedAt=r["started_at"],
        finishedAt=r["finished_at"],
        scanned=r["scanned"],
        found=r["found"],
        filtered=r["filtered"],
        duplicates=r["duplicates"],
        added=r["added"],
        closedDropped=r["closed_dropped"],
        boardErrors=r["board_errors"],
    )


def scan_status(repo) -> ScanStatus:
    scans = ScansRepo(repo)
    last = scans.latest_run()
    running = running_scan_task(repo)
    nxt = schedule.next_scan_at(datetime.now().astimezone(), repo.settings())
    companies, boards = scans.counts()
    return ScanStatus(
        lastRun=run_out(last) if last else None,
        nextAt=nxt.isoformat() if nxt else None,
        running=running is not None,
        taskId=running["id"] if running else None,
        companies=companies,
        boards=boards,
    )


@router.post("/scans", status_code=202, response_model=TaskOut)
def start_scan(request: Request, body: ScanStartIn | None = None) -> TaskOut | JSONResponse:
    repo = request.app.state.repo
    busy = running_scan_task(repo)
    if busy is not None:  # the body is the running task (TP §4.5), with the usual detail and code
        content = to_out(busy).model_dump() | {"detail": "A scan is already running.", "code": "busy"}
        return JSONResponse(status_code=409, content=content)
    trigger = (body.trigger if body else None) or "manual"
    task_id = TasksRepo(repo).enqueue("scan", {"trigger": trigger}, "user")
    events.emit(repo, "scan", "requested", "ok", task_id=task_id, detail={"trigger": trigger})
    return to_out(TasksRepo(repo).get(task_id))


@router.get("/scans/latest", response_model=ScanStatus)
def latest_scan(request: Request) -> ScanStatus:
    return scan_status(request.app.state.repo)
