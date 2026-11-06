"""Pipeline events and the span context manager (TP ADR-0033)."""

import json
import logging
import time
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime

from career_os.db.repos.obs import ObsRepo
from career_os.obs.redact import redact

log = logging.getLogger("career_os.events")


def emit(
    src,
    source,
    kind,
    status,
    *,
    duration_ms=None,
    subject_type=None,
    subject_id=None,
    task_id=None,
    detail=None,
) -> int:
    clean = redact(detail or {})
    row_id = ObsRepo(src).insert_event(
        source=source,
        kind=kind,
        status=status,
        duration_ms=duration_ms,
        subject_type=subject_type,
        subject_id=subject_id,
        task_id=task_id,
        detail=json.dumps(clean, default=str),
        at=datetime.now(UTC).isoformat(),
    )
    log.info(
        "%s.%s %s",
        source,
        kind,
        status,
        extra={
            "event": f"{source}.{kind}",
            "duration_ms": duration_ms,
            "subject_type": subject_type,
            "subject_id": subject_id,
            "task_id": task_id,
            "detail": clean,
        },
    )
    return row_id


@dataclass
class SpanHandle:
    detail: dict = field(default_factory=dict)
    status: str = "ok"


@contextmanager
def span(src, source, kind, *, subject_type=None, subject_id=None, task_id=None):
    h = SpanHandle()
    emit(src, source, kind, "started", subject_type=subject_type, subject_id=subject_id, task_id=task_id)
    t0 = time.monotonic()
    try:
        yield h
    except BaseException as e:
        h.detail.update(error=type(e).__name__, message=str(redact(str(e)))[:500])
        emit(
            src,
            source,
            kind,
            "failed",
            duration_ms=int((time.monotonic() - t0) * 1000),
            subject_type=subject_type,
            subject_id=subject_id,
            task_id=task_id,
            detail=h.detail,
        )
        raise
    emit(
        src,
        source,
        kind,
        h.status,
        duration_ms=int((time.monotonic() - t0) * 1000),
        subject_type=subject_type,
        subject_id=subject_id,
        task_id=task_id,
        detail=h.detail,
    )
