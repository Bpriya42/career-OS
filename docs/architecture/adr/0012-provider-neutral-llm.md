# 0012 — Provider-neutral LLM interface

**Status:** Accepted
**Date:** 2026-10-29

## Context
The user wants to choose the model vendor per step (user, 2026-10-29). Plan D21.

## Decision
Define a provider-neutral `LlmProvider` interface with two implementations: Anthropic (default) and OpenAI. Provider and model are chosen per step (screening, generation) in Settings. Both keys live in `.env`.

## Alternatives considered
- **Anthropic only**: no way to compare or switch vendors.
- **A third-party multi-provider library**: another dependency and abstraction to trust.

## Consequences
Only `llm/providers/*` import a vendor SDK (enforced by `tests/test_layering.py`). Every selected model needs prices in `rules/pricing.json`; the client refuses to run an unpriced model. Switching to OpenAI sends the same data to OpenAI instead of Anthropic.
