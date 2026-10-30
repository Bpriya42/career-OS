# Appendix A — The exact resume build process (as it runs today)

Source of truth for this appendix: `Twin/05_Dashboard/AppsScript_v2/Prompts.html` (the functions `getRoleType`, `buildFullRunPrompt`, `buildApplyPrompt`, `buildResumePrompt`, `buildPdfPrompt`), plus `Twin/add_new_job.md`, `02_Resume_System/Resume_Standards.md`, `Resume_Scoring_Rubric.md`, `Resume_Template.tex` and `01_Profile/candidate_archetype.md`. The prompts are *code* (JavaScript string builders) that the dashboard's "Copy" buttons turn into text I paste into a chat. The tracker automates exactly this; it must reproduce the behaviour below, and when the Twin files change, the Twin files win.

## A.1 Inputs to one run

Job fields: title, company, location, arrangement (remote/hybrid/onsite), salary, key signals, URL, JD text (if no JD is attached, open the URL and extract the real JD; if the URL is dead, proceed from signals and say so; never invent JD requirements).

Ground truth, **read once per run and reused across phases** (the only allowed source of facts about me):

| File | Role in the run |
|---|---|
| `02_Resume_System/Master_Resume.md` | Full verified history (supplementary content) |
| `02_Resume_System/Role_Variants/Role_N_*.md` (1 or 2 files) | Bullet bank for the matched lane (primary content) |
| `01_Profile/candidate_archetype.md` | Hard gates, fit rubric, interview likelihood |
| `02_Resume_System/Resume_Standards.md` | How to write bullets, ATS, layout, language rules |
| `02_Resume_System/Resume_Scoring_Rubric.md` | The 100-point send gate |
| `02_Resume_System/Resume_Template.tex` | **Formatting only**; never a source of content |
| `02_Resume_System/Gold_Resumes/` (README + `record.md` files) | Calibration for Pass C |

## A.2 Run structure

One session, three automatic phases, one optional:

1. **Phase 1 — Application kit** (research, gates, evidence map, fit, likelihood, keyword map).
2. **Phase 2 — Tailored resume** (`.tex`, three passes, assemble, score gate).
3. **Phase 3 — Compile PDF** (mandatory in the same turn as Phase 2; never stop after the `.tex`).
4. **Phase 4 — Cover letter / application questions**: only when I ask. Cover letter ≤ 250 words, grounded only in ground truth + JD.

**Stop condition:** if Phase 1 Step 2a reports `GATE FAILED`, stop. No resume is written for a role I cannot take. Never ask whether to continue Phases 1–3.

## A.3 Lane classification (deterministic, runs before anything else)

Classifies the job from **title + key signals** (lower-cased, substring match) into 1 primary and at most 1 secondary lane. Each matched rule adds points to a lane; highest score is primary; the next lane with score > 0 is secondary; if all scores are 0 the primary defaults to **Agentic**.

| Lane | File | Points |
|---|---|---|
| Research Engineer | `Role_6_Research_Engineer.md` | +3 "research scientist", "applied scientist", "research engineer", "research assistant"; +2 if "research" AND ("engineer" or "scientist"); +1 "publication", "paper", "phd" |
| Agentic AI Engineer | `Role_1_Agentic_AI_Engineer.md` | +3 "agentic", "multi-agent", "multi agent", "langgraph", "autonomous agent"; +1 "ai agent", "rag", "retrieval-augmented", "tool-use", "tool use" |
| AI/ML Engineer | `Role_2_AIML_Engineer.md` | +3 "machine learning engineer", "ml engineer", "ai/ml", "ai / ml", "aiml", "llm engineer"; +2 if "machine learning" AND "engineer"; +1 "deep learning", "pytorch", "tensorflow", "model training", "mlops" |
| Applied / GenAI Engineer | `Role_4_Applied_GenAI_Engineer.md` | +3 "applied ai", "generative ai", "gen ai", "genai"; +1 "large language model", "foundation model", "prompt engineering" |
| Full Stack AI Engineer | `Role_3_FullStack_AI_Engineer.md` | +3 if ("full stack" or "full-stack") AND any of "ai", "llm", "genai", "agent", "machine learning" |
| Software Engineer (Full Stack) | `Role_5_Software_Engineer_FullStack.md` | +3 "software engineer", "software developer", "swe", "sde"; +1 "full stack", "full-stack", "frontend", "front-end", "backend", "back-end" |
| Data Engineer | `Role_7_Data_Engineer.md` | +3 "data engineer", "data pipeline", "etl", "airflow", "data platform", "data warehouse" |

