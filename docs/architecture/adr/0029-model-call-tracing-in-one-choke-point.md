# 0029 — Model-call tracing in one choke point (OBS-1)

**Status:** Accepted
**Date:** 2026-11-05

> Text from `docs/plans/product_technical_plan.md` §2.6.

**Decision.**
- New public signatures in `llm/client.py`:

```python
@dataclass(frozen=True)
class Subject:
    type: Literal["job", "contact", "campaign", "eval", "none"]
    id: int | None = None


class Llm:
    def structured(self, *, group: Group, prompt: PromptSpec, subject: Subject, run_uid: str,
                   system_text: str, user: str, schema: type[T], twin_hashes: dict[str, str] | None = None,
                   pipeline_run_id: int | None = None, max_tokens: int = 16000) -> Traced[T]: ...

    def research(self, *, prompt: PromptSpec, subject: Subject, run_uid: str, user: str,
                 pipeline_run_id: int | None = None) -> Traced[ResearchResult]: ...


@dataclass(frozen=True)
class Traced(Generic[T]):
    value: T
    llm_call_id: int
```

- Both methods call `self._invoke(...)`, the **only** method that calls a provider. `_invoke`:
  1. resolves provider/model/effort from `settings[f"provider.{group}"]` etc.;
  2. refuses an unpriced model;
  3. checks the cap; if reached, writes a `status='cap_blocked'` row with zero tokens and raises `SpendCapReached`;
  4. calls the provider with up to 2 retries (backoff 2 s, 8 s) on `ProviderUnavailable` whose message carries 429/5xx/timeout; provider SDKs are constructed with `max_retries=0`;
  5. measures latency;
  6. writes the gzip payload `data/traces/YYYY/MM/DD/<call_uid>.json.gz` = `{"system": …, "user": …, "response": <parsed JSON or text>, "schema": "<schema class name>"}` (redacted);
  7. inserts the `llm_calls` row with every column (§3.4 migration 005);
  8. upserts `prompt_versions`;
  9. emits a `llm.call` log line.
  On every failure path it still writes the row (`status` = `error` | `refused` | `schema_error`) before raising.
- `run_uid`: `obs.trace.new_run_uid()` → `uuid4().hex`. Generation and screening store theirs on `pipeline_runs.run_uid`. Synchronous drafts (notes, answers, cover letters, contests) create one per user action.
- `twin_hashes`: the `opened` dict returned by `ground_truth_system()`.
