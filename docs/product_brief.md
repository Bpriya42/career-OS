# Product Brief — Job Application Tracker (browser extension)

> Status: DRAFT v0.1 · Owner: Priya Balakrishnan · Written 2026-10-28
> Scope of this document: **what** we are building and **why**, plus three appendices that record how the current system actually works (A: resume build process, B: skills and tooling required, C: map of the Twin folder and its known disorganization). Architecture, stack choices and the implementation plan live in `docs/architecture/` and `docs/plans/` and are decided separately. Where this brief says "the system", it makes no claim about how.
> Working name: TBD (referred to as "the tracker").

---

## 1. One-line summary

A browser extension that captures job postings into a kanban board, auto-screens each one against my personal fit rules, auto-builds a tailored, truthful, one-page resume for the ones that pass, and lets me review, edit and download the final PDF before I apply by hand.

## 2. Problem

My job search currently runs on a Google Sheet + Apps Script dashboard, a folder-per-job under `03_Applications/`, and long prompts I copy into a chat to produce the application kit and resume. It works, but:

- Capturing a job from LinkedIn or an ATS page is manual (copy fields, paste the JD into Notes).
- Screening a job (hard gates, fit score) only happens when I remember to run the prompt, so unfit jobs cost me time before I notice.
- Producing the resume is a multi-step chat session, and the result lives in a local folder, not on the job card.
- Rejections are not distinguished by *where* in the funnel they happened, so I can't see where applications die.

## 3. Who it's for

One user: me. Single-user, local-first. No accounts, no sharing, no team features.

Context that shapes the product: US-only search, entry-level AI/ML, agentic AI, full-stack AI and SWE roles; F-1 / STEM OPT (hard-gates matter); high volume of postings; resume truthfulness is a hard requirement, not a nice-to-have.

## 4. Goals

1. **Fast capture.** Save a job from the page I'm on in a couple of clicks; fill gaps by hand.
2. **Automatic triage.** Every captured job is gated and scored without me asking; failures go to Removed with a visible reason.
3. **Application ready on arrival.** Jobs that pass reach **To Apply** with a tailored resume (source + PDF), already scored against my resume rubric.
4. **Human stays in control.** I review and edit the resume, and I submit the application myself. Nothing is ever auto-submitted.
5. **Honest funnel data.** I can see how many applications reach screening, reach interview, and where rejections happen.

## 5. Non-goals (v1)

