# 0004 — API-key billing and model tiers

**Status:** Accepted
**Date:** 2026-10-29

## Context
Screening runs on every captured job and must be cheap; generation runs only on jobs that pass and must be strong (brief §7.3–§7.4, Q6). Plan D4, D5.

## Decision
Use a pay-per-use Anthropic API key from `.env`. Default models: screening `claude-haiku-5-5` at effort `low`; research, kit, resume, fit edits, scoring and truthfulness audit `claude-opus-5-5` at effort `high`. Both are settings, not constants.

## Alternatives considered
- **One model for everything**: either too expensive for screening or too weak for generation.
- **Subscription or browser-based access**: not scriptable from a local service.

## Consequences
Per-call cost is recorded and a monthly spend cap is checked before every call; prices live in `rules/pricing.json`. Changing a model is a Settings change, not a code change.