Note: the weights are exact today but the lane files themselves state a section-order preference (research-leaning lanes put PUBLICATION above PROJECTS; SWE, full-stack and shipping/FDE-style Agentic lanes put PROJECTS first).

## A.4 Phase 1 — Application kit

Saved to `03_Applications/{YYYYMMDD}_{Company}_{Role}/{stem}_application_kit.md`. Exactly three steps plus a reference block; no Sheet rows, no networking.

1. **Company research.** What they build, the team/product, recent funding/news, why now. 4–6 sentences, cited with links and dates. Unverifiable items are said to be unverifiable.
2. **Gates → evidence → fit → likelihood**, strictly in order, per `candidate_archetype.md`:
   - 2a Hard gates (location, seniority title, years required, work authorization). Any fail → `GATE FAILED: <gate> - <exact JD line>` and stop.
   - 2b Evidence map: every must-have labelled Direct / Transferable / Unknown / Missing with the exact proving bullet quoted verbatim from a file opened this run. Table: Requirement | Label | Proving bullet | Gap note. A label with no quote is invalid.
   - 2b-soft Companion table for soft/stakeholder asks (customer-facing, workshops, discovery, demos, communication): Label + proving bullet + honest resume wording. Never invent items such as "customer workshops"; prefer "usability testing / user studies / demos".
   - 2c Fit score /100: capability 30 (arithmetic from the evidence map), responsibilities 15, title/lane 15, seniority/YOE 15, logistics 15, domain & AI depth 10. Per-criterion breakdown with a one-line justification each.
   - 2d Interview likelihood: five inputs (Direct must-haves 30, ATS coverage 25, seniority alignment 15, warm path 20, competition 10); band High/Medium/Low/Long-shot; two biggest drags; verdict (Apply now / Apply after resume fix / Apply only with referral / Skip). Warm path is 0 unless a contact at the company has been recorded (this is where the tracker's Contacts feed in).
3. **JD keyword map (ATS).** 15–25 exact must-have keywords in JD wording. Each COVERED (with proving bullet) or MISSING. Report current match %, the phrasing swaps (before/after, each from a real bullet) needed to reach ≥ 80%, and which keywords cannot honestly be covered. Scoring rules: denominator = must-haves only; OR-groups count as one; nice-to-have/preferred/"a plus" go in a separate bonus table and never lower the %; only clauses addressed to the applicant are requirements (company/product marketing sentences never are).
4. **Reference block:** proof links for the 3 strongest claims (flag any headline claim with no public proof) and a role summary (outreach hook + 60-second pitch).

Ends with a three-line summary: fit score, likelihood band, verdict.

## A.5 Phase 2 — Tailored resume

Output: `{stem}_Resume.tex`. No em-dashes in prose; en-dashes in date/number ranges are fine. Uses the kit's keyword map and soft-ask table as the tailoring target (build the map itself if no kit exists). Pass tables are shown **in chat only**; no intermediate audit files are saved.

- **Pass A — Lane bullets, ATS injection.** Select the best-fit bullets from the matched lane file(s) (both files for hybrids). Rewrite each so it carries the exact JD phrasing wherever truthful; the claim and every number stay identical (wording, not facts); never add a keyword a bullet does not genuinely demonstrate. Output a BEFORE/AFTER table for every changed bullet: original | rewritten | keywords injected.
- **Pass B — Master Resume sweep.** Pull from `Master_Resume.md` anything the lane file lacks (bullet, project, skill, coursework, publication) that raises coverage or lands harder; for each candidate state what it adds and whether it earns its space; add winners, drop displaced items. **Required transferable soft-JD sweep:** every Transferable/soft ask from the kit's soft table gets the closest honest proof surfaced with truthful wording; update the kit's gap note to "Transferable-surfaced".
- **Pass C — Gold calibration.** Compare to the Gold resumes on three things: quantification density (a number on nearly every line), outcome chaining (a short "so what" after the metric), and whether the proof that matches the role's theme leads rather than being buried. Adjust.
- **Assemble.**
  1. Build the `.tex` from the template's formatting exactly (margins, fonts, section style unchanged).
  2. Section order by lane preference (see A.3).
  3. Order everything by relevance: the top third of the page answers the JD's single biggest must-have.
  4. Hyperlink each project and publication title to its repo/demo/article using the kit's proof links.
  5. Categorise skills lines and lead with the categories the JD emphasises; prune terms the JD ignores. Skills format depends on company type (categorised lines for startups/mid-market; 1–3 pipe-separated lines plus a certifications line for big tech).
  6. The oldest optional internship entry is included only if the page has room; it is dropped first on overflow and added first on underflow.
  7. Apply every rule in `Resume_Standards.md` (see A.7).
  8. Save the `.tex`.
- **Score gate.** Run Stage 0 truthfulness first; on FAIL, fix before scoring. Then score against the rubric using its exact output format. Below 85 → fix the lowest-scoring criterion and re-score, printing before and after scorecards. Even at ≥ 85: if Impact/XYZ < 14 or Verb quality < 9, auto-fix once (metric-first reorder; dedupe repeated verbs) and re-score; do not leave it as homework unless fixing would require inventing facts. Separately list honest Missing must-haves and Transferable soft gaps (surfaced vs still unsourced). Save `{stem}_Resume_scorecard.md`; Phase 2 is incomplete without it.

## A.6 Phase 3 — Compile and fit to exactly one page

Toolchain: `pdflatex` (TinyTeX-safe preamble; no `enumitem`, `titlesec`, `array`, `tabularx`). Run from the file's directory (twice if references need it).

1. If it errors, fix **only LaTeX syntax**, never factual content, then recompile. A PDF existing is not evidence of success: grep the `.log` for `Undefined control sequence` and `! LaTeX Error` and clear both first.
2. The `.tex` must keep the template's `PAGE METRICS` `\typeout` line. After each compile read it from the `.log`:
   - overflow = `pagetotal > pagegoal` (even if the PDF reports 1 page);
   - fill% = `min(pagetotal, pagegoal) / pagegoal`;
   - bottom whitespace (inches) = `max(0, pagegoal − pagetotal) / 72`.
3. Produce two versions: **draft** (compile as-is, saved `*_draft.pdf`, report pages/fill%/overflow/whitespace) and **final** (adjusted, saved `*_Resume.pdf`).
   - Overflow → drop the oldest optional internship entry first; otherwise remove the lowest-relevance bullet (per keyword map/fit score) or tighten the wordiest bullet; recompile. **Floor rule:** never leave an entry with a single bullet; drop the whole entry instead (2 bullets per entry is the hard minimum, 5 the maximum).
   - Underflow (> 0.75 in empty at the bottom) → add the oldest optional internship entry if absent, add the next most relevant verified bullet from the lane file(s), lengthen a thin bullet, expand the skills line, or add the certifications line; recompile.
   - Repeat until the page is ~95–100% full with no overflow.
4. Never reduce the font below 9pt or margins below 0.3in to force a fit. Larger is allowed only as a recorded trade-off on the scorecard.
5. Cleanup after the final PDF is locked: delete `*.aux`, `*.log`, `*.out`, `*_draft.pdf` (and any `*_tailoring_passes.md`).
6. If content changed during fitting, re-run the rubric's format-discipline row and update the scorecard.
7. Final report: PDF path, page count (must be 1), fill% (e.g. "one page, ~97% full").

## A.7 Resume format and writing rules (from `Resume_Standards.md`)

- **Template preamble:** `article` class, letter paper, true 9pt forced via `\AtBeginDocument{\fontsize{9pt}{11pt}\selectfont}` (the class ignores `[9pt]`), 0.3in margins, black text and black hyperlinks, open-circle bullets, right-aligned dates. Change the preamble as a unit: every macro the document still calls must remain defined (an undefined macro once produced a silently 2-page PDF).
- **Structure:** one page, one column, plain-text standard headers (`EDUCATION`, `EXPERIENCE`, `PROJECTS`, `PUBLICATION`, `SKILLS`), employer/title/dates as plain text, date ranges like `Sept 2024 – May 2026`, no summary/objective/photo/references line, one email, links without the visible `https://www.`.
- **Education block is fixed** (three plain lines per school, no `itemize`); GPA is required on every school and never converted or rescaled (canonical values live in `Master_Resume.md`).
- **Bullets:** XYZ formula (accomplishment, how measured, how done), lead with the result, a number on nearly every line, outcome chaining, distinct strong verbs used once each, never open with "Worked on/Used/Responsible for/Helped with/Assisted in", cut filler words ("various", "etc.", "basic", "simple", "several"), tense matches dates, mix one- and two-line bullets, exact JD phrasing where truthful, keyword repetition allowed but not verb repetition, acronyms expanded on first use.
- **`PUBLICATION` is peer-reviewed venues only.** Industry writing and work experience never go there (a Stage 0 failure). Check the Standards file for the current eligible entries.
- **Every term in SKILLS should be evidenced elsewhere on the page**, or recorded on the scorecard as a knowing exception.
- Typos survive spellcheck: read it once; confirm every hyperlink resolves.

## A.8 The send gate (`Resume_Scoring_Rubric.md`)

Stage 0 truthfulness is pass/fail and voids everything on failure (untraceable claim/number/tool/date, rounded-up numbers, inflated scope, a skill not in ground truth, stretched dates, a permanently removed bullet reappearing, a missing or rescaled GPA, a non-peer-reviewed item under PUBLICATION). Then 100 points:

| Criterion | Max |
|---|---|
| ATS parsability and keyword coverage | 30 |
| Evidence and quantification | 20 |
| Impact and XYZ structure | 15 |
| Relevance ordering | 15 |
| Verb and language quality | 10 |
| Format discipline (one page, 95–100% via PAGE METRICS, template untouched) | 10 |

Thresholds: **85–100 send**, **70–84 fix the lowest criterion and re-score**, **below 70 rework (usually the wrong lane)**, **Truthfulness FAIL never send**. The scorecard has a fixed printed format (see the rubric's "Required output format") and is saved as `*_Resume_scorecard.md`.

## A.9 Naming, folder and Definition of Done

- Stem: `{YYYYMMDD}_{Company}_{Role}` with non-alphanumerics collapsed to `_` (slug). Folder: `03_Applications/{stem}/`.
- Four deliverables, nothing else: `{stem}_application_kit.md`, `{stem}_Resume.tex`, `{stem}_Resume.pdf` (1 page, ~95–100% full), `{stem}_Resume_scorecard.md` (TOTAL ≥ 85). Build junk deleted.
- Optional (Phase 4, on request): `{stem}_Cover_Letter.md`, `{stem}_Application_Questions.md`.
- Ends with a 5-line DONE block: fit score / likelihood band / verdict / scorecard total / PDF path + fill%.

## A.10 What a faithful automation has to preserve

- Rules are *read from the Twin files at run time*; the prompt strings in `Prompts.html` are glue that point at them. Do not re-type rubric text, gate lists or resume facts into the tracker.
- Provenance: a quoted proving bullet must be copied from a file actually opened in that run, not from a lane file's paraphrase, an earlier resume, the template, or memory. Lane files and the template are derived and can drift from the Master; Stage 0 fails if a quote cannot be pointed at.
- Honest gaps are a correct output ("I cannot prove this"). A resume that wins an interview it cannot survive is worse than no interview.
- Dated rule amendments in `Resume_Standards.md` (2026-08-02, 08-05, 08-10) record real incidents. Treat them as requirements, not trivia.
- Suggestion for planning (not a decision): the lane classification, gate checks that are pattern-based, page-metrics parsing, fill%/overflow arithmetic, filename slugging and cleanup are deterministic and should be code; research, evidence mapping, fit judgement, bullet rewriting and truthfulness audit are model work with a deterministic check afterwards (e.g., verify every quoted bullet exists verbatim in the ground-truth file).
