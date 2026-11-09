# 0032 — Feedback signals (OBS-3)

**Status:** Accepted
**Date:** 2026-11-05

> Text from `docs/plans/product_technical_plan.md` §2.6.

```python
# obs/feedback.py
def record(repo: Repo, kind: FeedbackKind, *, llm_call_id: int | None = None, decision_id: int | None = None,
           subject_type: str | None = None, subject_id: int | None = None, run_uid: str | None = None,
           before: str | None = None, after: str | None = None, detail: Mapping[str, Any] | None = None) -> int:
    """When before and after are both given: diff = unified diff (n=1), edit_distance = 1 - SequenceMatcher(None,
    before, after, autojunk=False).ratio(), rounded to 4 places."""
```

Outputs store the `llm_call_id` that produced them (`artifacts.llm_call_id`, `contact_steps.draft_llm_call_id`, `followups.llm_call_id`, `job_questions.llm_call_id`, `cover_letters.llm_call_id`, `answer_bank.llm_call_id`). Outcomes (`kind='outcome'`) attach to the job and the `run_uid` of its latest successful generation.
