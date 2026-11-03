# 0008 — Whole-word seniority title gate

**Status:** Accepted; Senior / Sr. / Snr / Lead now go to review — see 0013
**Date:** 2026-10-29

## Context
The seniority gate runs in code before any model call. Substring matching would remove titles such as "Leadership Development Engineer". Plan D13.

## Decision
Match seniority terms as whole words (`rules/gates.json` `seniorityTitle.regex`). "Lead Engineer" and "Sr. Engineer" fail; "Leadership Development Engineer" passes. "Member of Technical Staff" is an exception phrase removed before matching.

## Alternatives considered
- **Substring match**: false failures on common words.
- **Let the model judge seniority**: costs a call per job and is less predictable.

## Consequences
Numbered levels above entry (e.g. III, L5) pass with the soft flag `level_above_entry`. Changing the term list is a JSON edit plus a test row.
