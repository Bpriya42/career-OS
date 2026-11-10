# Roadmap v2 — from tracker to job-search operating system

> **Superseded where it differs by `product_brief_v2.md` and the v2 plans.**

> Status: DRAFT · Written 2026-11-04 · Extends `implementation.md` §14 (Phases 0–5) and amends `product_brief.md` §5 (non-goals) and §13 (phasing).
> Goal it serves: a full-time offer by early February 2027. Every phase below is judged by one question: **does it raise applied→screen or screen→offer?**

---

## 1. What changes in the product thesis

v1 answers "is this job worth it, and is my resume ready?" That is necessary but it optimises the step that is already strong (~160 tailored packages since August). The steps that decide early-career outcomes are **access** (who refers or replies) and **speed** (applying in the first 48 h), then **interview performance**. v2 makes those first-class.

| v1 (brief) | v2 |
|---|---|
| Board is the home page | **Today** is the home page: apply now · reach out · needs a decision · weekly targets. Board becomes "Pipeline". |
| Contacts stored manually, outreach out of scope | **Outreach engine**: people per job and per campaign, frame-based drafts, sequences with due dates. Still never auto-sent. |
| Every passing job gets a tailored resume | **Two tiers**: Tier A = full tailored run; Tier B = best lane base resume, no model cost. User picks; default by fit + freshness. |
| Discovery out of scope | **JobRadar feeds the Queue** (freshness-first). |
| Cover letters / questions on request only | **Answer bank**: reusable, truth-checked answers to common application questions. |
| Funnel ends at Interview | **Interview module**: prep pack on Screen, debrief after each round, feeds Insights. |
| Funnel counts | **Insights** that tell you where to move hours: screen rate by access, lane, source, days-to-apply. |

Unchanged and non-negotiable: truthfulness (Stage 0), human submits everything, local-first, rules live in Twin, cost cap.

## 2. Brief amendments

- §5 non-goals: remove "Generating networking/outreach messages" and "Job discovery". Keep "auto-submit" and "bulk scraping of LinkedIn" as non-goals. Add: "auto-sending messages".
- §5: "Cover letters and application-question answers" moves to P8.
- §6.1: add `Offer` column (resolves Open Question 1). Closed outcomes stay as in ADR 0007.
- §8: add `06_Networking/Networking_Strategy.md` and `Outreach_Message_Frames.md` as read-at-run-time sources for P6.
- §12 Q3 (Google Sheet): **decided — retired.** No import. career-OS is the system of record from P5 onward.

## 3. Phases

Estimates assume the existing pace. Rule from the recruiting lead: after P5, **build at most ~10 h/week**, and only build a phase after a week of real use shows the pain.

### P4 — Resume review (as planned, 2 days)
Unchanged: `implementation.md` §14 Phase 4.

### P5 — Funnel & polish (as planned, 2 days) + Offer column
Add 5.x: `Offer` column and `accepted` / `declined` outcomes; migration 004.

### P6 — Today + Outreach (4–5 days)  ← highest job-search value

| # | Task | Done when |
|---|---|---|
| 6.1 | `GET /today`: To Apply cards posted ≤ 72 h with ready resume; contact steps due; Queue items in review. Pure query, no model call. | endpoint test with fixtures; < 50 ms |
| 6.2 | Weekly targets in settings (applications, messages, referral asks, prep hours) and counts from stage events / contact steps | targets editable in Options; counts match stage events |
| 6.3 | Migration 005: `contact_steps` (contact_id, job_id?, campaign_id?, step_no, kind, due_at, sent_at, draft, status) and `campaigns` (name, companies, sequence) | repo tests |
| 6.4 | Sequence rules in `rules/networking.json`: D0 note (no ask, ≤300 chars), D+2 after accept advice, D+7 ask, D+14 one nudge then stop; first move by company type (ADR 0010) | domain tests for due-date arithmetic and stop rule |
| 6.5 | Draft step (cheap model): frame from `Outreach_Message_Frames.md`, facts only from ground truth, char limit enforced in code, verify every claim like Stage 0 | draft with an untraceable claim is rejected |
| 6.6 | "Find people" helper: LinkedIn **search strings** + ranked roles to look for (hiring manager, team engineers, recruiter, alumni, ex-Deloitte). No scraping. | strings open a LinkedIn search in a new tab |
| 6.7 | Extension: on a LinkedIn profile page, popup shows "Add person to job/campaign" (name, title, URL from the visible page only) | person saved and linked in ≤ 2 clicks |
| 6.8 | Board → Today UI, Job workspace "People" panel, Outreach page (due table, stages, campaign sequence). Copy & open LinkedIn; Mark sent / Mark replied. | design canvas screens 1–3 implemented |
| 6.9 | Application follow-up: 7 days after Applied with no move, a follow-up email draft is due (uses `Application_Follow_Up_Email_Guide.md`) | appears on Today on day 7 |

