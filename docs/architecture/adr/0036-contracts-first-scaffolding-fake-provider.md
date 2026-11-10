# 0036 — Contracts-first scaffolding; fake provider

**Status:** Accepted
**Date:** 2026-11-05

> Text from `docs/plans/product_technical_plan.md` §2.6.

- The first wave of every phase has one **contracts** work package that merges before feature branches. It creates that phase's migrations, every new router file with stub endpoints returning `501 {"detail": "not implemented yet", "code": "not_implemented"}` already mounted in `app.py`, the Pydantic contract models, the shared TypeScript types, the route table entries and nav items, and placeholder pages. Feature branches only fill in files they own; none edits `app.py`, `api/__init__.py`, `shared/routes.ts`, `web/src/nav.ts`, `shared/types/index.ts` or `db/migrations/`.
- `llm/providers/fake_provider.py`: selected by `provider = "fake"`, allowed only when the environment has `CAREER_OS_ALLOW_FAKE=1` (validation rejects it otherwise). It returns schema-valid canned outputs from `service/tests/fixtures/fake_llm/<schema>.json`, reports fixed token counts (input 1000, output 200), and is priced in `rules/pricing.json` as `"fake": {"input": 0, "output": 0, "cacheRead": 0, "cacheWrite5m": 0}`. Playwright and the observability smoke run use it.
