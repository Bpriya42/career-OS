# 0014 — Capability range scoring, preferences kept apart

**Status:** Accepted (supersedes the fit arithmetic in plan §7.5 and the score cutoffs in §7.7)
**Date:** 2026-11-03

## Context
The v1 fit score mixed capability (30 points) with title, salary, location and AI branding (about 40 points). It counted Unknown and unverified evidence as zero, capped capability whenever any must-have was Missing, and trusted the model's list of must-haves. Good generic software roles fell under the cutoff and were removed unseen. Source: Twin `01_Profile/Scoring_System_Change_Proposal_20261103.md`, discussed with the user 2026-11-03.

## Decision
Screening scores **Capability /100**: weighted requirement evidence (50), central responsibilities (30), scope and independence (20).
- Every requirement must quote a JD line that code finds in the JD, or it is dropped. Requirements are deduplicated.
- Core requirements weigh 3 and supporting ones 1. Preferred requirements are recorded as strengths and never scored as gaps.
- Direct evidence earns 1.0, Transferable 0.7 (only with a named bridge), Missing 0.
- Unknown evidence, and any Direct or Transferable claim whose quote is not found in the fact files (**Unverified**), widen a range instead of scoring zero. There is no Missing cap.
- Routing uses the range: low ≥ 75 generates, high < 55 removes, anything in between or crossing a cutoff goes to review. Unsupported central work never auto-generates. No checkable requirement means review, never removal.
- Work lane, title, location, salary, sponsorship and AI depth are rated preferences (Preferred / Acceptable / Unknown / Outside preference). They are stored and shown, and never move a job between outcomes.
- Bucket definitions are rendered into the prompt from `rules/scoring.json`, and tests check that the schema, the rules and the prompt agree.
- Each stored score carries `policyVersion` and `rulesVersion`.

## Alternatives considered
- **Reweight the v1 score**: keeps preferences able to remove capable jobs.
- **Count Unknown as half credit**: hides uncertainty behind a single number.

## Consequences
Old rows keep their v1 breakdown and render as history. Migration 002 moves untouched cutoffs from 60/50 to 75/55. The weights (3/1, 0.7) and cutoffs are starting policy, not calibrated values; validating them against outcomes is a separate step.
