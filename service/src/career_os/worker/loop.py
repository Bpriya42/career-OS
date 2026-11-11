"""Pipeline worker (plan §9.6).

Lanes run independently so a long generation never blocks screening.
"""

import asyncio
import contextlib
import dataclasses
import logging
import time
from datetime import datetime

from career_os.db.repos.tasks import TasksRepo
from career_os.twin_paths import effective_twin_root
from career_os.worker import housekeeping, schedule, tasks
from career_os.worker.generate import run_generation
from career_os.worker.screen import run_screening

log = logging.getLogger("career_os.worker")


class Worker:
    def __init__(self, cfg, rules, repo, clock=time.monotonic):
        self.cfg, self.rules, self.repo = cfg, rules, repo
        self._clock = clock
        self._hk_checked_at: float | None = None
        self._stop = asyncio.Event()
        self._busy = {"screening": False, "generation": False, "tasks": False, "housekeeping": False}
        self._tasks: set[asyncio.Task] = set()  # keep references so running tasks are not collected

    def stop(self) -> None:
        self._stop.set()

    async def run_forever(self) -> None:
        TasksRepo(self.repo).fail_orphans()  # 'running' -> failed("service restarted")
        while not self._stop.is_set():
            self._dispatch("screening", "awaiting_screening", run_screening)
            self._dispatch("generation", "awaiting_generation", run_generation)
            self._dispatch_tasks()
            self._dispatch_housekeeping()
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(self._stop.wait(), timeout=2.0)

    def _dispatch(self, lane: str, status: str, fn) -> None:
        if self._busy[lane]:
            return
        job_id = self.repo.next_job_id(status)  # oldest captured_at with that status
        if job_id is None:
            return
        self._busy[lane] = True

        async def go():
            try:
                cfg = dataclasses.replace(
                    self.cfg, twin_root=effective_twin_root(self.cfg, self.repo.settings())
                )
                await asyncio.to_thread(fn, cfg, self.rules, self.repo, job_id)
            except Exception:  # fn records its own failure; this is a last resort
                log.exception("unhandled error in %s for job %s", lane, job_id)
            finally:
                self._busy[lane] = False

        task = asyncio.create_task(go())
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    def _dispatch_tasks(self) -> None:
        if self._busy["tasks"]:
            return
        if not TasksRepo(self.repo).list(status="queued", limit=1):
            return
        self._busy["tasks"] = True

        async def go():
            try:
                cfg = dataclasses.replace(
                    self.cfg, twin_root=effective_twin_root(self.cfg, self.repo.settings())
                )
                await asyncio.to_thread(tasks.run_one, cfg, self.rules, self.repo)
            except Exception:  # run_one records its own failure; this is a last resort
                log.exception("unhandled error in the tasks lane")
            finally:
                self._busy["tasks"] = False

        task = asyncio.create_task(go())
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    def _dispatch_housekeeping(self) -> None:
        if self._busy["housekeeping"]:
            return
        now = self._clock()
        if self._hk_checked_at is not None and now - self._hk_checked_at < 60:
            return  # TP ADR-0026: the schedule is checked at most once a minute
        self._hk_checked_at = now
        try:
            due = schedule.due_actions(
                datetime.now().astimezone(), self.repo.settings(), schedule.last_runs(self.repo)
            )
        except Exception:
            log.exception("could not check the schedule")
            return
        for t in due:  # scan slots go to the tasks lane; never stack a second scan
            if t.kind == "housekeeping":
                continue
            queue = TasksRepo(self.repo)
            if queue.running_or_queued(t.kind) is None:
                queue.enqueue(t.kind, t.args, t.requested_by)
        if not any(t.kind == "housekeeping" for t in due):
            return
        self._busy["housekeeping"] = True

        async def go():
            try:
                await asyncio.to_thread(housekeeping.run_daily, self.cfg, self.repo)
            except Exception:  # run_daily's span records the failure; this is a last resort
                log.exception("unhandled error in housekeeping")
            finally:
                self._busy["housekeeping"] = False

        task = asyncio.create_task(go())
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)