- Auto-applying or auto-filling application forms.
- Multi-user, sharing, cloud sync, mobile app.
- Job *discovery* (that is `JobRadar`'s job; a later integration may feed the Queue).
- Cover letters and application-question answers (on-request only, as today; "Phase 4" in `add_new_job.md`).
- Generating networking/outreach messages (contacts are stored manually; outreach stays in `06_Networking/`).
- Replacing the Google Sheet dashboard on day one (migration/import is a later question; see Open Questions).

## 6. Core concepts

### 6.1 The board

Seven columns, in this order:

| Column | Meaning | How a job gets here |
|---|---|---|
| **Queue** | Captured, not yet decided | Every newly added job lands here |
| **To Apply** | Passed screening; application ready | Automatic, after gates + score + resume generation succeed |
| **Applied** | I submitted the application | Manual (drag/button) |
| **Screening** | Recruiter / phone screen stage | Manual |
| **Interview** | Technical / onsite / later rounds | Manual |
| **Rejected** | Company said no (or ghosted) | Manual, with outcome recorded (see 6.2) |
| **Removed** | I or the system dropped it before applying | Automatic (failed gate / score below 50) or manual |

**Removed ≠ Rejected.** Removed means the job never became an application (not a fit, withdrawn, stale, duplicate). Rejected means the employer declined an application I made.

### 6.2 Rejection outcomes (must be counted separately)

A Rejected card records **which stage it was rejected from**, because the three outcomes mean different things for my funnel:

| Outcome | Rejected from | Meaning |
|---|---|---|
| `rejected_direct` | Applied | No screen was ever granted (including no response) |
| `rejected_after_screen` | Screening | Got a screen, then declined |
| `rejected_after_interview` | Interview | Got to interviews, then declined |

These are three distinct, reportable values, not one "Rejected" bucket. The previous stage is stored on the card at the moment of rejection and is never overwritten. If a rejected card is moved back (mistake / reopened), the history is preserved.

Also keep the closing reasons I already use: Accepted, Rejected — no response, Rejected after screen, Rejected after interview, Closed — business needs, Withdrew. (Open question: where do "Accepted" and "Withdrew" live, given there is no Offer column? See §12.)

### 6.3 Job states beyond the column

Each job also carries a small **processing status** shown on the card, independent of its column: e.g. `awaiting screening`, `needs review (borderline)`, `screening failed`, `generating`, `generation failed — retry`, `ready`. A failed generation must never silently drop a job; it stays visible with a retry action.

## 7. Functional requirements

### 7.1 Capture
- **FR-1** From a job page, one action saves the job to Queue. Works on LinkedIn job pages and the common ATS pages (Greenhouse, Lever, Ashby, Workday-style where feasible).
- **FR-2** Captured fields: role title, company, location, work mode (remote/hybrid/onsite), job URL, **job description (full text)**, salary range (if present), posted date and time.
- **FR-3** Any field the page doesn't provide can be entered or corrected manually, including posted date and time. A field the page *did* provide is editable too.
- **FR-4** Manual add with no page (paste a JD, type a title) is supported.
- **FR-5** Duplicate detection: adding a job I already have (same URL, or same company + title + location) warns me instead of creating a second card.
- **FR-6** Source is recorded (LinkedIn / ATS / manual) so I can later see which source produces good jobs.

### 7.2 Contacts
- **FR-7** Each job can have zero or more contacts: name, title/role, company, profile URL (e.g. LinkedIn), relationship/notes, and status (not contacted / messaged / replied / referral committed).
- **FR-8** I can add a contact manually when I find someone on LinkedIn while viewing a role. Contacts are linked to the job, and visible on the card.
- **FR-9** Contact status feeds the *Warm path* input of Interview Likelihood (see `candidate_archetype.md`, Stage 4): referral committed = 20, contact who replied = 14, identified not contacted = 7, nobody = 0.

### 7.3 Queue → automatic screening
Every job in Queue is screened automatically, in this order:

1. **Hard gates** (pass/fail, no scoring). Location, seniority title, years of experience required, work authorization. Source of truth: `01_Profile/candidate_archetype.md` Stage 1. **Any gate failure → Removed** with `GATE FAILED: <gate> — <exact JD line>`.
2. **Soft flags** (never block, shown on the card): salary < $90K, single-person AI team, research-only, contract/part-time/unpaid, posting > 30 days old.
3. **Fit score 0–100** with per-criterion breakdown and one-line justification each (a score with no breakdown is unusable). Source of truth: `candidate_archetype.md` Stage 3 (and the Stage 2 evidence map that feeds it).
4. **Routing (decided 2026-10-28).** Three outcomes by fit score:
   - **60 or above** → proceeds to application generation (then To Apply if the resume gate passes).
   - **50–59 (borderline review band)** → stays in **Queue** with processing status `needs review (borderline)`, score and breakdown shown. No resume is generated and no money is spent until I decide: **Approve** (runs generation as if it had passed) or **Remove** (goes to Removed with reason "manual, borderline").
   - **Below 50** → **Removed** with the score and breakdown.
   Both thresholds (pass cutoff = 60, review-band floor = 50) are settings, not hard-coded numbers. Hard-gate failures bypass scoring entirely and go straight to Removed.

Screening uses a small/cheap model; the rules live in my Twin files, not in the product's own prompts (see §8).

### 7.4 Application generation (passing jobs)
Follows `add_new_job.md`. For each passing job the system produces the four Definition-of-Done artifacts:

| Artifact | Purpose |
|---|---|
| Application kit | Company research, gates, evidence map, fit, JD keyword map (ATS), reference block |
| Tailored resume source (`.tex`) | Editable source |
| Resume PDF | Final one-page PDF (~95–100% full) |
| Resume scorecard | Score against `Resume_Scoring_Rubric.md`; **total ≥ 85 to send** |

Rules that apply to generation (non-negotiable):
- **Truthfulness first.** Every claim, number and bullet must trace to `Master_Resume.md` or a `Role_Variants` file that was *actually opened in that run*. A resume that fails Stage 0 (truthfulness) is void regardless of score.
- Score must be ≥ 85 before the card moves to To Apply. One automatic fix attempt is allowed for weak XYZ bullets/verbs (as today); beyond that the card stays flagged for me, not promoted.
- Interview Likelihood and verdict (`Apply now` / `Apply after resume fix` / `Apply only with referral` / `Skip`) are shown on the card. A `Skip` verdict is advice, not a lock.
- Build junk (`.aux`, `.log`, `.out`, draft PDFs) is not kept.

### 7.5 To Apply card
- **FR-10** Clicking a card opens a detail view with: job info, JD, fit score + breakdown, flags, likelihood + verdict, keyword map, application kit, contacts, notes, and stage history.
- **FR-11** The detail view shows the **generated resume** (PDF preview).
- **FR-12** I can **edit the resume manually** and the preview updates to reflect the edit.
- **FR-13** I can **download the final PDF** to submit.
- **FR-14** Edited resumes are re-checked and the scorecard is refreshed, so I can see if my edit dropped it below 85 or broke truthfulness.
- **FR-15** Regenerate (whole resume or a single section) is available, and it never overwrites my manual edits without confirmation.

### 7.6 Moving through the funnel
- **FR-16** Drag-and-drop or button to move between columns; every move records a timestamp (this is the data behind the funnel report).
- **FR-17** Moving to Rejected prompts for the outcome source stage automatically (derived from the previous column) and optional notes.
- **FR-18a** Borderline cards (50–59) show Approve / Remove actions; Approve starts generation, Remove sends the card to Removed with reason "manual, borderline".
- **FR-18** Moving something out of Removed restores it (e.g., "re-screen" or "send to To Apply anyway"), keeping the original removal reason in history.

### 7.7 Funnel reporting
- **FR-19** A simple view shows counts and conversion across: Queue → To Apply → Applied → Screening → Interview, plus the three rejection outcomes and Removed (split by reason: gate fail, low score, manual).
- **FR-20** Filters: by date range, source, role lane, company.

### 7.8 Settings
- Fit-score pass cutoff (default 60), borderline review-band floor (default 50), resume-score threshold (default 85), monthly spend cap, which model tier is used per step, and paths to my Twin reference files.

## 8. Source-of-truth rules (the product reads these; it does not re-define them)

The rules already exist and are maintained by me in the Twin folder. The tracker **reads them at run time** instead of copying their contents, so there is exactly one source per concern (this is how the current system avoids drift).

| Concern | Canonical file (relative to the Twin root) |
|---|---|
| Facts about my history | `02_Resume_System/Master_Resume.md` |
| Bullets per role lane | `02_Resume_System/Role_Variants/Role_1..7*.md` |
| Resume layout (formatting only, never content) | `02_Resume_System/Resume_Template.tex` |
| How to write bullets | `02_Resume_System/Resume_Standards.md` |
| Resume send gate (100 pts, ≥85) | `02_Resume_System/Resume_Scoring_Rubric.md` |
| Proven resumes (win on drift) | `02_Resume_System/Gold_Resumes/` |
| Hard gates, fit rubric, interview likelihood | `01_Profile/candidate_archetype.md` |
| Add-a-job workflow & DoD | `add_new_job.md` |
| Networking strategy / message frames | `06_Networking/` |
| Existing output examples | `03_Applications/{YYYYMMDD}_{Company}_{Role}/` |

Consequence: **editing a Twin file changes the tracker's behaviour on the next run**, with no code change.

## 9. Data captured per job (product-level view)

Job: title · company · location · work mode · URL · source · posted date/time · captured date/time · JD text · salary min/max/currency (if any) · column · processing status · gate results · soft flags · fit score + breakdown · likelihood band + verdict · keyword coverage % · resume score · truthfulness result · stage history (column, timestamp) · rejection outcome (if any) · removal reason (if any) · notes.

Contact: name · title · company · profile URL · notes · status · linked job(s).

Artifacts per job: application kit · resume source · resume PDF · scorecard (plus prior versions, so I can compare).

## 10. Constraints & principles

- **Local-first and private.** My resume, visa status and contacts are personal data. They stay on my machine; nothing is uploaded except what must go to the LLM provider to do the work. No analytics or telemetry.
- **Human in the loop.** I approve what gets sent. No auto-submit, ever.
- **No fabricated resume content.** Surfacing "I can't prove this" in the coverage report is the correct behaviour when a JD asks for something I haven't done.
- **Never lose a job silently.** Failed steps are visible and retryable.
- **Cost-aware.** Cheap model for screening, stronger model only for the application kit and resume. A monthly spend cap stops generation, and says so, when hit.
- **Respect the sites.** Capture is a user-initiated action on the page I'm viewing. No bulk scraping of LinkedIn.
- **Rules live in Twin.** Product code must not duplicate rubric text, gate lists or resume facts.

## 11. Success measures

| Measure | Target |
|---|---|
| Time from "on a job page" to saved in Queue | under ~10 seconds, with at most one manual field |
| Time from Queue to screened (pass/fail + score) | under ~1 minute per job |
| Borderline (50–59) jobs awaiting my decision | visible count on the board; none generate resumes until approved |
| Time from screen-pass to resume ready in To Apply | under ~5 minutes per job |
| Resumes reaching To Apply that fail truthfulness | 0 |
| Resumes reaching To Apply with score below 85 | 0 |
| Average LLM cost per screened job / per generated application | about $0.01 / under $0.60 |
| Monthly LLM spend at about 150 jobs queued, about 60 passing | roughly $15–40 |
| Funnel report answers "where do my applications die?" | yes, without opening a spreadsheet |

(Cost figures are planning estimates; confirm against current model pricing.)

## 12. Open questions (for the architecture/planning chat or for me)

1. **Offer / Accepted / Withdrew.** The board has no Offer column. Add one, or record these as outcomes on Interview/Applied cards?
2. ~~Screening cutoff~~ **DECIDED 2026-10-28:** pass at 60+, borderline review band 50–59 (held in Queue for my decision), Removed below 50; both numbers configurable. Revisit after the first ~50 screened jobs using the funnel report.
3. **Google Sheet.** Import existing pipeline rows once, run in parallel for a while, or leave the Sheet alone entirely?
4. **JobRadar.** Should it push jobs into the Queue later (and what is the contract)? Out of scope for v1, but the data model shouldn't block it.
5. **Where do generated artifacts live?** Keep writing to `03_Applications/{YYYYMMDD}_{Company}_{Role}/` in Twin (so existing habits and files keep working) or in the new project's own store with an export?
6. **LLM billing.** API key (pay per use) vs running generation through my Claude subscription's headless mode. Affects cost and rate limits.
7. **Resume editing UX.** Edit LaTeX source directly, edit structured fields (bullets/sections) that re-render, or both?
8. **Which job sites are must-have for capture in v1?** LinkedIn plus which ATSs?
9. **Browser.** Chrome only, or Edge/Firefox too?
10. **Duplicate roles at the same company** (e.g., 3 similar SWE roles): allow, warn, or link them?

## 13. Phasing (product view, not an implementation plan)

| Phase | Outcome I can feel |
|---|---|
| **P1 — Capture & board** | Save jobs from pages; seven-column board; manual fields; contacts; stage history; rejection outcomes recorded correctly |
| **P2 — Auto-screening** | Gates + fit score on every Queue job; routing to Removed / onward, with reasons |
| **P3 — Application generation** | Kit, resume, PDF and scorecard produced and attached; cards land in To Apply only when ≥85 and truthful |
| **P4 — Resume review** | PDF preview, manual edit, re-score, download |
| **P5 — Funnel report & polish** | Reporting, settings, spend cap, duplicate handling |
| **Later** | JobRadar feed, Sheet import, cover letters on request, outreach drafts |

## 14. Definition of "v1 done"

I can open a LinkedIn job, save it, walk away, and come back to either (a) a card in **To Apply** with a ≥85, truthful, one-page resume I can tweak and download, or (b) a card in **Removed** that tells me exactly why. I can see the three rejection outcomes counted separately in a funnel view. Nothing was submitted for me.

---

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

---

# Appendix B — Skills and tooling the project needs

## B.1 Capabilities the *pipeline* must have (these are what to encode as agent skills and as tests)

| Capability | What "good" means |
|---|---|
| Lane classification | Reproduces A.3 exactly, including the secondary lane and the Agentic default |
| JD analysis | Separates must-haves from company marketing sentences, recognises OR-groups, bonus items, soft/stakeholder asks |
| Hard-gate checking | Four gates, with the exact failing JD line quoted |
| Evidence mapping | Direct/Transferable/Unknown/Missing with verbatim, verified quotes only |
| Fit & likelihood arithmetic | Reproduces the published formulas; shows per-criterion breakdown |
| ATS keyword mapping | 15–25 verbatim keywords, must-have vs bonus, honest coverage % |
| Resume writing | XYZ bullets, distinct verbs, JD phrasing without changing facts, lane/section ordering |
| Truthfulness audit | Independent check that every claim traces to ground truth; fails closed |
| Rubric scoring | Exact scorecard format, before/after on fixes, one auto-fix pass |
| LaTeX authoring (restricted subset) | TinyTeX-safe preamble only; no extra packages; macros defined as a unit |
| Compile + fit loop | pdflatex run, log parsing (errors, PAGE METRICS), overflow/underflow handling, cleanup |
| Company research with citations | Web access; sources and dates; "could not verify" when true |

## B.2 Engineering skills the *build* needs (stack is decided in the planning chat)

- Browser extension development: content scripts that read job pages (LinkedIn, Greenhouse, Lever, Ashby, others), a board UI, messaging with a local helper.
- A local companion process that can run `pdflatex`, read the Twin folder, keep API keys out of the extension, and store data.
- PDF preview and editing UX for LaTeX source.
- LLM orchestration with cost control: model tiers per step, prompt caching of the unchanging ground truth, structured outputs, retries, spend cap.
- Persistent local storage with a history/audit trail (stage changes, versions of resumes).
- Test design with synthetic data and recorded LLM fixtures.

## B.3 Environment prerequisites to verify before building

- A working `pdflatex` on my Windows machine (TinyTeX or MiKTeX) with the same packages the template uses; verify by compiling `Resume_Template.tex` and reading its PAGE METRICS line.
- Node and a package manager, Chrome, and enough disk for per-job artifacts.
- An LLM API key (or a decision to use the subscription in headless mode; see Open Question 6).
- Web access for company research.

---

# Appendix C — The Twin folder: what is canonical and what is noise

Twin has grown organically and is **not clean**. The tracker and any coding agent must work only from the paths in this table and must not infer structure from anything else. The setup phase should record this as `docs/reference/twin-inventory.md`, and any cleanup of Twin is a separate, user-approved task (never done by the agent as a side effect).

## C.1 Canonical (use these)

| Path (relative to Twin root) | Use |
|---|---|
| `01_Profile/candidate_archetype.md` | Gates, fit rubric, likelihood |
| `02_Resume_System/Master_Resume.md`, `Role_Variants/`, `Resume_Template.tex`, `Resume_Standards.md`, `Resume_Scoring_Rubric.md`, `Gold_Resumes/` | Resume machinery |
| `add_new_job.md` | Workflow and Definition of Done |
| `05_Dashboard/AppsScript_v2/Prompts.html` | The executable definition of lane classification and the prompt texts |
| `06_Networking/` | Networking rules and message frames (read-only for the tracker v1) |
| `03_Applications/{stem}/` | Per-job outputs, and the only examples of finished runs |
| `README.md` | System map (but see inconsistencies below) |

## C.2 Not part of this project (ignore)

`JobRadar/` (separate discovery service; possible future feeder), `JobTracker/` (an unrelated open-source tracker clone; the README calls it empty but it contains a complete Next.js app; ignore it unless I say otherwise), `ReadingPet/`, `Study Board/`, `booklet_build/`, `panw_debug_mock/`, `output/`, `outputs/`, `tmp/`, `.pnpm-store`, the root `node_modules`, loose root scripts (`build_*.mjs`, `compile_remote_audit.mjs`, `remote_company_audit.mjs`), `remote_companies.md`, and the `.docx` syllabus. `04_Prompts/` holds campaign/planning prompts that are outside this project's scope.

## C.3 Known inconsistencies and risks (flag, do not silently resolve)

1. **`01_Profile/candidate_archetype.md` looks stale.** It says "Graduating May 2026" and describes visa timing as if future; today is October 2026. Gates and fit scoring read this file. **I need to confirm and update it before the tracker relies on it.**
2. **Application folders do not all meet the Definition of Done.** `03_Applications/` has ~160 entries and several still contain build junk (`.aux`, `.log`, `.out`, `_draft.pdf`) despite the cleanup rule; some may lack artifacts. Treat the folder as examples, not as a guaranteed-clean dataset.
3. **Two systems of record.** The Google Sheet + Apps Script dashboard is the live pipeline today; the tracker is meant to replace it. Until decided (Open Question 3), no agent writes to the Sheet or the dashboard.
4. **Rules partly live in code.** The prompt texts and lane weights are inside `Prompts.html` as JavaScript, while `README.md` and `add_new_job.md` describe them in prose; the two can drift. Where they differ, report the difference to me.
5. **`General_Resume/` has inconsistently named copies** (several differently named PDFs/`.tex` for the same base resumes). Don't pick one by name.
6. **Stage vocabulary differs.** The dashboard uses a single `Closed` stage with reasons; the tracker has Rejected and Removed with three rejection outcomes (brief §6).
7. **Twin is a git repository and holds personal data** (resume history, visa details, contacts, salary expectations). Nothing from it may be copied into the new repo or its commits, fixtures, logs or screenshots.
8. **Derived files can drift from ground truth** (lane files and the template vs the Master). The provenance rule in A.10 is the guard.

## C.4 Additional open questions raised by this appendix

11. Should the lane classification and prompt text be extracted out of `Prompts.html` into plain files (in Twin or in the new repo) so both the dashboard and the tracker read one definition?
12. Should Twin be reorganised first (a separate, approved cleanup), or should the tracker read it as-is through a documented map?
13. Who owns refreshing `candidate_archetype.md` (graduation and work-authorization status), and when?
