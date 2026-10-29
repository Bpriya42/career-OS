# Twin inventory

Built from brief Appendix C plus a read-only inspection on 2026-10-28. Twin is never modified by an agent; any cleanup of Twin is a separate, user-approved task.

## Canonical (import these)

| Path (relative to Twin root) | Use |
|---|---|
| `01_Profile/candidate_archetype.md` | Gates, fit rubric, likelihood |
| `02_Resume_System/Master_Resume.md`, `Role_Variants/`, `Resume_Template.tex`, `Resume_Standards.md`, `Resume_Scoring_Rubric.md`, `Gold_Resumes/` | Resume machinery |
| `add_new_job.md` | Workflow and Definition of Done |
| `05_Dashboard/AppsScript_v2/Prompts.html` | Executable lane classification and prompt texts |
| `06_Networking/` | Networking rules (not imported for v1) |
| `03_Applications/{stem}/` | Examples of finished runs (not imported) |
| `README.md` | System map (not read in setup; see inconsistency 4) |

## Ignore

`JobRadar/`, `JobTracker/`, `ReadingPet/`, `Study Board/`, `booklet_build/`, `panw_debug_mock/`, `output/`, `outputs/`, `tmp/`, `.pnpm-store`, root `node_modules`, loose root scripts (`build_*.mjs`, `compile_remote_audit.mjs`, `remote_company_audit.mjs`), `remote_companies.md`, the `.docx` syllabus, `04_Prompts/`, `General_Resume/`.

## `03_Applications/` counts (2026-10-28, read-only)

| Measure | Count |
|---|---|
| Job folders | 151 |
| Non-folder entries at that level | 6 |
| Folders with leftover build junk (`.aux` / `.log` / `.out` / `_draft.pdf`) | 4 |
| Folders missing at least one of the four DoD files | 34 |
| Folders complete and junk-free | 113 |

## Known inconsistencies and risks

| # | Issue | Owner / next action |
|---|---|---|
| 1 | `candidate_archetype.md` is stale: graduation and work-authorization lines are written as future events. Gates depend on them. | Priya — decide (refresh during import) |
| 2 | `03_Applications/` does not all meet the DoD (counts above). Treat as examples only. | Priya — decide |
| 3 | Two systems of record: the Google Sheet + Apps Script dashboard is live. No agent writes to either. | Priya — decide (brief Q3) |
| 4 | Rules partly live in code: `Prompts.html` vs prose in `README.md` / `add_new_job.md` can drift. Resolved for the tracker by the import (one copy in `rules/`). | Priya — decide |
| 5 | `General_Resume/` has inconsistently named copies of base resumes. Not imported. | Priya — decide |
| 6 | Stage vocabulary differs: dashboard uses one `Closed` stage with reasons; the tracker uses Rejected (three outcomes) and Removed. | Priya — decide (brief Q1 for Accepted/Withdrew) |
| 7 | Twin is a git repo holding personal data. Nothing from it may enter commits, fixtures, logs or screenshots of this repo; personal files go only to gitignored `profile/`. | Priya — decide |
| 8 | Derived files (lane files, template) can drift from `Master_Resume.md`. The provenance rule (quote only from files opened in the run) is the guard. | Priya — decide |
| 9 | Dated rule amendments: the brief places 2026-08-02/05/10 in `Resume_Standards.md`; 08-02 and 08-05 are actually in `Resume_Scoring_Rubric.md`, 08-05 and 08-10 in Standards. Import both. | Priya — decide |
| 10 | A finished kit contains a "Delivery record" and a verbatim JD snapshot section that the brief's "exactly three steps plus a reference block" does not mention. | Priya — decide |
| 11 | `Prompts.html` names specific personal entries (an internship, projects, a paper); the brief genericises them ("oldest optional internship"). Specs use the generic form. | Priya — decide |
