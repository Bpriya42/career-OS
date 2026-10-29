# Spec: Resume build

Covers: brief Appendix A.2–A.9 (full text: `docs/reference/resume-build-process.md`, which wins on any wording difference). Rule content: `rules/resume-standards.md`, `rules/resume-scoring-rubric.md`.

## Purpose
Turn a screened job plus the profile into a truthful, tailored, exactly-one-page resume and its scorecard, reproducing today's process.

## Inputs
- Job fields and JD text; the application kit (keyword map, soft-ask table, proof links) if it exists.
- Lane result (`lane-classification.md`): 1 or 2 bullet bank files.
- Profile: `Master_Resume.md` (supplementary), lane file(s) (primary), `Gold_Resumes/` (calibration), `Resume_Template.tex` (formatting only).
- Rules: resume standards, scoring rubric.
- Settings: resume-score threshold (default 85), path to `pdflatex`.

## Behaviour
**Run structure**
1. Phases run in order without asking: 1 kit → 2 resume → 3 compile. Phase 4 (cover letter / questions) runs only on request.
2. If Phase 1 reports `GATE FAILED`, the run stops; no resume is written.
3. Each ground-truth file is read once per run and reused. Only files opened in this run may be quoted.

**Phase 2 — tailoring**
4. Pass A: select best-fit bullets from the lane file(s); rewrite wording to carry exact JD phrasing where truthful. Claims and numbers are unchanged. A keyword is never added to a bullet that does not demonstrate it. A before/after table (original | rewritten | keywords injected) is produced for every changed bullet.
5. Pass B: sweep the master resume for anything the lane file lacks that raises coverage or lands harder; state what each candidate adds and whether it earns its space. Every Transferable/soft ask from the kit gets its closest honest proof surfaced; the kit gap note becomes `Transferable-surfaced`.
6. Pass C: compare against gold resumes on quantification density, outcome chaining, and theme-first ordering; adjust.
7. Pass tables are shown to the user and not saved as files.

**Assemble**
8. Formatting is copied from the template exactly (margins, fonts, section style, PAGE METRICS line). No content is taken from the template.
9. Section order follows the lane (see `lane-classification.md`).
10. The top third of the page answers the JD's single biggest must-have.
11. Project and publication titles link to proof links from the kit.
12. Skills lines are categorised, lead with JD-emphasised categories, prune ignored terms; format depends on company type (per resume standards).
13. The oldest optional internship entry is included only if the page has room.
14. No em-dashes in prose; en-dashes in ranges are fine. Every rule in resume standards applies.

**Score gate**
15. Stage 0 truthfulness runs first; on FAIL, fix and re-run before scoring.
16. Score with the rubric's exact output format.
17. Total below threshold → fix the lowest criterion, re-score, show before and after scorecards.
18. Even at or above threshold: if Impact/XYZ < 14 or Verb quality < 9, auto-fix once and re-score, unless the fix would require inventing facts.
19. List honest Missing must-haves and Transferable soft gaps (surfaced vs unsourced). Save the scorecard; Phase 2 is incomplete without it.

**Phase 3 — compile and fit**
20. Compile from the file's directory (twice if references need it). On error, fix only LaTeX syntax, never content.
21. A PDF existing is not success: the log must contain no `Undefined control sequence` and no `! LaTeX Error`.
22. After each compile, read PAGE METRICS from the log and compute:
    - `overflow = pagetotal > pagegoal` (even if the PDF reports 1 page)
    - `fill% = min(pagetotal, pagegoal) / pagegoal`
    - `bottom whitespace (in) = max(0, pagegoal − pagetotal) / 72`
23. Save a draft (`*_draft.pdf`) from the first compile and report pages, fill%, overflow, whitespace.
24. Overflow → drop the oldest optional internship first; else remove the lowest-relevance bullet or tighten the wordiest; recompile.
25. Underflow (whitespace > 0.75 in) → add the optional internship, the next relevant verified bullet, lengthen a thin bullet, expand skills, or add certifications; recompile.
26. Repeat until fill is ~95–100% with no overflow.
27. Every entry keeps 2–5 bullets; an entry that would fall to 1 bullet is dropped whole.
28. Font never below 9pt, margins never below 0.3in. Larger is allowed only as a trade-off recorded on the scorecard.
29. Content added or cut during fitting comes only from the profile. If content changed, re-run the format-discipline row and update the scorecard.

**Naming and cleanup**
30. Stem = `{YYYYMMDD}_{Company}_{Role}` with runs of non-alphanumerics collapsed to `_` and leading/trailing `_` trimmed.
31. Deliverables: `{stem}_application_kit.md`, `{stem}_Resume.tex`, `{stem}_Resume.pdf` (1 page), `{stem}_Resume_scorecard.md`. Nothing else is required.
32. After the final PDF: delete `*.aux`, `*.log`, `*.out`, `*_draft.pdf`, `*_tailoring_passes.md`.
33. Final report: fit score, likelihood band, verdict, scorecard total, PDF path + fill%.

## States and transitions
`kit` → (gate fail) stop · `tailoring` → `scoring` → (fail Stage 0) fix loop · `compiling` → `fitting` loop → `final` → `cleanup` → `done`. Any unrecoverable error → `generation failed — retry`.

## Edge cases
- Template preamble changed: every macro the document calls must still be defined (an undefined macro once produced a silent 2-page PDF).
- No kit: build the keyword map from the JD before Pass A.
- Fit impossible without inventing content: stop at the best honest fit and record the trade-off; never invent.

## Acceptance criteria
- **Given** a log line `pagetotal=700.0pt, pagegoal=720.0pt`, **then** overflow = false, fill% ≈ 97.2%, whitespace ≈ 0.28 in.
- **Given** `pagetotal=730pt, pagegoal=720pt`, **then** overflow = true even if the PDF has 1 page.
- **Given** `pagetotal=650pt, pagegoal=720pt`, **then** whitespace ≈ 0.97 in → underflow actions run.
- **Given** a log containing `Undefined control sequence`, **when** the PDF exists, **then** the compile is treated as failed.
- **Given** an overflow and an optional internship entry present, **when** fitting, **then** that entry is removed before any other content.
- **Given** removing a bullet would leave an entry with 1 bullet, **when** fitting, **then** the whole entry is dropped instead.
- **Given** company "Acme, Inc." and role "ML Engineer (New Grad)" on 2026-11-02, **then** stem = `20261102_Acme_Inc_ML_Engineer_New_Grad`.
- **Given** a finished run, **then** the job folder holds exactly the four deliverables and no build junk.
- **Given** scorecard total 90 with Impact/XYZ 12, **then** one auto-fix pass runs and both scorecards are shown.

## Open questions
1. Where generated artifacts live (brief Q5).
2. The finished-kit example also contains a delivery record and a JD snapshot section; should those be part of the kit format?
3. Skills format by company type: the trigger for "big tech" needs a definition.
