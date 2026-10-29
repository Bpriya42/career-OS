# career-OS — Job Application Tracker

A browser extension that captures job postings into a kanban board, auto-screens each one against my fit rules, auto-builds a tailored, truthful, one-page resume for the ones that pass, and lets me review, edit and download the final PDF before I apply by hand.

**Status:** pre-implementation. Architecture and stack are not chosen yet (see `docs/architecture/`).

- Product brief: [docs/product_brief.md](docs/product_brief.md)
- Where things stand: [docs/STATUS.md](docs/STATUS.md)
- Agent instructions: [AGENTS.md](AGENTS.md)

## Personal data

My profile (resume facts, lane bullet banks, gold resumes, personal thresholds) lives in `profile/`, which is gitignored except for its README. It exists only on this machine. Rules that contain no personal facts live in `rules/` and are committed. The Twin folder is a read-only archive used once for the import.

## Working with coding agents

- **Start a session:** run `/project-status`, then read `docs/STATUS.md` and the spec for the area you are touching (`docs/specs/`).
- **Before multi-file changes:** `/plan-task <task>` and wait for approval.
- **End a session:** `/handoff` to update `docs/STATUS.md` and list uncommitted work.

## Setup and run

TBD — see `docs/architecture/`.
