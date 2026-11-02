# 0007 — Closed outcomes instead of extra columns

**Status:** Accepted
**Date:** 2026-10-29

## Context
Accepted, withdrew and closed-for-business-needs are real outcomes but rare (brief §6.1, Q1). The board already has seven columns. Plan D9.

## Decision
Add no column. A card in Applied, Screening or Interview can be **Closed** with outcome `accepted`, `withdrew` or `closed_business_needs`. Closed cards leave the active columns and appear in an Archive drawer and in the funnel. Rejected stays a column.

## Alternatives considered
- **One column per outcome**: clutters the board with rarely used columns.

## Consequences
The funnel reports Closed outcomes alongside rejection outcomes. `domain/board.py` owns which columns can be closed.
