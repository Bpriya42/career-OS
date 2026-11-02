# 0006 — Raw LaTeX resume editing in v1

**Status:** Accepted
**Date:** 2026-10-29

## Context
The user must be able to fix a generated resume before applying (FR-12, FR-14, Q7). Plan D8.

## Decision
v1 edits the LaTeX source in a plain monospace textarea with **Recompile & re-score**. Structured bullet editing is deferred.

## Alternatives considered
- **Structured bullet editor**: needs a LaTeX-to-structure round trip; too much for v1.
- **Edit the PDF**: loses the source of truth.

## Consequences
Manual edits are compiled, statically checked, truth-checked against ground truth and re-scored. A manual edit is never overwritten without confirmation.
