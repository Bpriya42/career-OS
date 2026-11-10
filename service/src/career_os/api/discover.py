"""Discover endpoints (TP §4.5): grouped results with signals, evaluate, skip/restore, alert import."""

import json
from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Query, Request

from career_os.api.errors import ApiError
from career_os.api.estimate import estimate
from career_os.api.jobs import JobOut
from career_os.api.tasks import to_out
from career_os.bridge import ingest, scripts
from career_os.bridge.env import BridgeUnavailable
from career_os.bridge.paths import RootPaths
from career_os.bridge.writers import ApplicationRow, write_applications
from career_os.db.repos.discover import DiscoverRepo
from career_os.db.repos.tasks import TasksRepo
from career_os.domain.contracts.discover import (
    AlertImportOut,
    DiscoverGroups,
    DiscoverOut,
    EvaluateAllEstimate,
    EvaluateAllIn,
    FilteredOut,
    FilteredReason,
    LinkedinAlertIn,
    ResultSignals,
    ScanResultRow,
    ScanRunOut,
    ScanStatus,
    SkipIn,
)
from career_os.domain.contracts.tasks import TaskOut
from career_os.domain.dedupe import company_key
from career_os.obs import decisions
from career_os.worker.task_handlers.discover import ResultDuplicate, ResultNotFound, evaluate_result

router = APIRouter(tags=["discover"])

FILTER_LABELS = {
    "skipped_title": "Senior / off-target title",
    "skipped_location": "Outside your locations",
    "skipped_age": "Older than the scan window",
    "skipped_experience": "Asks more years than your band",
    "skipped_expired": "Closed posting",
    "skipped_content": "Content filter",
    "skipped_visa": "Visa filter",
    "skipped_country_eligibility": "Country eligibility",
    "skipped_no_apply_control": "No apply button found",
    "skipped_invalid_url": "Invalid link",
    "skipped_blocked_host": "Blocked host",
}


def source_label(portal: str) -> str:
    p = (portal or "").lower()
    if p == "linkedin":
        return "LinkedIn alert"
    if p.startswith("hackernews") or p.startswith("hn"):
        return "HN Who's hiring"
    if p.startswith("builtin"):
        return "Built In"
    return "Company board"


def _aware(iso: str | None) -> datetime | None:
    if not iso:
        return None
    try:
        d = datetime.fromisoformat(iso.replace("Z", "+00:00"))
    except ValueError:
        return None
    return d if d.tzinfo else d.replace(tzinfo=UTC)


def _reason(row) -> str:
    try:
        return str(json.loads(row["decision_result"] or "{}").get("reason") or "")
    except (ValueError, AttributeError):
        return ""


def _row_out(r, warm: dict[str, int], now: datetime) -> ScanResultRow:
    try:
        sig = json.loads(r["signals"] or "{}")
    except ValueError:
        sig = {}
    posted = _aware(r["posted_at"])
    return ScanResultRow(
        id=r["id"],
        title=r["title"],
        company=r["company"],
        companyId=r["company_id"],
        companyTier=r["company_tier"],
        location=r["location"],
        portal=r["portal"],
        sourceLabel=source_label(r["portal"]),
        url=r["url"],
        postedAt=r["posted_at"],
        firstSeen=r["first_seen"],
        fresh=posted is not None and now - posted < timedelta(hours=24),
        group=r["triage_group"],
        groupReason=_reason(r),
        signals=ResultSignals(
            warmCount=warm.get(company_key(r["company"]), 0),
            repostCount=int(sig.get("repostCount") or 0),
            aboveBand=bool(sig.get("aboveBand")),
            triggerContactIds=[int(x) for x in sig.get("triggerContactIds") or []],
        ),
        jobId=r["job_id"],
    )


def _scan_status(disc: DiscoverRepo) -> ScanStatus:
    s = disc.scan_summary()
    run = s["run"]
    last = None
    if run is not None:
        last = ScanRunOut(
            id=run["id"],
            trigger=run["trigger"],
            status=run["status"],
            startedAt=run["started_at"],
            finishedAt=run["finished_at"],
            scanned=run["scanned"],
            found=run["found"],
            filtered=run["filtered"],
            duplicates=run["duplicates"],
            added=run["added"],
            closedDropped=run["closed_dropped"],
            boardErrors=run["board_errors"],
        )
    return ScanStatus(
        lastRun=last,
        nextAt=None,
        running=s["task_id"] is not None,
        taskId=s["task_id"],
        companies=s["companies"],
        boards=s["boards"],
    )


