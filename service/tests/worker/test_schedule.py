from datetime import datetime, timedelta, timezone

from career_os.worker.schedule import LastRuns, due_actions, last_runs, next_scan_at

TZ = timezone(timedelta(hours=-5))


def at(day: int, h: int, m: int = 0) -> datetime:
    return datetime(2026, 11, day, h, m, tzinfo=TZ)


def kinds(now: datetime, last: LastRuns) -> list[str]:
    return [t.kind for t in due_actions(now, {}, last)]


def test_housekeeping_not_before_three() -> None:
    assert kinds(at(6, 2, 59), LastRuns()) == []


def test_housekeeping_due_at_three() -> None:
    assert kinds(at(6, 3, 0), LastRuns()) == ["housekeeping"]


def test_once_per_day() -> None:
    assert kinds(at(6, 15), LastRuns(housekeeping_at=at(6, 3, 1))) == []
    assert kinds(at(7, 3, 5), LastRuns(housekeeping_at=at(6, 3, 1))) == ["housekeeping"]


def test_catches_up_once_after_a_gap() -> None:
    assert kinds(at(9, 11), LastRuns(housekeeping_at=at(6, 3, 1))) == ["housekeeping"]


SLOTS = {"scan.times": "07:00,13:00"}


def scan_kinds(now: datetime, last: LastRuns, settings=SLOTS) -> list[str]:
    return [t.kind for t in due_actions(now, settings, last) if t.kind == "scan"]


def test_scan_not_before_the_first_slot() -> None:
    assert scan_kinds(at(6, 6, 59), LastRuns()) == []


def test_scan_due_at_each_slot_once() -> None:
    assert scan_kinds(at(6, 7, 0), LastRuns()) == ["scan"]
    assert scan_kinds(at(6, 8), LastRuns(scan_started_at=at(6, 7, 1))) == []
    assert scan_kinds(at(6, 13, 0), LastRuns(scan_started_at=at(6, 7, 1))) == ["scan"]
    assert scan_kinds(at(6, 14), LastRuns(scan_started_at=at(6, 13, 2))) == []


def test_missed_slots_catch_up_exactly_once() -> None:
    assert scan_kinds(at(6, 15), LastRuns(scan_started_at=at(4, 13, 1))) == ["scan"]
    assert scan_kinds(at(6, 15), LastRuns(scan_started_at=at(6, 15, 1))) == []


def test_scan_request_is_a_schedule_request() -> None:
    (req,) = [t for t in due_actions(at(6, 7), SLOTS, LastRuns()) if t.kind == "scan"]
    assert req.args == {"trigger": "schedule"} and req.requested_by == "schedule"


def test_no_slots_no_scan() -> None:
    assert scan_kinds(at(6, 12), LastRuns(), {"scan.times": ""}) == []
    assert scan_kinds(at(6, 12), LastRuns(), {"scan.times": "noon"}) == []


def test_next_scan_at() -> None:
    assert next_scan_at(at(6, 8), SLOTS) == at(6, 13)
    assert next_scan_at(at(6, 14), SLOTS) == at(7, 7)
    assert next_scan_at(at(6, 14), {"scan.times": ""}) is None


def test_last_runs_reads_the_latest_scan_start(repo) -> None:
    from career_os.db.repos.scans import ScansRepo

    assert last_runs(repo).scan_started_at is None
    ScansRepo(repo).create_run("manual", None)
    assert last_runs(repo).scan_started_at is not None


def test_last_runs_reads_latest_ok_housekeeping_event(repo) -> None:
    from career_os.obs import events

    assert last_runs(repo).housekeeping_at is None
    events.emit(repo, "housekeeping", "daily", "failed")
    assert last_runs(repo).housekeeping_at is None
    events.emit(repo, "housekeeping", "daily", "ok")
    assert last_runs(repo).housekeeping_at is not None
