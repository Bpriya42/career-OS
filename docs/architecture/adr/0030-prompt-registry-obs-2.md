# 0030 — Prompt registry (OBS-2)

**Status:** Accepted
**Date:** 2026-11-05

> Text from `docs/plans/product_technical_plan.md` §2.6.

**Decision.**
- `obs/prompts.py`:

```python
@dataclass(frozen=True)
class PromptSpec:
    id: str                      # "resume"
    version: str                 # "12"; bump on any change to the module source
    module: str                  # "career_os.prompts.resume"
    includes: tuple[str, ...] = ()   # other prompt modules whose text is embedded, e.g. ("career_os.prompts.preamble",)
    source: str | None = None    # ADAPT origin, e.g. "career-ops modes/contacto.md @35b7c53"

    @property
    def hash(self) -> str:       # sha256 over LF-normalised source of module + includes, first 16 hex
        ...
```

- Every module in `prompts/` defines `PROMPT = PromptSpec(...)`. Modules with more than one prompt define one spec each (`PROMPT_MATCH`, `PROMPT_REWRITE`).
- `service/src/career_os/prompts/registry.lock.json`:

```json
{ "resume": { "version": "1", "hash": "9c1f…" }, "screening": { "version": "1", "hash": "…" } }
```

- `tests/prompts/test_registry.py` fails when: a spec's hash ≠ the lock hash and its version == the lock version ("bump PROMPT_VERSION in <module>"); a version changed but the lock wasn't updated ("run `uv run career-os-prompts lock`"); two specs share an id; a `prompts/*.py` module has no spec.
- `career-os-prompts lock` (new console script) rewrites lock entries **only** for ids whose version differs from the lock; it refuses when a hash changed without a version bump.
