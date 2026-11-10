# 0034 — Privacy, redaction, retention

**Status:** Accepted
**Date:** 2026-11-05

> Text from `docs/plans/product_technical_plan.md` §2.6.

```python
# obs/redact.py
SECRET_KEY = re.compile(r"(key|token|secret|password|authorization|cookie)", re.I)
SECRET_VAL = [re.compile(r"sk-ant-[A-Za-z0-9_\-]{10,}"), re.compile(r"sk-[A-Za-z0-9_\-]{16,}"),
              re.compile(r"Bearer\s+[A-Za-z0-9._\-]{8,}")]

def redact(value: Any) -> Any:
    """Recursively: dict keys matching SECRET_KEY → "[redacted]"; strings: each SECRET_VAL match → "[redacted]",
    and the literal service token (set by configure()) → "[redacted]"."""
```

- Applied to log records, event details, bridge stderr, trace payload envelopes and error strings stored in `llm_calls.error`.
- Retention settings (§3.6): payload files `obs.payloadRetentionDays` (90); log files `obs.logRetentionDays` (30); `pipeline_events` rows `obs.eventsRetentionDays` (180); total `data/traces` + `data/logs` capped at `obs.maxDiskMb` (500), oldest files deleted first. `llm_calls`, `decision_log` and `feedback_events` rows are kept forever; purged payloads set `llm_calls.payload_path = NULL`.
- **Coding agents and the repository (PL-D22).** Sessions that build twin never reveal secrets (presence checks only), never copy private data (real Twin, `profile/`, `data/`, `eval/`, real emails, real people) into code, fixtures, docs, commits or reports, run real-data checks only on copies and report counts, never write to the real Twin or `data/`, and never upload or push. Enforced by `.githooks/pre-commit` (forbidden paths and secret patterns), `service/tests/test_repo_hygiene.py` (tracked files; fixture identity check when `profile/settings.json` exists), redaction tests, and the Opus wave review. Rules: `implementation_plan_v2.md` §5.0.9 and §8.1.
- Test: `tests/obs/test_no_secrets.py` sets `ANTHROPIC_API_KEY=sk-ant-TESTKEY000000000000` and `OPENAI_API_KEY=sk-TESTKEY0000000000000000`, runs one fake-provider generation, one bridge run with a fake node script, and one failing request, then greps every file under the test's `data/logs` and `data/traces` (decompressed) for those values and the service token.
