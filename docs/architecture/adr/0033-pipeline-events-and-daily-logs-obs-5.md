# 0033 — Pipeline events and daily logs (OBS-5)

**Status:** Accepted
**Date:** 2026-11-05

> Text from `docs/plans/product_technical_plan.md` §2.6.

```python
# obs/events.py
def emit(repo: Repo, source: EventSource, kind: str, status: EventStatus, *, duration_ms: int | None = None,
         subject_type: str | None = None, subject_id: int | None = None, task_id: int | None = None,
         detail: Mapping[str, Any] | None = None) -> int: ...

@contextmanager
def span(repo: Repo, source: EventSource, kind: str, **ctx) -> Iterator[SpanHandle]:
    """Emits status='started' on entry and 'ok'/'failed' on exit with duration_ms; on exception records
    {"error": type(e).__name__, "message": redact(str(e))[:500]} and re-raises. SpanHandle.detail is a dict the
    body may fill; SpanHandle.status may be set to 'partial'."""
```

`EventSource` = `worker | bridge | scan | board_health | twin | housekeeping | api | import`. Every `emit` also writes one JSONL log line (`event` = `f"{source}.{kind}"`).
