# 0010 — First networking move by company type

**Status:** Accepted
**Date:** 2026-10-29

## Context
The brief makes networking a non-goal, but the user wants each card to say what to do first. The source table is in the personal `Networking_Strategy.md`. Plan D16.

## Decision
Encode the company-type to first-move table, without personal details, in `rules/networking.json`. The kit step judges company type; the fresh/old split uses `verdict.freshPostingHours`. Both networking files are copied into `profile/networking/` for a later outreach phase; v1 drafts no messages.

## Alternatives considered
- **Draft outreach messages in v1**: out of scope for v1.
- **Read the personal file at run time**: mixes personal details into a rule.

## Consequences
The `other` rows extend the source table. A later outreach phase reads `profile/networking/`.
