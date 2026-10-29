# AGENTS.md — instructions for coding agents

## 1. What this project is
A single-user, local-first browser extension that captures job postings into a seven-column board, screens each job against hard gates and a fit score, and generates a tailored, truthful one-page resume (kit, `.tex`, PDF, scorecard) for jobs that pass.
The user reviews, edits and downloads the resume and applies by hand. Nothing is ever submitted automatically.
Status: pre-implementation; stack and architecture are TBD (`docs/architecture/`).

## 2. Read before coding
1. `docs/product_brief.md` — what and why (source of truth for product behaviour).
2. `docs/STATUS.md` — current phase, pending decisions, blockers.
3. `docs/architecture/` — once it exists; until then, write no product code.
4. The spec for the area you touch in `docs/specs/`.
5. `docs/reference/resume-build-process.md` for anything in the resume pipeline.

## 3. Non-negotiable product rules
- **Human in the loop.** Never auto-submit or auto-fill an application.
- **Truthfulness.** Every generated claim, number, tool and date traces to a profile file opened in that run (`profile/Master_Resume.md`, `profile/Role_Variants/`). A Stage 0 failure voids the result regardless of score.
- **One source per rule.** Rules live in `rules/`; personal facts and values live in `profile/`. Code and prompts load them at run time. Never re-type rubric text, gate lists, thresholds or resume facts into code, prompts or tests.
- **Never lose a job silently.** Every failed step is visible on the card and retryable.
- **Removed ≠ Rejected.** `rejected_direct`, `rejected_after_screen`, `rejected_after_interview` are distinct values; the previous stage is stored at rejection and never overwritten.
- **Local-first and private.** No telemetry or analytics. Nothing leaves the machine except the LLM call needed for the work.
- **Respect sites.** Capture is user-initiated on the page being viewed. No bulk scraping.

## 4. Privacy rules for the repo
- No personal data in commits, fixtures, tests, logs, screenshots or examples: no resume content, employers, GPAs, visa or work-authorization details, contacts, salary history.
- `profile/` is gitignored; never `git add -f` anything in it, and never copy its contents elsewhere in the repo.
- Tests use obviously fake data (`Acme Robotics`, `Jane Testcase`, synthetic JDs) per `docs/testing/strategy.md`.
- Secrets come only from environment variables (`.env`, never committed; names in `.env.example`).

## 5. How to work
- Plan before any multi-file change; list the files you will touch and wait for approval.
- Small commits, one concern per commit.
- Change behaviour and its spec (or ADR) in the same commit.
- If a spec is ambiguous, ask. Do not invent behaviour.
- Record architecture-level decisions as ADRs in `docs/architecture/adr/`.

## 6. Definition of done for a change
- Tests added or updated per `docs/testing/strategy.md`.
- Affected spec or ADR updated.
- No personal data introduced (check diffs and fixtures).
- `docs/STATUS.md` updated if the project state changed.
- Lint / test / build commands: TBD — see `docs/architecture/`.

## 7. Do not
- Add a dependency without an ADR or an explicit line in the implementation plan.
- Modify, create or delete anything in the Twin folder (read-only archive).
- Commit `.env`, databases, `profile/` contents, generated PDFs/resumes/kits, or anything under `data/`.
- Scrape job sites in bulk.
- Change factual resume content while fixing LaTeX or fitting the page.

## 8. Where things are
| Path | Contents |
|---|---|
| `docs/product_brief.md` | Product brief (verbatim; edited only in planning) |
| `docs/STATUS.md` | Living handoff file |
| `docs/glossary.md` | Terms |
| `docs/architecture/` | Architecture and ADRs (pending) |
| `docs/plans/` | Implementation plans (pending) |
| `docs/specs/` | Behaviour specs per area, with FR numbers |
| `docs/reference/` | Resume build process, Twin import map and inventory |
| `docs/testing/strategy.md` | What to test and how; fake-data policy |
| `rules/` | Committed rule definitions (pending import) |
| `profile/` | Private, gitignored personal data |
