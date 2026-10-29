# Spec: Board and stages

Covers: brief §6.1, §6.3, FR-1–FR-8, FR-16, FR-18.

## Purpose
Hold every captured job on a seven-column board, track how it moves, and never lose it.

## Inputs
- Captured job fields (FR-2): title, company, location, work mode, URL, JD text, salary range, posted date/time; plus source (FR-6) and captured date/time.
- Manual edits to any field (FR-3); manual add with no page (FR-4).
- Contacts per job (FR-7, FR-8).
- User moves (drag or button) and system moves (screening/generation results).

## Behaviour
1. The board has exactly seven columns in this order: Queue, To Apply, Applied, Screening, Interview, Rejected, Removed.
2. Every newly added job (captured or manual) lands in Queue.
3. One user action on a supported job page saves the job to Queue (FR-1). Capture is user-initiated only.
4. Every field is editable, whether the page provided it or not (FR-3).
5. Adding a job with the same URL, or the same company + title + location, as an existing job warns and does not create a second card unless the user confirms (FR-5).
6. Source is recorded as LinkedIn, ATS (with the ATS name) or manual (FR-6).
7. A job can have zero or more contacts with name, title/role, company, profile URL, notes and status (`not contacted` / `messaged` / `replied` / `referral committed`); contacts show on the card (FR-7, FR-8).
8. Every column change appends a stage-history entry (from, to, timestamp, actor = user | system); entries are never edited or deleted (FR-16).
9. Each job carries a processing status independent of its column: `awaiting screening`, `needs review (borderline)`, `screening failed`, `generating`, `generation failed — retry`, `ready`.
10. A failed step sets a visible failure status with a retry action. A job is never deleted or hidden because a step failed.
11. Removed records a removal reason: `gate fail` (with gate and JD line), `low score`, `manual, borderline`, or `manual` (with optional note).
12. Moving a job out of Removed restores it (re-screen, or send to To Apply anyway) and keeps the original removal reason in history (FR-18).
13. Moving to Rejected is covered by `rejection-outcomes-and-reporting.md`.

## States and transitions
| From → To | Who | Notes |
|---|---|---|
| (new) → Queue | user | Capture or manual add |
| Queue → To Apply | system | Screening passed (or borderline approved) and generation succeeded with truthful resume ≥ threshold |
| Queue → Removed | system / user | Gate fail, score below floor, borderline Remove, manual |
| To Apply → Applied | user | |
| Applied → Screening → Interview | user | Skipping forward (Applied → Interview) is allowed |
| Applied / Screening / Interview → Rejected | user | Outcome derived from previous column |
| Any pre-application column → Removed | user | Manual drop (stale, duplicate, withdrew before applying) |
| Removed → Queue / To Apply | user | Restore; history kept |
| Rejected → previous column | user | Reopen; history kept |

Moves not in the table (e.g. Queue → Applied without To Apply) are open question 4.

## Edge cases
- Page provides no posted date: field is empty and editable, not guessed.
- JD text missing: job is saved; screening reports it cannot run until a JD or URL is available.
- Same company, several similar roles: warn only on the duplicate rule in 5 (open question 3).

## Acceptance criteria
- **Given** a LinkedIn job page, **when** the user triggers capture, **then** a card appears in Queue with the FR-2 fields filled where present and source = LinkedIn.
- **Given** an existing card with URL U, **when** a job with URL U is added, **then** a duplicate warning appears and no second card exists.
- **Given** a card in To Apply, **when** the user moves it to Applied, **then** history gains an entry To Apply → Applied with a timestamp and actor = user.
- **Given** a card in Removed with reason `low score`, **when** the user restores it to Queue, **then** it is re-screened and history still shows the `low score` removal.
- **Given** generation fails, **when** the board is viewed, **then** the card is visible with `generation failed — retry` and a retry action.

## Open questions
1. Offer / Accepted / Withdrew: no Offer column (brief Q1).
2. Which job sites are must-have for v1 capture (brief Q8); which browsers (brief Q9).
3. Duplicate roles at the same company: allow, warn, or link (brief Q10).
4. Are manual moves outside the transition table allowed (e.g. Queue → Applied for a job applied to elsewhere)?
