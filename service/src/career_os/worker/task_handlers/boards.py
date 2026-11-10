"""Board health status (TP §4.6). No task handler: scan.py (WP B4) updates health during scans."""

from career_os.domain.contracts.companies import BoardStatus
from career_os.worker.task_handlers import Handler

HANDLERS: dict[str, Handler] = {}


def board_status(row, last_error: str | None, task, was_ok: bool = False) -> BoardStatus:
    """`row` is a failing companies row (or None); `task` a queued/running retry_board task row or None;
    `was_ok`: the board answered at an earlier scan (portal-health.tsv). retrying > moved > not_responding."""
    if row is not None and row["health"] == "ok":
        return "working"
    if task is not None:
        return "retrying"
    if was_ok and last_error and "404" in last_error:
        return "moved"
    return "not_responding"
