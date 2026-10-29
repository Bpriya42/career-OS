# Glossary

Paths marked *(Twin)* are the original source; after the import the repo copy in `rules/` or `profile/` is canonical.

| Term | Definition |
|---|---|
| **Queue** | Column where every captured job lands; also holds borderline (50–59) jobs awaiting a decision. |
| **To Apply** | Column for jobs that passed screening and have a truthful resume scoring ≥ 85. |
| **Applied** | Column for jobs the user has submitted by hand. Moved manually. |
| **Screening** | Column for the recruiter / phone-screen stage. Moved manually. |
| **Interview** | Column for technical / onsite / later rounds. Moved manually. |
| **Rejected** | Column for applications the employer declined (or ghosted); records a rejection outcome. |
| **Removed** | Column for jobs that never became applications: gate fail, low score, borderline removal, manual drop. Not the same as Rejected. |
| **Hard gate** | Pass/fail check before scoring (location, seniority title, years required, work authorization). Any failure → Removed with the exact JD line. Source: `rules/hard-gates-and-soft-flags.md` *(Twin: `01_Profile/candidate_archetype.md` Stage 1)*. |
| **Soft flag** | Non-blocking warning shown on the card (e.g. low salary, stale posting). Same source as hard gates. |
| **Fit score** | 0–100 score from six weighted criteria with a per-criterion breakdown. Source: `rules/fit-score.md` *(Twin: archetype Stage 3)*. |
| **Evidence map** | Table labelling every JD must-have with a verbatim proving bullet. Feeds the fit score and keyword map. *(Twin: archetype Stage 2)* |
| **Direct / Transferable / Unknown / Missing** | Evidence labels: done exactly / adjacent with named gap / cannot judge / cannot honestly claim. |
| **Interview Likelihood** | 0–100 estimate of a callback from five inputs, banded High / Medium / Low / Long-shot. *(Twin: archetype Stage 4)* |
| **Verdict** | `Apply now` / `Apply after resume fix` / `Apply only with referral` / `Skip`. Advice, not a lock. |
| **ATS keyword map** | 15–25 verbatim must-have JD keywords marked COVERED or MISSING, with match % and phrasing swaps. See `docs/reference/resume-build-process.md` A.4. |
| **Application kit** | Markdown deliverable: company research, gates, evidence map, fit, likelihood, keyword map, reference block. |
| **Definition of Done (artifacts)** | Exactly four deliverables per job: application kit, resume `.tex`, one-page resume PDF, resume scorecard; build junk deleted. |
| **Scorecard** | Resume rubric result in its fixed format; TOTAL ≥ 85 to send. Source: `rules/resume-scoring-rubric.md` *(Twin: `02_Resume_System/Resume_Scoring_Rubric.md`)*. |
| **Truthfulness (Stage 0)** | Pass/fail check that every claim traces to a profile file opened in the run. A FAIL voids the resume regardless of score. |
| **Lane** | One of seven role categories, each with its own bullet bank (`profile/Role_Variants/`). Classified deterministically; see `docs/specs/lane-classification.md`. |
| **Twin** | The user's legacy Career OS folder. Read-only archive; used once for the import. |
| **Profile** | `profile/`: private, gitignored personal data the tracker reads at run time. |
| **rejected_direct** | Rejected from Applied: no screen was ever granted (including no response). |
| **rejected_after_screen** | Rejected from Screening: got a screen, then declined. |
| **rejected_after_interview** | Rejected from Interview: reached interviews, then declined. |
