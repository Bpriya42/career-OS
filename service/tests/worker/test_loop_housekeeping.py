"""The worker checks the housekeeping schedule at most once a minute (TP ADR-0026)."""

import asyncio
from types import SimpleNamespace

from career_os.worker import housekeeping, schedule
from career_os.worker.loop import Worker


def test_schedule_checked_at_most_once_a_minute(monkeypatch):
    runs = []

    def failing_run_daily(cfg, repo):
        runs.append(1)
        raise RuntimeError("boom")

    monkeypatch.setattr(housekeeping, "run_daily", failing_run_daily)
    monkeypatch.setattr(schedule, "due_actions", lambda *a, **k: [SimpleNamespace(kind="housekeeping")])
    monkeypatch.setattr(schedule, "last_runs", lambda repo: {})
    now = [0.0]
    repo = SimpleNamespace(settings=lambda: {})
    worker = Worker(None, None, repo, clock=lambda: now[0])

    async def scenario():
        for t in (0, 2, 30, 61):
            now[0] = float(t)
            worker._dispatch_housekeeping()
            await asyncio.gather(*list(worker._tasks))

    asyncio.run(scenario())
    assert len(runs) == 2
