"""Pipeline worker (plan §9.6).

Phase 1 stub: app.py starts it, so it exists, but it dispatches nothing. Screening and generation
arrive in Phase 2 and replace this body with the dispatch loop from the plan.
"""

import asyncio


class Worker:
    def __init__(self, cfg, rules, repo):
        self.cfg, self.rules, self.repo = cfg, rules, repo
        self._stop = asyncio.Event()

    def stop(self) -> None:
        self._stop.set()

    async def run_forever(self) -> None:
        await self._stop.wait()
