"""What the worker should start now (TP ADR-0026): the scan slots and the housekeeping slot."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, time, timedelta

from career_os.db.repos.scans import ScansRepo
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
    scan_at = ScansRepo(src).last_started_at()
    return LastRuns(
        scan_started_at=datetime.fromisoformat(scan_at) if scan_at else None,
        housekeeping_at=datetime.fromisoformat(at) if at else None,
    )


def scan_slots(settings: dict[str, str]) -> list[time]:
    """The `scan.times` setting as times of day; entries that are not HH:MM are ignored."""
    out: list[time] = []
    for part in (settings.get("scan.times") or "").split(","):
        try:
            out.append(time.fromisoformat(part.strip()))
        except ValueError:
            continue
    return out


def next_scan_at(now_local: datetime, settings: dict[str, str]) -> datetime | None:
    """The next slot after `now_local`, today or tomorrow; None when no slots are set."""
    slots = sorted(scan_slots(settings))
    if not slots:
        return None
    for day in (now_local.date(), now_local.date() + timedelta(days=1)):
        for t in slots:
            at = datetime.combine(day, t, now_local.tzinfo)
            if at > now_local:
                return at
    return None


def due_actions(now_local: datetime, settings: dict[str, str], last: LastRuns) -> list[TaskRequest]:
    """Which tasks to queue now. Catches up once after a gap and never stacks missed slots."""
    out: list[TaskRequest] = []
    due_slots = [t for t in scan_slots(settings) if now_local.time() >= t]
    if due_slots:
        latest = datetime.combine(now_local.date(), max(due_slots), now_local.tzinfo)
        if last.scan_started_at is None or last.scan_started_at < latest:
            out.append(TaskRequest(kind="scan", args={"trigger": "schedule"}))
    hk_time = datetime.combine(now_local.date(), HOUSEKEEPING_AT, now_local.tzinfo)
    if now_local >= hk_time and (last.housekeeping_at is None or last.housekeeping_at < hk_time):
        out.append(TaskRequest(kind="housekeeping"))
    return out
