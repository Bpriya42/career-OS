"""Task handler registry (TP ADR-0026). Each module fills its own HANDLERS dict in its own WP."""

from collections.abc import Callable
from dataclasses import dataclass

from career_os.config import Config
from career_os.db.repo import Repo
from career_os.rules import Rules


@dataclass(frozen=True)
class TaskContext:
    cfg: Config
    rules: Rules
    repo: Repo
    task_id: int
    args: dict


Handler = Callable[[TaskContext], dict]  # returns the task's `result` JSON


def all_handlers() -> dict[str, Handler]:
    from career_os.worker.task_handlers import (
        boards,
        companies,
        connections,
        discover,
        liveness,
        scan,
        suggestions,
    )

    merged: dict[str, Handler] = {}
    for mod in (scan, boards, companies, suggestions, discover, liveness, connections):
        merged.update(mod.HANDLERS)
    return merged
