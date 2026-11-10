# 0031 — Decision log (OBS-4)

**Status:** Accepted
**Date:** 2026-11-05

> Text from `docs/plans/product_technical_plan.md` §2.6.

```python
# obs/decisions.py
def record(repo: Repo, d: Decision, *, dedup_hours: int = 24) -> int:
    """Insert unless the same (kind, subject, inputs_hash) exists within dedup_hours; return the row id either way."""

def user_chose(repo: Repo, kind: DecisionKind, subject_type: str, subject_id: int, chosen: str) -> bool:
    """Find the latest decision for this subject and kind. If `chosen` != its result_key, set
    overridden_to=chosen and overridden_at=now and return True. Idempotent."""
```

`inputs_hash` = sha256 of `json.dumps(inputs, sort_keys=True, separators=(",", ":"))`. Call sites are listed per work package in `implementation_plan_v2.md`.
