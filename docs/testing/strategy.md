# Testing strategy

Stack and test runner: TBD — see `docs/architecture/`. This file states what must be tested and how, independent of tooling.

## Must be tested
- **Hard gates:** each of the four gates fails on a synthetic JD line and the reason quotes that exact line.
- **Score routing:** boundaries 49 / 50 / 59 / 60 with default and changed thresholds.
- **Stage transitions:** allowed and disallowed moves; every move records a timestamp.
- **Rejection-outcome derivation:** from Applied / Screening / Interview; history preserved on reopen.
- **Truthfulness gate:** an untraceable claim fails closed; a resume that fails never reaches To Apply.
- **Duplicate detection:** same URL; same company + title + location.
- **Lane classification:** the decision table in `docs/specs/lane-classification.md`, including ties and the Agentic default.
- **Page metrics:** parsing the PAGE METRICS line; overflow / fill% / whitespace arithmetic.
- **Never lose a job:** each failing step leaves a visible, retryable status.

## Fake-data policy
- No personal data anywhere in tests, fixtures, snapshots or logs.
- Synthetic companies (`Acme Robotics`, `Globex AI`), people (`Jane Testcase`), and JDs written for the test.
- A synthetic ground-truth set (a fake master resume and lane files for a fictional candidate) lives with the tests and is the only profile tests may read. Tests never read `profile/` or Twin.

## LLM calls
- No live LLM calls in CI. Use recorded fixtures or stubs keyed by step.
- Model outputs are checked by deterministic validators (e.g. every quoted proving bullet exists verbatim in the synthetic ground truth).
- Recorded fixtures are reviewed for personal data before commit.

## Golden cases
| # | Given | Expect |
|---|---|---|
| 1 | Title "Senior ML Engineer" | `GATE FAILED: seniority title — <line>` → Removed, no score computed |
| 2 | JD requires US citizenship | Work-authorization gate fails → Removed |
| 3 | Fit score 55 | Stays in Queue, `needs review (borderline)`, no generation |
| 4 | Fit score 49 | Removed with score and breakdown |
| 5 | Fit score 60 | Generation starts |
| 6 | Borderline card, user clicks Remove | Removed, reason "manual, borderline" |
| 7 | Card rejected from Screening | `rejected_after_screen`, previous stage stored |
| 8 | Applied card, no response, moved to Rejected | `rejected_direct` |
| 9 | Resume scorecard 84 after one auto-fix | Card not promoted; flagged for review |
| 10 | Resume claim not in ground truth | Stage 0 FAIL; resume void regardless of score |
| 11 | Same URL captured twice | Duplicate warning; no second card |
| 12 | Generation step errors | Card shows `generation failed — retry`; job still visible |
