# Spec: Rejection outcomes and funnel reporting

Covers: brief §6.2, FR-17, FR-19, FR-20.

## Purpose
Record where in the funnel each application died, and report conversion so the user can see it without a spreadsheet.

## Inputs
- Column moves and stage history (`board-and-stages.md`).
- Removal reasons.
- Job fields: captured date, source, lane, company.

## Behaviour
1. Moving a card to Rejected sets a rejection outcome derived from its previous column:
   - Applied → `rejected_direct` (no screen granted, including no response)
   - Screening → `rejected_after_screen`
   - Interview → `rejected_after_interview`
2. The outcome is set automatically (FR-17). The user may add notes; the user is shown the derived outcome before confirming.
3. The previous stage is stored on the card at the moment of rejection and never overwritten.
4. Moving a Rejected card back (mistake/reopen) keeps the rejection entry in history. If it is rejected again later, a new rejection entry is recorded from the then-previous column.
5. Only Applied, Screening and Interview can move to Rejected. Pre-application columns go to Removed instead.
6. Legacy closing reasons map as: Rejected — no response → `rejected_direct`; Rejected after screen → `rejected_after_screen`; Rejected after interview → `rejected_after_interview`. Accepted, Closed — business needs and Withdrew are open question 1.
7. **Funnel view (FR-19):** counts and conversion between Queue → To Apply → Applied → Screening → Interview; the three rejection outcomes as separate counts; Removed split by reason (gate fail, low score, manual incl. borderline).
8. Funnel counts come from stage history (a job that reached Interview counts in Applied and Screening even if it skipped a column move — see open question 2).
9. **Filters (FR-20):** date range, source, lane, company. All counts respect all active filters.

## States and transitions
Applied / Screening / Interview → Rejected (outcome set) → (reopen) previous column, history preserved.

## Edge cases
- Card moved Applied → Interview directly, then rejected: outcome is `rejected_after_interview`.
- Card rejected, reopened to Screening, then rejected again: two rejection entries; current outcome `rejected_after_screen`.
- Borderline jobs still in Queue count in Queue only.

## Acceptance criteria
- **Given** a card in Applied, **when** moved to Rejected, **then** outcome = `rejected_direct` and previous stage = Applied.
- **Given** a card in Screening, **when** moved to Rejected, **then** outcome = `rejected_after_screen`.
- **Given** a card in Interview, **when** moved to Rejected, **then** outcome = `rejected_after_interview`.
- **Given** a rejected card, **when** reopened to its previous column, **then** history still shows the rejection with its timestamp.
- **Given** 10 applied, 4 screened, 1 interviewed, **when** the funnel is viewed, **then** Applied → Screening shows 40% and Screening → Interview 25%.
- **Given** a source filter = LinkedIn, **when** the funnel is viewed, **then** only LinkedIn-sourced jobs are counted.

## Open questions
1. Offer / Accepted / Withdrew / Closed — business needs: no column yet (brief Q1).
2. Should skipped stages count as reached in the funnel (assumed yes in 8)?
3. When does an Applied card with no response become `rejected_direct` (manual only, or after N days)?
