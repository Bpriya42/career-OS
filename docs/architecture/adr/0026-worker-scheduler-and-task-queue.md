# 0026 — Worker scheduler and task queue

**Status:** Accepted
**Date:** 2026-11-05

> Text from `docs/plans/product_technical_plan.md` §2.6.

**Decision.**
- `worker/loop.py` lanes become `screening`, `generation`, `tasks`, `housekeeping`. Each lane: at most one unit at a time.
- `worker_tasks` table (§3.5) is the queue for every non-job background unit. API endpoints that start background work insert a task and return `202 TaskOut` (§4.2).
- `worker/schedule.py`, called every loop tick (2 s), acts at most once per minute:

```python
def due_actions(now_local: datetime, settings: dict[str, str], last: LastRuns) -> list[TaskRequest]:
    """Pure: which tasks to queue now. `last` holds the latest scan start and housekeeping run."""
    out: list[TaskRequest] = []
    slots = [time.fromisoformat(t) for t in settings["scan.times"].split(",") if t.strip()]
    due_slots = [s for s in slots if now_local.time() >= s]
    if due_slots:
        latest_slot = datetime.combine(now_local.date(), max(due_slots), now_local.tzinfo)
        if last.scan_started_at is None or last.scan_started_at < latest_slot:
            out.append(TaskRequest(kind="scan", args={"trigger": "schedule"}, requested_by="schedule"))
    hk_time = datetime.combine(now_local.date(), time(3, 0), now_local.tzinfo)
    if now_local >= hk_time and (last.housekeeping_at is None or last.housekeeping_at < hk_time):
        out.append(TaskRequest(kind="housekeeping", args={}, requested_by="schedule"))
    return out
```

  This catches up exactly once after sleep and never stacks missed slots. A `scan` task is not queued if one is already `queued` or `running`.
- Housekeeping (daily): retention purge (ADR-0034), log pruning, date-trigger check (Phase C), liveness re-check of saved jobs posted within 30 days still in `queue`/`to_apply` (Phase B).
- Today items and follow-up due dates are computed on read; no scheduled job.
