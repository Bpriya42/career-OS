# 0013 — Senior and Lead titles go to review

**Status:** Accepted (supersedes the Senior / Sr. / Snr / Lead part of 0008)
**Date:** 2026-11-03

## Context
The seniority gate removed any title containing Senior or Lead before the responsibilities were read. Some of those roles fit an early-career profile on substance, and the scoring proposal (Twin `01_Profile/Scoring_System_Change_Proposal_20261103.md`) asks for scope review instead of title-only removal. Staff, Principal and management titles are almost always out of scope.

## Decision
`rules/gates.json` splits the title terms in two. `failRegex` (staff, principal, manager, director, head of, vp) still removes in code. `reviewRegex` (senior, sr., snr, lead) gives the gate an **unclear** outcome in code: the job goes to Needs review with no model call and no spend. **Approve and screen** sets `title_review_approved`, and the next screening passes the title gate (note "approved by user"), adds the `senior_title` soft flag and tells the model to judge scope from the responsibilities. Whole-word matching and the Member of Technical Staff exception are unchanged.

## Alternatives considered
- **Screen senior titles normally**: costs a model call for every senior posting, most of which are out of scope.
- **Keep removing them**: hides roles whose responsibilities fit.

## Consequences
A senior title costs nothing until the user approves it. Approving routes back to screening rather than generation because the job has no capability score yet. Sponsorship gates are unchanged (user decision, 2026-11-03).
