# 0027 — Logging and error responses

**Status:** Accepted
**Date:** 2026-11-05

> Text from `docs/plans/product_technical_plan.md` §2.6.

**Decision.**
- `obs/logging.py: configure(cfg)` is called once in `create_app()`. Handlers:
  - `JsonlHandler(data/logs)`: one JSON object per line in `data/logs/YYYY-MM-DD.jsonl` (local date). When the file passes `obs.logMaxMb`, it continues in `YYYY-MM-DD.1.jsonl`, `.2`, …
  - Console handler with the existing human format.
  - The existing `_DropQueryString` access filter stays.
- Every record passes through `redact()` (ADR-0034) before formatting.
- Record shape:

```json
{"ts":"2026-11-06T07:00:03.412Z","level":"INFO","logger":"career_os.bridge","event":"bridge.run","msg":"scan.mjs exit 0","run_uid":null,"job_id":null,"task_id":12,"duration_ms":183220}
```

- User-facing errors are unchanged: FastAPI `{"detail": "<plain sentence>"}`. New endpoints may add `"code"` (§4.0.4). Every failure becomes a visible state with a Retry: job `*_failed`, task `failed`, board `failing`, scan run `failed`.
