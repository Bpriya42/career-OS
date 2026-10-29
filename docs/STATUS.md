# STATUS

## Current phase
Pre-implementation: repo scaffolded; rules and profile not yet imported; architecture pending.

## Done
- Repo scaffold: docs, specs, agent config (2026-10-28).
- **Decided 2026-10-28 (brief Q2):** fit score ≥ 60 proceeds; 50–59 is the borderline review band (held in Queue, `needs review (borderline)`); < 50 → Removed. Both thresholds are settings.
- **Decided 2026-10-28:** rules become repo-owned (`rules/`, committed); personal data lives in gitignored `profile/`; Twin becomes a read-only archive used once for the import.

## In progress
- Nothing.

## Next up
1. One-time import from Twin into `rules/` and `profile/`, reviewed file by file (map: `docs/reference/twin-inventory.md`).
2. Refresh the stale graduation and work-authorization lines during the import.
3. Planning chat: architecture + implementation plan into `docs/architecture/` and `docs/plans/`.
4. Install `pdflatex` (not found on this machine) and compile the template to read its PAGE METRICS line.
5. Once the stack exists: path-scoped rules for `extension/`, `service/`, `shared/`; LICENSE review; CI config; package manifests and lockfiles.
6. Hooks to consider once the stack exists: format on save; run tests on stop; PreToolUse hook that hard-blocks shell writes to the Twin path (permission rules cannot cover every shell form).

## Decisions pending
1. Offer / Accepted / Withdrew: add an Offer column, or record as outcomes?
2. Google Sheet: one-time import, run in parallel, or leave alone?
3. JobRadar: future Queue feed and its contract (out of v1; data model must not block it).
4. Where generated artifacts live (now that Twin is an archive, likely the tracker's own store).
5. LLM billing: API key vs subscription headless mode.
6. Resume editing UX: LaTeX source, structured fields, or both.
7. Must-have capture sites for v1 (LinkedIn plus which ATSs).
8. Browser: Chrome only, or Edge/Firefox too.
9. Duplicate roles at one company: allow, warn, or link.
10. Lane classification needs "key signals", which FR-2 does not capture: add a field or derive from the JD?
11. Lane tie-break and substring false positives (see `docs/specs/lane-classification.md`).

## Blockers
- `pdflatex` not installed (blocks resume-build verification, not scaffolding).

## Last updated
2026-10-28 — Claude (repo scaffold session)
