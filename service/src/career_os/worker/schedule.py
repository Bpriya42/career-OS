"""What the worker should start now (TP ADR-0026). Pure; Phase A has the housekeeping slot only."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, time

from career_os.db.repos.twin import RunsRepo

HOUSEKEEPING_AT = time(3, 0)


@dataclass(frozen=True)
class TaskRequest:
    kind: str
    args: dict = field(default_factory=dict)
    requested_by: str = "schedule"


@dataclass(frozen=True)
class LastRuns:
    scan_started_at: datetime | None = None
    housekeeping_at: datetime | None = None


def last_runs(src) -> LastRuns:
    at = RunsRepo(src).last_ok_event_at("housekeeping", "daily")
    return LastRuns(housekeeping_at=datetime.fromisoformat(at) if at else None)


def due_actions(now_local: datetime, settings: dict[str, str], last: LastRuns) -> list[TaskRequest]:
    """Which tasks to queue now. Catches up once after a gap and never stacks missed slots."""
    out: list[TaskRequest] = []
    if settings.get("scan.times"):  # Phase B (WP B4) fills in the scan slots
        pass
    hk_time = datetime.combine(now_local.date(), HOUSEKEEPING_AT, now_local.tzinfo)
    if now_local >= hk_time and (last.housekeeping_at is None or last.housekeeping_at < hk_time):
        out.append(TaskRequest(kind="housekeeping"))
    return out
