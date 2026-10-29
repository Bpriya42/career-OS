# Spec: Screening and scoring

Covers: brief §7.3, FR-9, FR-18a. Rule content: `rules/hard-gates-and-soft-flags.md`, `rules/fit-score.md`, `rules/interview-likelihood.md`, personal values in `profile/thresholds.md` (originally `01_Profile/candidate_archetype.md` in Twin). This spec does not restate those tables.

## Purpose
Screen every Queue job automatically so unfit jobs are removed with a visible reason and fit jobs move on.

## Inputs
- Job fields and JD text (from `board-and-stages.md`).
- Gate, flag and fit rules from `rules/`; personal values from `profile/thresholds.md`.
- Settings: pass cutoff (default 60), review-band floor (default 50).
- Contacts on the job (for the Warm-path input of Interview Likelihood, FR-9).

## Behaviour
1. Screening starts automatically for every job entering Queue with status `awaiting screening`. The user never has to trigger it.
2. Steps run in order: hard gates → soft flags → evidence map → fit score → routing. A step never runs before the previous one completes.
3. **Hard gates:** all four are evaluated as pass/fail against the rule file. If any fails, the job moves to Removed with reason `GATE FAILED: <gate> — <exact JD line>`. No score is computed.
4. A gate is never softened because other signals are attractive.
5. **Soft flags** never block. Each raised flag is shown on the card.
6. **Fit score** is 0–100 with a per-criterion breakdown and a one-line justification per criterion. A score without a breakdown is invalid and is treated as a failed step.
7. The capability criterion is computed from the evidence map arithmetic in the rule file, not judged separately.
8. **Routing** (thresholds read from settings at run time):
   - score ≥ pass cutoff → application generation starts (see `application-generation.md`).
   - review-band floor ≤ score < pass cutoff → stays in Queue, status `needs review (borderline)`, score and breakdown shown. No generation and no generation spend.
   - score < review-band floor → Removed, reason `low score`, with score and breakdown.
9. A borderline card offers **Approve** and **Remove** (FR-18a). Approve runs generation exactly as for a pass. Remove moves it to Removed with reason `manual, borderline`.
10. **Warm path** for Interview Likelihood is derived from the job's contacts: the highest status among them maps to referral committed / replied / identified not contacted / nobody (values in `rules/interview-likelihood.md`).
11. Screening uses the cheap model tier from settings.
12. If any step errors (model failure, invalid output), the job stays in Queue with status `screening failed` and a retry action.

## States and transitions
`awaiting screening` → (gate fail) Removed · (error) `screening failed` → retry → `awaiting screening` · (score ≥ cutoff) `generating` · (band) `needs review (borderline)` → Approve → `generating` / Remove → Removed · (score < floor) Removed.

## Edge cases
- Thresholds changed after a job was scored: existing borderline cards keep their score; routing is re-evaluated only on re-screen.
- Pass cutoff set equal to the floor: the review band is empty; all jobs route directly.
- No JD text and dead URL: screening proceeds from available fields and says so; it never invents JD requirements.
- A gate line is ambiguous ("4+ years preferred"): it does not fail the experience gate (rule file defines hard minimum).

## Acceptance criteria (defaults: cutoff 60, floor 50)
- **Given** a title containing "Senior", **when** screened, **then** the job is in Removed with `GATE FAILED: seniority title — <title line>` and no fit score.
- **Given** fit score 49, **when** routed, **then** Removed with reason `low score` and the breakdown.
- **Given** fit score 50, **when** routed, **then** stays in Queue with `needs review (borderline)` and no generation starts.
- **Given** fit score 59, **when** routed, **then** stays in Queue with `needs review (borderline)`.
- **Given** fit score 60, **when** routed, **then** status becomes `generating`.
- **Given** a borderline card, **when** the user clicks Approve, **then** generation starts and history records the approval.
- **Given** a borderline card, **when** the user clicks Remove, **then** it is in Removed with reason `manual, borderline`.
- **Given** cutoff changed to 65, **when** a job scoring 62 is screened, **then** it is borderline.
- **Given** a contact with status `replied`, **when** likelihood is computed, **then** Warm path uses the replied value.

## Open questions
1. Revisit thresholds after the first ~50 screened jobs (brief Q2 note).
2. Lane classification needs "key signals", which FR-2 does not capture (see `lane-classification.md`).
