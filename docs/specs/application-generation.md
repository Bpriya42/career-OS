# Spec: Application generation and review

Covers: brief §7.4, §7.5, FR-10–FR-15. Build process detail: `resume-build.md` and `docs/reference/resume-build-process.md`.

## Purpose
For every job that passes screening (or is approved from the review band), produce the four Definition-of-Done artifacts and promote the card to To Apply only when the resume is truthful and scores at or above the threshold.

## Inputs
- The screened job (fields, JD, gates, evidence map, fit score).
- Profile files from `PROFILE_DIR`; rule files from `rules/`.
- Settings: resume-score threshold (default 85), generation model tier, monthly spend cap.

## Behaviour
1. Generation produces exactly four artifacts: application kit, resume source (`.tex`), one-page resume PDF, resume scorecard.
2. Every claim, number, tool and date in the kit and resume traces to a profile file opened in that run. Stage 0 truthfulness runs before scoring; a FAIL voids the resume regardless of score.
3. The card moves to To Apply only when Stage 0 = PASS and scorecard total ≥ threshold.
4. One automatic fix attempt is allowed (weak XYZ/verbs, or lowest criterion when below threshold). If the total is still below threshold, the card stays out of To Apply, flagged for the user, with the scorecard visible.
5. Interview Likelihood band and verdict are shown on the card. A `Skip` verdict is advice; it never blocks.
6. Build junk is not kept; prior artifact versions are kept for comparison.
7. Generation uses the strong model tier. If the monthly spend cap is reached, generation stops, the card shows a cap-reached status, and nothing is silently skipped.
8. Any failing step sets `generation failed — retry`; the job stays visible.
9. **Detail view (FR-10, FR-11):** job info, JD, fit score + breakdown, flags, likelihood + verdict, keyword map, kit, contacts, notes, stage history, and a PDF preview of the resume.
10. **Manual edit (FR-12):** the user can edit the resume; the preview updates to reflect the edit.
11. **Re-check (FR-14):** after an edit, Stage 0 and the rubric re-run and the scorecard refreshes; the card shows whether the edit dropped below threshold or broke truthfulness.
12. **Download (FR-13):** the user can download the current PDF.
13. **Regenerate (FR-15):** whole resume or a single section. If manual edits exist in the affected scope, regenerate asks for confirmation before overwriting them.
14. Nothing is submitted to any employer.

## States and transitions
`generating` → (PASS, ≥ threshold) `ready` + To Apply · (below threshold after fix) `needs review` in Queue with scorecard · (Stage 0 FAIL after fix) `needs review` with failing claims listed · (error) `generation failed — retry` · (cap) spend-cap status.

## Edge cases
- JD asks for something the profile cannot prove: the gap is reported as Missing; it is never filled in.
- A manual edit introduces an untraceable claim: re-check reports Stage 0 FAIL; the card shows it; the user decides.
- Regenerate a section with no manual edits: no confirmation needed.

## Acceptance criteria
- **Given** a passing job, **when** generation succeeds with Stage 0 PASS and total 88, **then** the card is in To Apply with four artifacts.
- **Given** total 82 after the one auto-fix, **when** generation ends, **then** the card is not in To Apply and is flagged with the scorecard.
- **Given** a resume with a claim absent from the profile, **when** audited, **then** Stage 0 FAIL and the card is not promoted.
- **Given** a manually edited resume, **when** the user regenerates the whole resume, **then** a confirmation is required before edits are overwritten.
- **Given** an edit that drops the total to 80, **when** re-checked, **then** the scorecard shows 80 and the card shows below-threshold.
- **Given** the spend cap is reached, **when** a new job passes screening, **then** generation does not start and the card says why.

## Open questions
1. Where generated artifacts live (brief Q5; Twin is now an archive).
2. Resume editing UX: LaTeX source, structured fields, or both (brief Q7).
3. LLM billing mode (brief Q6).
4. Where a below-threshold card sits (Queue vs To Apply with a flag): this spec assumes Queue.
