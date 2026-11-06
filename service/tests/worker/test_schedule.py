from datetime import datetime, timedelta, timezone

from career_os.worker.schedule import LastRuns, due_actions, last_runs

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


def test_no_scan_slots_in_phase_a() -> None:
    assert due_actions(at(6, 12), {"scan.times": "08:00,12:00"}, LastRuns()) == [
        t for t in due_actions(at(6, 12), {}, LastRuns())
    ]


def test_last_runs_reads_latest_ok_housekeeping_event(repo) -> None:
    from career_os.obs import events

    assert last_runs(repo).housekeeping_at is None
    events.emit(repo, "housekeeping", "daily", "failed")
    assert last_runs(repo).housekeeping_at is None
    events.emit(repo, "housekeeping", "daily", "ok")
    assert last_runs(repo).housekeeping_at is not None
