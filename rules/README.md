# rules/ — committed rule definitions

Single source of truth for the rules the tracker applies. These files contain no personal facts; personal values (salary floor, work-authorization facts) are referenced by name and resolved from `profile/thresholds.md`.

Pending: populated by the one-time import from Twin (see `docs/STATUS.md`). Planned files:

| File | Imported from (Twin) |
|---|---|
| `hard-gates-and-soft-flags.md` | `01_Profile/candidate_archetype.md` Stage 1 |
| `fit-score.md` | `candidate_archetype.md` Stages 2–3 |
| `interview-likelihood.md` | `candidate_archetype.md` Stage 4 |
| `resume-standards.md` | `02_Resume_System/Resume_Standards.md` |
| `resume-scoring-rubric.md` | `02_Resume_System/Resume_Scoring_Rubric.md` |
| `lane-classification.md` | `05_Dashboard/AppsScript_v2/Prompts.html` (`getRoleType`); weights also in `docs/specs/lane-classification.md` |

Code must load these files, not re-type their contents.
