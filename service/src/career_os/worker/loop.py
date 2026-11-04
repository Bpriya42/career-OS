"""Pipeline worker (plan §9.6).

Lanes run independently so a long generation never blocks screening.
"""

import asyncio
import contextlib
import logging

from career_os.worker.generate import run_generation
from career_os.worker.screen import run_screening

log = logging.getLogger("career_os.worker")


class Worker:
    def __init__(self, cfg, rules, repo):
        self.cfg, self.rules, self.repo = cfg, rules, repo
        self._stop = asyncio.Event()
        self._busy = {"screening": False, "generation": False}
        self._tasks: set[asyncio.Task] = set()  # keep references so running tasks are not collected

    def stop(self) -> None:
        self._stop.set()

    async def run_forever(self) -> None:
        while not self._stop.is_set():
            self._dispatch("screening", "awaiting_screening", run_screening)
            self._dispatch("generation", "awaiting_generation", run_generation)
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
                await asyncio.to_thread(fn, self.cfg, self.rules, self.repo, job_id)
            except Exception:  # fn records its own failure; this is a last resort
                log.exception("unhandled error in %s for job %s", lane, job_id)
            finally:
                self._busy[lane] = False

        task = asyncio.create_task(go())
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)
