# 0028 — `obs/` package and pure decisions

**Status:** Accepted
**Date:** 2026-11-05

> Text from `docs/plans/product_technical_plan.md` §2.6.

**Decision.**
- `service/src/career_os/obs/`: `trace.py`, `prompts.py`, `decisions.py`, `feedback.py`, `events.py`, `logging.py`, `redact.py`, `retention.py`. It may import `db`, `rules` and `domain` (types only). `api`, `worker`, `llm`, `bridge` import it.
- `domain/decision.py` (pure):

```python
@dataclass(frozen=True)
class Decision:
    kind: DecisionKind                  # Literal, §3.7
    subject_type: SubjectType           # "job" | "contact" | "campaign" | "scan_result" | "followup" | "reply" | "today_item"
    subject_id: int | None
    inputs: Mapping[str, Any]           # JSON-serialisable; everything the rule read
    rule_ref: str                       # "today.json@3f2a9c1b07de"
    result: Mapping[str, Any]           # JSON-serialisable
    result_key: str                     # short label for grouping: "A", "worth", "rank:3"
```

- Domain functions return `Decision` alongside their result; callers pass it to `obs.decisions.record()`.
- `rules.py` gains `Rules.fileVersions: dict[str, str]` = `{"today.json": "<sha256[:12]>", …}` for every file in `rules/`, computed at load. `rule_ref` = `f"{file}@{version}"`.
