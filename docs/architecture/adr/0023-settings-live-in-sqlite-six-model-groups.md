# 0023 — Settings live in SQLite; six model groups

**Status:** Accepted
**Date:** 2026-11-05

> Text from `docs/plans/product_technical_plan.md` §2.6.

**Decision.**
- Everything editable in the app is a row in `settings` (key → string). §3.6 is the full catalogue with defaults and validation. `profile/settings.json` keeps candidate facts only; it gains a `contact` block for APP-1 (§4.15).
- Model selection moves from 2 steps to **6 groups**: `screening`, `research`, `kit`, `resume`, `audit`, `outreach`. Mapping of call sites:

| Prompt / call | Group |
|---|---|
| `screening` | screening |
| `research` (web search) | research |
| `kit` | kit |
| `resume`, `fit_edit`, `regenerate`, `fix` | resume |
| `audit`, `consistency_check`, `truth_fix`, `scoring` | audit |
| outreach notes, follow-up emails, answers, cover letter, contest match/rewrite, reply (none: code) | outreach |

- Migration 006 copies existing values (§3.4). Fresh-install defaults: Haiku 5.5 for screening, research, kit, outreach; Opus 5.5 for resume and audit; cap $15.
