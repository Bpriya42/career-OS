"""Decision log writer with dedup and override tracking (TP ADR-0031)."""

import hashlib
import json
from datetime import UTC, datetime, timedelta

from career_os.db.repos.obs import ObsRepo
from career_os.domain.decision import Decision


def _json(v) -> str:
    return json.dumps(v, sort_keys=True, separators=(",", ":"), default=str)


def record(src, d: Decision, *, dedup_hours: int = 24) -> int:
    repo = ObsRepo(src)
    inputs = _json(d.inputs)
    h = hashlib.sha256(inputs.encode()).hexdigest()
    now = datetime.now(UTC)
    if dedup_hours > 0:
        since = (now - timedelta(hours=dedup_hours)).isoformat()
        hit = repo.recent_decision(d.kind, d.subject_type, d.subject_id, h, since)
        if hit is not None:
            return hit
    return repo.insert_decision(d, inputs, h, _json(d.result), now.isoformat())


def user_chose(src, kind: str, subject_type: str, subject_id: int, chosen: str) -> bool:
    repo = ObsRepo(src)
    row = repo.latest_decision(kind, subject_type, subject_id)
    if row is None or row["result_key"] == chosen or row["overridden_to"] == chosen:
        return False
    repo.set_override(row["id"], chosen, datetime.now(UTC).isoformat())
    return True