### P7 — Tiers and cost (1–2 days)

| # | Task | Done when |
|---|---|---|
| 7.1 | Tier on each job: A (tailor) / B (base resume). Default A when fit ≥ pass cutoff AND posted ≤ 72 h AND (company on target list OR contact exists); else B. User can flip. | routing tests |
| 7.2 | Tier B: pick the lane's base resume from Twin `General_Resume/` (one canonical file per lane, named in settings), attach PDF, no generation call | B card reaches To Apply with $0 spend |
| 7.3 | Prompt caching of ground-truth block on every generation call; research + kit on the mid-tier model, resume + audit on the top model | cost per Tier A job reported; target ≤ $0.35 |
| 7.4 | Read Twin directly (`TWIN_ROOT`) instead of a copied `profile/`, or re-import with a hash check on every run that warns on drift | editing Twin changes the next run with no import step |

### P8 — Application questions & answer bank (2 days)

| # | Task | Done when |
|---|---|---|
| 8.1 | Paste questions from the application form into the job workspace; answers generated from kit + ground truth, word limits respected | answers traced like Stage 0 |
| 8.2 | Answer bank: save an approved answer with tags (why-company template, sponsorship/work-authorization, salary, relocation, start date, "tell us about a project") and reuse it with light tailoring | second use of a tagged answer costs no generation call unless tailored |
| 8.3 | Cover letter (≤ 250 words) on request, same truth check | — |

### P9 — Interview module (2–3 days)

| # | Task | Done when |
|---|---|---|
| 9.1 | Moving to Screen generates a prep pack: 60-second pitch, why-this-company, 3 likely technical topics from the JD, 2 STAR stories mapped to proof bullets, questions to ask | pack attached to the card |
| 9.2 | Rounds on a card (type, date, interviewer, notes) and a 3-minute debrief form after each (what was asked, what went badly) | rounds visible in History |
| 9.3 | Debrief topics roll up into a "gaps" list and link to Study Board topics | Insights shows top recurring gaps |

### P10 — Discovery feed (2 days)

| # | Task | Done when |
|---|---|---|
| 10.1 | JobRadar → career-OS contract: `POST /jobs/import` (URL, title, company, posted_at, JD text, source=jobradar), dedupe as FR-5 | JobRadar items land in Queue and are screened |
| 10.2 | Freshness ranking on Today: posted < 24 h first | — |

### P11 — Insights v2 (1–2 days)
Screen rate by access (cold / contact replied / referred), by lane, by source, by days-to-apply, by tier; rejections by stage with the suggested fix. Minimum sample notice under 20 applications per group.

### Later (only if the data says so)
- Email status detection: read rejection / interview-invite emails (Gmail) and propose a stage move for confirmation.
- Form assist: fill standard fields (name, links, work authorization from the answer bank) into the open ATS form. **Never submits.** Needs an ADR; respect each site's terms.
- Public demo mode with the synthetic "Alex Example" profile, a short write-up and a 2-minute video. (Pull this forward to mid-December: it is a portfolio piece for AI-engineer roles.)

## 4. Order and calendar

| Window | Build | Use |
|---|---|---|
| Nov 4–10 | P4, P5 | Keep applying through the Twin chat workflow |
| Nov 11–17 | P6 | First week fully in career-OS |
| Nov 18–30 | P7, P8 (≤10 h/wk) | Volume + outreach |
| Dec 1–14 | P9 | Interviews |
| Dec 15–Jan 4 | Demo mode, P10, P11 | Prep-heavy; warm up January contacts |
| Jan 5 → | Fixes only | Second push |

## 5. Success measures (replace brief §11 additions)

| Measure | Target |
|---|---|
| Messages sent per week | ~30, with ≥ 4 referral asks |
| Share of applications sent ≤ 48 h after posting | ≥ 60% |
| Share of Tier A applications with ≥ 1 contact messaged | ≥ 80% |
| Time from Screen to prep pack | < 5 min |
| Spend | ≤ $15 / month |
| Applied → screen rate | measured weekly; if flat for 3 weeks, change lane mix or access split, not resume polish |
