"""The tasks lane runner (TP ADR-0026): claim the oldest queued task and run its handler."""

import json

from career_os.bridge.env import BridgeUnavailable
from career_os.db.repos.tasks import TasksRepo
from career_os.obs import events
from career_os.obs.redact import redact
from career_os.worker.task_handlers import TaskContext, all_handlers


class _NoHandler(Exception):
    pass


def _plain_error(e: Exception) -> str:
    if isinstance(e, BridgeUnavailable):
        return str(e)  # already a plain sentence
    return f"{type(e).__name__}: {redact(str(e))}"[:500]


def run_one(cfg, rules, repo) -> bool:
    """Claim the oldest queued task and run its handler inside obs.events.span('worker', 'task.<kind>').
    Unknown kind → failed 'no handler for <kind>'. Handler exceptions → failed with a plain sentence
    (BridgeUnavailable message as is; others '<Type>: <message>' redacted). False if nothing queued."""
    tasks = TasksRepo(repo)
    row = tasks.claim_next()
    if row is None:
        return False
    task_id, kind = row["id"], row["kind"]
    try:
        with events.span(repo, "worker", f"task.{kind}", task_id=task_id) as h:
            handler = all_handlers().get(kind)
            if handler is None:
                raise _NoHandler(f"no handler for {kind}")
            args = json.loads(row["args"] or "{}")
            result = handler(TaskContext(cfg=cfg, rules=rules, repo=repo, task_id=task_id, args=args))
            h.detail["taskId"] = task_id
    except _NoHandler as e:
        tasks.finish(task_id, "failed", error=str(e))
    except Exception as e:  # the span has recorded the failure; the task row gets the plain sentence
        tasks.finish(task_id, "failed", error=_plain_error(e))
    else:
        tasks.finish(task_id, "succeeded", result=result)
    return True
