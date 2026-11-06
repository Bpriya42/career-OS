"""Feedback signals on model outputs, with unified diff and edit distance (TP ADR-0032)."""

import difflib
import json
from datetime import UTC, datetime

from career_os.db.repos.obs import ObsRepo


def edit_distance(before: str, after: str) -> float:
    return round(1 - difflib.SequenceMatcher(None, before, after, autojunk=False).ratio(), 4)


def record(
    src,
    kind,
    *,
    llm_call_id=None,
    decision_id=None,
    subject_type=None,
    subject_id=None,
    run_uid=None,
    before: str | None = None,
    after: str | None = None,
    detail=None,
) -> int:
    diff = dist = None
    if before is not None and after is not None:
        diff = "".join(difflib.unified_diff(before.splitlines(True), after.splitlines(True), n=1))
        dist = edit_distance(before, after)
    return ObsRepo(src).insert_feedback(
        kind=kind,
        llm_call_id=llm_call_id,
        decision_id=decision_id,
        subject_type=subject_type,
        subject_id=subject_id,
        run_uid=run_uid,
        detail=json.dumps(detail or {}, default=str),
        diff=diff,
        edit_distance=dist,
        at=datetime.now(UTC).isoformat(),
    )