@router.get("/discover", response_model=DiscoverOut)
def get_discover(request: Request, days: int = Query(default=7, ge=1)) -> DiscoverOut:
    disc = DiscoverRepo(request.app.state.repo)
    now = datetime.now(UTC)
    warm = disc.warm_counts()
    groups: dict[str, list[ScanResultRow]] = {"worth": [], "maybe": [], "skip": []}
    for r in disc.window_rows(days):
        if r["triage_group"] in groups:
            groups[r["triage_group"]].append(_row_out(r, warm, now))
    n = len(groups["worth"])
    usd = estimate(request, action="screen", count=n).usd if n else 0.0
    return DiscoverOut(
        scan=_scan_status(disc),
        groups=DiscoverGroups(**groups),
        filteredCount=disc.filtered_count(days),
        evaluateAll=EvaluateAllEstimate(count=n, estimateUsd=usd),
    )


@router.get("/discover/filtered", response_model=FilteredOut)
def get_filtered(request: Request, runId: int | None = None) -> FilteredOut:
    disc = DiscoverRepo(request.app.state.repo)
    run_id = runId if runId is not None else disc.latest_run_id()
    if run_id is None:
        return FilteredOut(runId=None, reasons=[], rows=[])
    warm, now = disc.warm_counts(), datetime.now(UTC)
    return FilteredOut(
        runId=run_id,
        reasons=[
            FilteredReason(status=s, label=FILTER_LABELS.get(s, s.replace("_", " ")), count=n)
            for s, n in disc.filtered_reasons(run_id)
        ],
        rows=[_row_out(r, warm, now) for r in disc.filtered_rows(run_id)],
    )


@router.post("/discover/evaluate-all", status_code=202, response_model=TaskOut)
def evaluate_all(body: EvaluateAllIn, request: Request) -> TaskOut:
    tasks = TasksRepo(request.app.state.repo)
    task_id = tasks.enqueue("evaluate_batch", {"ids": body.ids})
    return to_out(tasks.get(task_id))


@router.post("/discover/linkedin-alert", response_model=AlertImportOut)
def linkedin_alert(body: LinkedinAlertIn, request: Request) -> AlertImportOut:
    cfg, repo, rules = request.app.state.cfg, request.app.state.repo, request.app.state.rules
    paths = RootPaths.for_cfg(cfg)
    rows = [
        ApplicationRow(
            job_id=j["id"],
            date=j["captured_at"][:10],
            company=j["company"],
            role=j["title"],
            score=j["fit_total"],
            status=j["column_key"],
        )
        for j in DiscoverRepo(repo).application_rows()
    ]
    write_applications(paths, rows)  # the tracker is read by linkedin-import to skip known roles
    try:
        res = scripts.linkedin_import(paths, body.text, cfg=cfg, src=repo)
    except BridgeUnavailable as e:
        raise ApiError(503, str(e), "dependency_missing") from e
    except RuntimeError as e:
        raise ApiError(503, str(e), "dependency_missing") from e
    if res.error:
        raise ApiError(422, str(res.error))
    if res.added:
        ingest.ingest_new_history_rows(
            repo, paths, rules, repo.settings(), scan_run_id=None, source_label="LinkedIn alert"
        )
    return AlertImportOut(added=res.added, already=res.already, found=res.found, message=res.message)


@router.post("/discover/{result_id}/evaluate", status_code=201, response_model=JobOut)
def evaluate(result_id: int, request: Request) -> JobOut:
    cfg, repo = request.app.state.cfg, request.app.state.repo
    try:
        job_id = evaluate_result(cfg, repo, result_id)
    except ResultNotFound:
        raise ApiError(404, "Result not found.") from None
    except ResultDuplicate as e:
        raise ApiError(409, "duplicate", "duplicate", jobId=e.job_id) from None
    return JobOut(job=repo.get_job_model(job_id))


def _change_group(request: Request, result_id: int, group: str, chosen: str, *, dismissed: bool):
    repo = request.app.state.repo
    disc = DiscoverRepo(repo)
    if disc.get_result(result_id) is None:
        raise ApiError(404, "Result not found.")
    disc.set_group(result_id, group, dismissed=dismissed)
    decisions.user_chose(repo, "triage", "scan_result", result_id, chosen)
    return _row_out(disc.get_result(result_id), disc.warm_counts(), datetime.now(UTC))


@router.post("/discover/{result_id}/skip", response_model=ScanResultRow)
def skip(result_id: int, request: Request, body: SkipIn | None = None) -> ScanResultRow:
    return _change_group(request, result_id, "skip", "skip", dismissed=True)


@router.post("/discover/{result_id}/restore", response_model=ScanResultRow)
def restore(result_id: int, request: Request) -> ScanResultRow:
    return _change_group(request, result_id, "maybe", "restore", dismissed=False)
