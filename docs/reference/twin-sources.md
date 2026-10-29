# Twin sources — import map

Twin (`TWIN_ROOT`) is the user's legacy Career OS folder. **Decision 2026-10-28:** the tracker does not read Twin at run time. Each source below is imported once into `rules/` (committed, no personal facts) or `profile/` (gitignored, personal). After the import, the repo copy is canonical and Twin is a read-only archive.

| Concern | Twin path (relative to Twin root) | Canonical for | Destination after import | Tracker use |
|---|---|---|---|---|
| Facts about my history | `02_Resume_System/Master_Resume.md` | Verified fact bank | `profile/Master_Resume.md` | Read at run time |
| Bullets per lane | `02_Resume_System/Role_Variants/Role_1..7*.md` | Lane bullet banks | `profile/Role_Variants/` | Read at run time |
| Resume layout | `02_Resume_System/Resume_Template.tex` | Formatting only, never content | `profile/Resume_Template.tex` | Read at run time |
| Proven resumes | `02_Resume_System/Gold_Resumes/` | Calibration (Pass C) | `profile/Gold_Resumes/` | Read at run time |
| How to write bullets | `02_Resume_System/Resume_Standards.md` | Writing, ATS, layout rules | `rules/resume-standards.md` | Read at run time |
| Resume send gate | `02_Resume_System/Resume_Scoring_Rubric.md` | Stage 0 + 100-point rubric | `rules/resume-scoring-rubric.md` | Read at run time |
| Gates, fit, likelihood | `01_Profile/candidate_archetype.md` | Stages 1–4 | `rules/` (structure) + `profile/thresholds.md` (personal values) | Read at run time |
| Lane classification + prompt glue | `05_Dashboard/AppsScript_v2/Prompts.html` | `getRoleType` weights; prompt texts | `docs/specs/lane-classification.md`, `rules/lane-classification.md` | Specs only (prompt texts are not copied; they reference names that are personal) |
| Add-a-job workflow & DoD | `add_new_job.md` | Workflow, four deliverables | `docs/reference/resume-build-process.md`, `docs/specs/` | Referenced in docs only |
| Networking | `06_Networking/` | Outreach strategy | Not imported (out of v1 scope) | None |
| Finished runs | `03_Applications/{stem}/` | Examples of output | Not imported (counts in `twin-inventory.md`) | None |

## Configuring paths
- `PROFILE_DIR` (default `./profile`) is the only path the tracker reads personal data from.
- `TWIN_ROOT` is used only by the import step.
- Paths are Windows paths (e.g. `C:\Users\...\Twin`); code must accept both `\` and `/` separators, spaces in folder names, and OneDrive-synced folders (files may be cloud-only placeholders until opened).
