# 0011 — Three-outcome gates with proof and override

**Status:** Accepted
**Date:** 2026-10-29

## Context
Gates must never auto-remove a job the user could take nor auto-spend on one they cannot (user, 2026-10-29). Plan D17–D20.

## Decision
Each gate has three outcomes: pass, fail, unclear. The model classifies the JD into a fixed category and quotes the line; `rules/gates.json` maps category to outcome. A fail needs a JD line that code finds in the JD, otherwise it becomes unclear; unclear holds the job for review with no spend. Gate failures can be overridden with **Generate anyway**. Sponsorship wording follows the D18 table. `salary_below_floor` is the only soft flag that holds a job; a stated start date earlier than `availableFrom` is an informational soft flag.

## Alternatives considered
- **Pass/fail only**: forces wrong removals or wasted spend on ambiguous JDs.
- **Model decides pass/fail**: strictness would live in prompts instead of a reviewable table.

## Consequences
Changing strictness is a JSON edit plus a test. A category missing from the table maps to unclear, never fail. The board needs a Needs-review state with Approve and Remove.
