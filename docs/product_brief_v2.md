# Product Brief v2 — twin (built on career-OS and career-ops)

> **Status:** DRAFT v2.3 (feature specification; all questions answered). Updated 2026-11-05 from the clickable demo ("twin Demo" artifact, formerly "career-OS Demo", version 19, which now shows every feature below; saved copy `design/career-os-demo.html`) and Priya's decisions. Owner: Priya Balakrishnan.
> **Name:** the product is called **twin** (lowercase; PB-D34). The codebase, repository, folders and runs keep the name **career-OS**, so "career-OS" in this file means the code. "Twin" with a capital T still means the Twin folder of facts and rules, shown in the app as Memory.
> **Supersedes** `product_brief.md` v0.1 when final. Companion: `design/ui_ux_design.md` (screens; every screen cites the feature IDs below).
> **Process:** decisions are logged in Appendix A as they are made. When Priya says "we are done", open questions (§12) are resolved with her and this file is finalized.
> **career-ops reference:** `github.com/career-ops-hq/career-ops`, MIT, version **1.38.0, commit `35b7c53` (2026-11-04)**. Every career-ops path below was checked to exist at that commit, and its role was read from the file's own header comment. Line counts are given so the size of each port is visible.

---

## 1. One-line summary

**twin** is a local-first job-search system that finds fresh roles, decides which are worth it, builds a truthful one-page resume, finds the people to reach, helps fill the application (never submits), keeps every follow-up and networking campaign on schedule, records interviews, and shows where applications stall. The career-OS code (Python service, Chrome extension, Twin as source of truth) stays the base; proven career-ops code is copied in for discovery, contacts, form filling, follow-ups, replies and analytics.

## 2. Problem and goal

- **Goal (PB-D2):** a full-time offer by early February 2027, at low cost.
- **Diagnosis (PB-D3):** resume quality is already high (~160 tailored packages since August). What limits early-career outcomes is **access** (referrals, warm paths), **speed** (applying within ~48 h of posting) and **interview conversion**. The product must make those the daily default.
- **What exists today:** all v1 phases P1–P5 of career-OS are complete (PB-D22): capture, board, screening with scoring v2, generation (research, kit, resume, Stage 0 truthfulness audit, LaTeX one-page fit, rubric scoring), resume review and editing, and funnel. The Google Sheet is retired (PB-D5).

## 3. Who it is for

One user (Priya), on her own machine (PB-D20). Multi-user is out of scope; revisit after she lands a job.

## 4. Principles (non-negotiable)

1. **Nothing is sent or submitted for the user.** No auto-submit (career-ops `apply` mode and `prepare-application.mjs` follow the same rule), no auto-send of messages or email.
2. **Truthfulness first.** Every claim in a resume, answer, cover letter or outreach draft traces to the Master Resume or a lane file. A new fact enters the Master Resume only when the user confirms it (PB-D14).
3. **Twin is the single source of truth** for facts and rules, read at run time and viewable/editable in the app (PB-D16).
4. **Code decides, the model judges.** Thresholds, routing, cadences, triggers and ranking are deterministic code over `rules/*.json`; models classify and write, and their claims are checked.
5. **Cheap by default.** Discovery, triage, liveness, matching, cadence and analytics are zero-token (career-ops' design and career-OS's). Model spend happens only on evaluation and writing, with a monthly cap.
6. **LinkedIn respected.** Only what the user can see on the page they are viewing, links they paste or share, and their own `Connections.csv` export. No scraping, no automation on LinkedIn.
7. **Nothing is lost silently.** Failed steps (scan boards, generation, fills) are visible with Retry.
8. **Observable for tuning.** Every model call, automatic decision and user override is recorded locally (never sent anywhere), so prompts, models, rules and preferences can be tuned from real data (§6.11, PB-D35).

## 5. Architecture and how career-ops code is reused

**Base (kept):** career-OS — `service/` (Python 3.12+, FastAPI, SQLite, worker loop), `extension/` (Chrome MV3, React/TS), `rules/*.json`, Twin files. A web UI (the demo's screens) replaces the board page in `extension/src/board/` as the home; the board itself is kept as the Jobs › Board view tab (JOB-2, PB-D27).

**career-ops is reused in three ways (PB-D10, PB-D12):**

| Mode | What it means | When used |
|---|---|---|
| **RUN** | Copy the file(s) unchanged into `vendor/career-ops/` and call them as a Node subprocess from the career-OS worker. | Large, well-tested, self-contained zero-token tools (scanner, providers, liveness, company discovery, LinkedIn Join). |
| **PORT** | Re-implement the logic in Python (service) or TypeScript (extension), keeping its rules and edge cases; port its tests as fixtures. Header comment credits the source file. | Logic that must work on career-OS's SQLite data, or must run inside the user's own Chrome. |
| **ADAPT** | Take prompt text and rules from `modes/*.md` into `service/src/career_os/prompts/`, changed to read career-OS data and to obey §4. | Model-driven steps (evaluation sections, outreach, follow-up, email, cover letter, reply classification, debrief). |

**The career-ops bridge** (new, `service/src/career_os/bridge/`): career-ops scripts read their own files from a data root set by the `CAREER_OPS_ROOT` environment variable (`path-resolver.mjs`). career-OS keeps a managed root at `data/career-ops-root/` and:
- **writes** `portals.yml` (from the career-OS companies table and filters), `config/profile.yml` (location, `candidate.years_of_experience`, target titles), and, for scripts that read the tracker, a generated `data/applications.md` export;
- **runs** the script with `node` (career-ops requires Node `^22.13.0 || >=23.4.0`; dependencies `js-yaml`, `playwright@1.64.1`, `undici`, `dotenv`, `@google/generative-ai`);
- **reads back** `data/scan-history.tsv` (15 columns: `url, first_seen, portal, title, company, status, location, fingerprint, posted_at, trust_score, trust_flags, normalized_company, requisition_id, language, listing_key`), the `## Pending` section of `data/pipeline.md`, `data/portal-health.tsv`, and the one-line JSON receipt `scan.mjs --json` prints to stdout;
- never lets career-ops write to career-OS's database; SQLite stays the system of record.

**Licence:** keep career-ops' `LICENSE` in `vendor/career-ops/`, add `NOTICE.md` at the repo root listing every RUN, PORT and ADAPT source (Copyright (c) 2026 Santiago Fernández de Valderrama, MIT), and put the source path in the header of each ported file. Pin the vendored copy to commit `35b7c53`; upgrade deliberately. career-OS is the base codebase (PB-D19); no upstream contributions to career-ops are planned for now.

## 6. Feature specification

Each feature has an ID used by the design file. "Source" names the exact files. **cO** = career-OS file (kept or extended), **ops** = career-ops file and reuse mode, **New** = no existing code.

### 6.1 Capture — extension popup (Job / Person tabs)

| ID | Feature | Description | Source |
|---|---|---|---|
| CAP-1 | Job tab | On a job page, extract title, company, location, work mode, salary min/max, posted date and time, URL and full JD. **Every field stays editable**; missing fields are empty and fillable (PB-D6). Instant check shows gates, capability range, "you know N people there" and duplicate warning before saving. | cO `extension/src/content/{greenhouse,lever,ashby,jsonld,text,index}.ts`, `extension/src/popup/Popup.tsx`, `service/src/career_os/domain/dedupe.py`. ops **PORT** `fetch-jd.mjs` (69 lines, reads a JD from the ATS public API instead of the page) into `extension/src/content/` as a fallback when the DOM is thin. |
| CAP-2 | Person tab | On a LinkedIn profile, prefill name, title and company from the visible page only; choose **Add to**: a job, a campaign, or "just save for later"; choose **Contact when** (now, when a job opens at their company, on a date, when I mark ready); one-line "why them / where you met". Opens on the tab that matches the page; one click switches (PB-D8). | New `extension/src/content/linkedin-profile.ts` (visible DOM only), new popup tab. ops **PORT** `lib/linkedin-url.mjs` (profile-URL normalization) for dedupe. |
| CAP-3 | Manual add | Add a job (paste JD) or a person (by hand) with no page open: "Add by hand (no page)" in the popup clears the fields; "Use the page instead" returns. | cO popup "Add by hand" (FR-4). |

### 6.2 Today — one ranked queue

| ID | Feature | Description | Source |
|---|---|---|---|
| TOD-1 | Ranked queue | One list across item types, ranked by a deterministic urgency × value score: **INTERVIEW** (a round within 48 h) › **INVITE** (reply classified as an interview invite) › **REPLY** (a contact replied) › **LATER → NOW** (a saved person's trigger fired) › **APPLY** (job in progress, resume ready, posting fresh) › **SCAN** (new "Worth a look" results) › **CAMPAIGN** (notes due) › **FOLLOW UP** (applied ≥ 7 days, no reply) › **DECIDE** (borderline job). Each row: tag, one-line context, estimated minutes, one action. Header: "N things, about M minutes". | New `service/src/career_os/domain/today.py` + `rules/today.json` (weights). Uses cO `stage_events`, `contacts`, new tables (§9). |
| TOD-2 | Weekly targets | Applications, messages sent, referral asks, new people, prep hours, against targets in settings; counts come from events. | New; targets in `profile/settings.json`. |
| TOD-3 | Insight nudge | At most one sentence from Insights when the data supports it (e.g. referred vs cold screen rate). Hidden when a group has < 20 applications. | New, reads INS-* outputs. |
| TOD-4 | Status strip | Agent state, month AI spend vs cap, "Nothing sent · nothing submitted". | cO `llm_calls` table, spend cap (ADR 0004). |

### 6.3 Jobs › Discover — scan results

| ID | Feature | Description | Source |
|---|---|---|---|
| DIS-1 | Scheduled scan | Twice daily (configurable) zero-token scan of tracked companies and boards with `--since 3 --verify`; "Scan now" on demand. Replaces JobRadar, which is retired once Discover works; JobRadar's company list seeds CMP-1 (PB-D25). Status strip: last/next scan, companies and boards covered, seen → new → passed filters, closed postings dropped, cost $0.00. | ops **RUN** `scan.mjs` (5,362 lines; flags used: `--since`, `--verify`, `--json`, `--company`, `--dry-run`), `providers/` (the scanner's provider modules: Greenhouse, Lever, Ashby, Workday, Built In, Hacker News, a16z speedrun, SmartRecruiters, iCIMS and more; see `docs/SUPPORTED_JOB_BOARDS.md`), `lib/` helpers they import, `title-keywords.mjs` (title filter matching), `classify-tier.mjs` (seniority tier), `jd-years.mjs` (years asked, from the JD body). Scheduler: cO worker loop (`worker/loop.py`). |
| DIS-2 | Liveness | Drop postings that have closed: public ATS API first, Playwright only when inconclusive. | ops **RUN** `liveness-api.mjs` (1,124), `liveness-browser.mjs` (889), `liveness-core.mjs` (618), `check-liveness.mjs` (455) for re-checking saved jobs. |
| DIS-3 | Free triage | Group new results into **Worth a look / Maybe / Skip** from title and location only, against target roles and location rules. Skip stays visible so the user can overrule. | ops **ADAPT** the triage recipe in `docs/AUTOMATION.md` §2 and `modes/triage.md` (137 lines) as **code**, not a model call: cO `domain/lanes.py` + `rules/lanes.json`, `rules/gates.json`. |
| DIS-4 | Row signals | Posted age (fresh < 24 h highlighted), company tier, source board, and signals: warm path ("You know N"), repost ("Reposted · 2nd time"), above experience band ("Asks 3+ yrs"), saved-person trigger. | ops **RUN** `detect-reposts.mjs` (834; same role re-listed 2+ times within 90 days), `listing-fingerprint.mjs` (179; stable listing identity). Warm path from PPL-4. |
| DIS-5 | Why didn't I see…? | Counts and list of what filters removed this scan (Senior/Staff title, outside US, off-target title, above band if set to drop), each restorable. | Reads the `status` column of `scan-history.tsv`: `skipped_title`, `skipped_location`, `skipped_age`, `skipped_experience` (only with `action: drop`), `skipped_expired`. These rows carry no dedup weight in career-ops, so widening a filter brings the posting back on the next scan. New UI. |
| DIS-6 | Board health | Each failing company board with its reason (timed out, 404 since a date), **Retry**, **Retry all**, and **Update board link** when the company moved boards (then rescan). | ops **RUN** `verify-portals.mjs` (1,241; does each slug resolve), `audit-portals.mjs` (510; whose postings these are), `validate-portals.mjs` (680; schema), `dead-boards.mjs` (86; only real 404s count). Reads `data/portal-health.tsv`. Retry = `scan.mjs --company <name>`. |
| DIS-7 | Evaluate | Per row or "Evaluate all N · est. $X": runs DEC-1 on the cheap model; nothing is spent before the user clicks. | cO `worker/screen.py`. |
| DIS-8 | LinkedIn alert import | Paste a LinkedIn job-alert email; jobs land in Discover. | ops **RUN** `linkedin-import.mjs` (99) + `lib/linkedin-import.mjs`. |

### 6.4 Jobs › Companies

| ID | Feature | Description | Source |
|---|---|---|---|
| CMP-1 | Company list | Tracked companies with tier (A dream/warm, B good fit, C volume), open roles, people you know, board status. The career-OS table is the source; `portals.yml` is generated from it by the bridge. | New `companies` table. |
| CMP-2 | Add companies | Paste company names → resolved to scannable job boards (preview, then add). | ops **RUN** `discover-ats.mjs` (1,306; zero-token, preview by default). |
| CMP-3 | Suggested companies | Companies the scanner saw that are not tracked, and recently funded companies, for review. Funding also fires campaign triggers (CAM-4). | ops **RUN** `discover-new-companies.mjs` (262), `company-funded.mjs` (1,043; structured public feeds, report only). |

### 6.5 Job page — five steps (Decide → Prepare → Reach → Apply → Follow up)

| ID | Feature | Description | Source |
|---|---|---|---|
| JOB-1 | Stepper | Five steps with done / current / not started state; a job left halfway shows where it stopped. | New UI over cO `jobs` + `stage_events`. |
| JOB-2 | Stages and board view | Pipeline stages: Discover → In progress → Applied → Screen → Interview → **Offer** (accepted / declined recorded, PB-D21), plus Rejected (three outcomes, ADR 0007) and Skipped / Removed. A kanban **Board view** is a secondary tab under Jobs: each card has a **Move to** menu (works on phone; drag on desktop optional later), same transition rules; moving to Rejected asks the stage, moving to Offer asks the outcome (PB-D27, PB-D32). | cO `service/src/career_os/domain/board.py`, `extension/src/board/{Board,Card,Dialogs}.tsx`, `extension/src/board/moves.ts` (moved into the web UI); new migration adding the Offer stage and outcomes. |
| DEC-1 | Five decisions | Eligibility (gates), Capability (range), Preference, Access (cold / warm with people count), Action (apply now / stretch / verify / backup / skip). | cO `domain/gates.py`, `capability.py`, `preferences.py`, `likelihood.py`, `routing.py`, `prompts/screening.py`, `rules/scoring.json`, `rules/gates.json` (scoring v2, ADRs 0011–0016). ops **ADAPT** `modes/oferta.md` Block G (posting legitimacy: still open, repost) as a soft flag only. |
| DEC-2 | Tier A / Tier B / Skip | The app **suggests** Tier A or Tier B from the Tier A rule in settings (default: fit 70+ and posted under 72 h, or you know someone there) and says why in one sentence; the suggested button is primary and the user can always pick the other. Tier A runs the full tailored build. Tier B attaches a general resume the user picks from Twin `02_Resume_System/General_Resume/` (preselected by lane) at $0; from Prepare the user can switch to Tier A. Skip moves the job to Skip with a reason. | New routing in `domain/routing.py` (suggestion = deterministic rule over capability range, posting age and warm path); base resumes listed from the Twin folder. |
| PRE-1 | Build resume | Research → kit → resume → Stage 0 audit → LaTeX compile and one-page fit → 100-point score (≥ 85 to send). | cO `worker/generate.py`, `prompts/{research,kit,resume,audit,fix,fit_edit}.py`, `domain/{truth,verify,keywords,kit}.py`, `latex/{compile,fit,checks}.py`, `render/scorecard.py`. |
| PRE-2 | Truth view | Each line coloured **traced** (green), **reworded** (blue, with a word diff against its source line and file), or **no source** (red). Any red line blocks download. Fix actions on a red line: **Remove**, **Replace with closest true bullet**, **I have this experience** (PRE-3). | cO `domain/verify.py` (quote/number verification) extended to return per-line provenance; new API `GET /jobs/{id}/resume/provenance`. |
| PRE-3 | Contest a gap | From a red line or from **Honest gaps**: the user writes what they did and where (a Master Resume role, project, coursework, or "not on my Master Resume yet") with an optional proof link. Checked against the cached Master Resume: if a matching line exists, the resume line is rewritten from it (user's wording, numbers only if in the source). If not, the app shows the new fact as a Master Resume addition; on confirm, the fact is written to Twin dated and marked "added by you", the cache refreshes, the resume updates, download unlocks (PB-D14). | New `service/src/career_os/api/master_resume.py`, `domain/contest.py`; writes Twin `02_Resume_System/Master_Resume.md` (needs MEM-3). Reuses cO `domain/verify.py`. ops **PORT** the numeric-claim check from `story-provenance-check.mjs` (1,036) so contested text cannot introduce an unsourced number. |
| PRE-4 | Score panel | Score, page fill %, keyword coverage %, truth status, Download PDF (enabled only when every line traces). | cO `api/resume.py`, `render/scorecard.py`. |
| PRE-5 | Application questions | Questions pasted (or read in APP-1) get drafted answers from the answer bank and Master Resume. Each answer has **Ask for a change** (free text, e.g. "mention the voice project, under 100 words"); the redraft is checked against the Master Resume, and new experience goes through PRE-3. Approved answers are saved to the answer bank with tags. | ops **PORT** `application-answers.mjs` (627; answer-bank section parsing) and **RUN/PORT** `match-star.mjs` (312; matches a behavioural question to a story, checks its figures). **ADAPT** `modes/apply.md` answer rules. New `answer_bank` table. |
| PRE-6 | Cover letter (on request) | Only when the user clicks "Write a cover letter · est. $0.02". ≤ 250 words, same truth check; shows the word count and Copy. | ops **ADAPT** `modes/cover.md` (383). Rendering stays LaTeX/PDF in career-OS (not `generate-cover-letter.mjs`). |
| RCH-1 | People for this job | Suggested contacts, warm paths first (connections at the company, saved people, alumni, ex-Deloitte), then roles to look for (hiring manager, team engineers, recruiter) with a ready LinkedIn search string. The company-type first move from Networking_Strategy (e.g. Series C: employee first, ask on message 2–3). | cO `rules/networking.json` (first move, ADR 0010). ops **PORT** `contact-lookup.mjs` (164; saved contacts at the same company first). **ADAPT** `modes/contacto.md` (219; contact-type personas, LinkedIn character limits). |
| RCH-2 | Draft and send | Draft a note (character count against the limit, verified facts only), Copy, then **I sent it** (logs the step, sets Last contacted, schedules the next step). | ops **ADAPT** `modes/contacto.md`, `modes/_writing.md`, `voice-dna.template.md` (banned phrases, tone). |
| APP-1 | Fill the application | In the user's own Chrome, on the real form: knock-out pre-check (experience, degree, work authorization vs profile), fill text fields, selects and the resume upload; flag fields only the user should answer (demographics, anything uncertain); **never clicks Submit**. Then **I submitted it** records Applied and seeds the follow-up. Runs in the extension on the user's own signed-in Chrome (PB-D23). | ops **PORT** into a new extension content script `extension/src/content/apply/`: `prepare-application.mjs` (270; ATS detection + prefill for Greenhouse, Ashby, Lever), `web/src/lib/apply/option-match.mjs` (27; which dropdown option to pick), `web/src/lib/apply/submit-guard.mjs` (280; the one definition of "this control submits"), `web/src/lib/apply/resume-label.mjs` (13; which file field is the resume), `web/src/lib/apply/upload-name.mjs` (69; file name the employer sees), `web/src/lib/apply/greenhouse.ts` (69; read Greenhouse question options from its API), `web/src/lib/apply/diagnose.ts` (275; captcha / login wall / expired detection), `web/src/lib/apply/url-guard.mjs` (161; URL safety). Behaviour notes from `docs/APPLY_AUTOFILL.md` (Ashby duplicate-email warning; Lever: leave checkboxes, radios and captcha to the user; Workable re-renders). |
| FUP-1 | Follow-up cadence | On Applied, schedule a follow-up (default day 7) and a second nudge; due items appear on Today with a short email draft to the hiring manager or recruiter. | ops **PORT** `followup-cadence.mjs` (1,161) and `followup-seed.mjs` (792) rules into `domain/followups.py` + `rules/networking.json`. **ADAPT** `modes/followup.md` (246), `modes/email.md` (546). Twin `06_Networking/Application_Follow_Up_Email_Guide.md`. |
| FUP-2 | Replies | Paste an employer email (Gmail reading is a later addition if pasting becomes tedious, PB-D24). It is matched to a job and classified (Interview / Responded / Need action / Rejected / Offer / Auto-confirmation / Noise); the suggested stage move is applied only after the user confirms. An interview invite creates the interview process (INT-1); an `.ics` attachment fills date, time zone and link. Recruiter names in replies can be saved as contacts. | ops **PORT** `reply-matcher.mjs` (776), `invite-match.mjs` (1,285), `ics-interview.mjs` (680), `contact-extract.mjs` (395); **ADAPT** `modes/reply-watch.md` (97); manual path modelled on `paste-reply.mjs` (270). |

### 6.6 People, To contact, Campaigns

| ID | Feature | Description | Source |
|---|---|---|---|
| PPL-1 | To contact queue | People's home view: one queue of job-linked and campaign contacts, most urgent first (referral ask where their team is hiring › reply waiting › job-linked notes › campaign notes › nudges). Columns: person, for (job or campaign chip), what's due, last contacted, action. Job rows open that job's Reach step. Daily cap applies to new notes only. | New `domain/contact_queue.py`. |
| PPL-2 | Person page | Status, campaign and source chips; your notes; **Last contacted** (date + how long ago, or "Never"); next step; drafted message when due; full timeline; Contact now / Copy reply / Copy referral ask. | cO `api/contacts.py`, `contacts`/`job_contacts` tables (extended, §9). |
| PPL-3 | Statuses | Later → Ready → Note sent → Connected → Replied → Warm, plus Referral asked / Referred and "In your connections". Changes come only from a trigger firing, the user marking an action, or a confirmed reply (FUP-2). | New state machine in `domain/contacts.py`. |
| PPL-4 | Import LinkedIn connections | Upload `Connections.csv` from LinkedIn's data export; matched against tracked companies, jobs and campaigns; only matches are kept, as "In your connections", and they mark warm paths on jobs and in Discover. | ops **RUN** `linkedin-join.mjs` (942; zero tokens, no network; reads `Connections.csv`, `data/applications.md` and `portals.yml`, which the bridge provides). |
| CAM-1 | Campaign | A named goal with no job attached (PB-D7), e.g. "be known to 20 people at seed–Series B AI teams in Dallas". One person can be in several campaigns (PB-D30): one person record shown in each, with only one active message sequence at a time so nobody is contacted twice. | New `campaigns` and `campaign_members` (many-to-many) tables. |
| CAM-2 | Add people | Four ways: upload a list (CSV or Connections.csv; map columns, preview, import), paste profile links, save from LinkedIn (CAP-2, or phone share), add by hand. | New `api/campaigns.py` with CSV column mapping. |
| CAM-3 | Campaign table | Person, why them, status, last contacted, when (next step), source, **tags** (free tags such as alumni, ex-Deloitte, founder; PB-D26); status filters (Later, Ready, In sequence, Warm) and tag filter. | New. |
| CAM-4 | "Later" triggers | A saved person wakes (Later → Ready, note drafted, appears on Today) when: a date arrives; **a job opens at their company** (scan match on normalized company, links the person to that job, draft becomes a referral ask); **their company raises money** (CMP-3 feed); or the user marks themselves ready. | New `domain/triggers.py`; reads scan results (DIS-1) and `company-funded.mjs` output. |
| CAM-5 | Sequence | Relationship-first default: D0 connection note (no ask, ≤ 300 chars) → D+2 after accept, one true detail + one easy question → D+30 stay in touch → when a role opens, ask for a referral → one nudge at D+14 without reply, then stop. Editable per campaign. | cO `rules/networking.json`; Twin `06_Networking/Networking_Strategy.md`, `Outreach_Message_Frames.md`. ops **ADAPT** `modes/contacto.md` "Greeting" variant for very short openers. |
| CAM-6 | Guardrails | Daily cap on new notes (default 5), every send is manual, only visible or user-provided data is stored. | Settings. |

### 6.7 Interviews — records, not generic prep (PB-D15)

| ID | Feature | Description | Source |
|---|---|---|---|
| INT-1 | Process | One process per job reaching Screen, with a stage bar: Applied → Recruiter screen → Technical → Onsite / final → Offer. Created from a classified invite (FUP-2) or by hand. | New `interview_rounds` table. ops **PORT** stage vocabulary from `funnel-stages.mjs` (58). |
| INT-2 | Rounds | Add a round (stage: recruiter screen, online assessment, take-home, technical, hiring manager, onsite / final, other; date and time; format; interviewers; no date = "To schedule"); delete with inline confirm. | New. `ics-interview.mjs` port fills date/zone/link. |
| INT-3 | Record a round | After the round: what they asked, insights and details (team, people, process), how it went, next step. A next step naming a technical round adds that round. | ops **ADAPT** the question set of `modes/interview/debrief.md` (280) as a form, without generated prep. |
| INT-4 | Across interviews | Recurring questions and rough spots counted from records; past processes and how far each got. | ops **PORT** the aggregation idea of `weekly-digest.mjs` (739) and `rejection-latency.mjs` (751; flags long post-interview silence). |

### 6.8 Insights

| ID | Feature | Description | Source |
|---|---|---|---|
| INS-1 | Funnel | Applied → Screen → Interview → Offer (accepted / declined) for a date range, plus rejections by stage (no screen / after screen / after interview) with the suggested fix. | cO `api/funnel.py`, `stage_events`, rejection outcomes (ADR 0007). ops **PORT** the cumulative-stage rule from `funnel-stages.mjs` and `stats.mjs` (800). |
| INS-2 | Screen rate by access, lane, source, tier, days-to-apply | The chart that decides how to split hours. Rates hidden below 20 applications per group. | New SQL over jobs, contacts, stage events. |
| INS-3 | Do scores predict outcomes? | Interview/offer rate by capability band; advisory only, never changes scoring. | ops **PORT** `calibrate.mjs` (478). |
| INS-4 | Rejection patterns and skill gaps | What rejected and skipped roles had in common; which requirements block most often. | ops **PORT** selectively from `analyze-patterns.mjs` (2,016), `skip-blockers.mjs` (118), `upskill.mjs` (1,019). |

### 6.9 Memory — the Twin in the app (PB-D16)

| ID | Feature | Description | Source |
|---|---|---|---|
| MEM-1 | Sync status | Last read, file count, drift warnings (e.g. a lane bullet's number differs from the Master Resume; the Master wins), Review drift. | cO `profile.py`, `scripts/import_twin.py`, `IMPORT_MANIFEST.json` hashes; roadmap-v2 P7.4 (read Twin directly or hash-check every run). |
| MEM-2 | Browse | Files grouped: Facts about you (Master Resume), Role lanes (7), Rules (archetype, standards, rubric, template), Proof (Gold resumes), Networking (strategy, frames), Built by the app (answer bank, interview records). Each file: Twin path, purpose, which steps use it, contents. | New `api/memory.py`. |
| MEM-3 | Edit and history | Edit writes back to the Twin folder; History shows each change and whether it came from Twin or the app (contested facts, answers, interview records). | New; Twin is a git repo, so history can read `git log` for a file plus the app's own change log. |

### 6.10 Settings and cost

| ID | Feature | Description | Source |
|---|---|---|---|
| SET-1 | Models and spend | Provider, model and effort per step (screening, company research, application kit, resume writing, truth audit, outreach and answers); monthly cap (default $15; generation stops and says so at the cap). | cO `options/Models.tsx`, `api/settings.py`, `rules/pricing.json`, ADRs 0004, 0012. |
| SET-2 | Scan settings | Schedule (default 07:00 and 13:00), filters (titles to include / exclude, location, years of experience, roles above band: label (`action: label`) or hide), board list (edited in Jobs › Companies). | Bridge → `portals.yml` keys per career-ops `templates/portals.example.yml`. |
| SET-3 | Targets and caps | Weekly targets (TOD-2; defaults 12 applications, 30 messages, 4 referral asks, 8 new people, 20 prep hours), daily new-note cap (CAM-6, 5), follow-up days (FUP-1, 7), Tier A rule (DEC-2). Settings also holds the Twin folder path and the developer "Under the hood" labels (off by default). | `profile/settings.json`. |

### 6.11 Observability — for tuning, developer only (PB-D35)

Runs quietly in the background from Phase A. Everything stays on the user's machine; secrets and API keys are never logged; retention (default 90 days for full prompts and responses) and log size are settings. It adds no model spend except an eval replay the user starts.

| ID | Feature | Description | Source |
|---|---|---|---|
| OBS-1 | Model-call trace | Every model call records: step, prompt ID and version, provider, model and effort, input / output / cached tokens, cost, latency, status, error and retries, the job / person / campaign it served, a run ID grouping the calls of one generation, and hashes of the Twin files read. Full prompt and response stored locally. No model call may bypass the client (a test enforces it). | cO `llm/client.py` (single entry point), `llm_calls` table extended, `rules/pricing.json`. |
| OBS-2 | Prompt registry | Each prompt module has an ID and a version; outputs record the version and a content hash. Changing prompt text without bumping the version fails a test. | cO `prompts/*.py` (add `PROMPT_ID`, `PROMPT_VERSION`); new `prompt_versions` table. |
| OBS-3 | Feedback signals | What the user did with each output, linked to the call that produced it: used as-is, edited (diff and edit-distance score), regenerated, "Ask for a change" text, contested gap, truth-check failures (which lines, why), resume score, message copied vs drafted; and later outcomes (reply, screen, rejection stage, offer). | New `domain/feedback.py` (one helper), `feedback_events` table. |
| OBS-4 | Decision log | Every deterministic decision: Today ranking, Discover triage group, Tier A/B suggestion, routing, follow-up timing, trigger firing. Records inputs, rule file and version, result, and whether the user overrode it (e.g. chose Tier A when B was suggested, restored a Skip). | New `domain/decision_log.py` (one helper), `decision_log` table; called from `domain/today.py`, `lanes.py`, `routing.py`, `followups.py`, `triggers.py`. |
| OBS-5 | Pipeline events | Worker jobs, scan runs (the `scan.mjs --json` receipt), bridge subprocess exit codes and stderr, board-health changes, durations, retries, failures. Structured JSON lines in daily rotating files plus summary rows. | New `obs/events.py`; `data/logs/YYYY-MM-DD.jsonl`; `pipeline_events` and `scan_runs` tables. |
| OBS-6 | Developer view | Settings › Developer, off by default: recent model calls (filter by step, prompt version, model, status; open one for prompt, response, cost and what the user did); prompt versions side by side (used as-is rate, edit rate, truth-check failure rate, cost, latency); overrides grouped by rule with a suggested rule change; errors; export runs as JSONL / CSV. | New `api/dev.py`; web UI Settings. |
| OBS-7 | Eval set and replay | Mark a case "golden" (inputs plus the approved output) into `eval/`; a CLI replays the set against a new prompt version or model and prints metric differences. Spends only when run, shows an estimate first, counts toward the monthly cap. | New `eval/` folder, `scripts/eval_replay.py`, `eval_cases` table. |

## 7. career-ops files: complete reuse list

| career-ops path (@ `35b7c53`) | What it does | Mode | Feature |
|---|---|---|---|
| `scan.mjs`, `providers/`, `lib/` (imports), `title-keywords.mjs`, `classify-tier.mjs`, `jd-years.mjs` | Zero-token scanner, provider modules, title filter, seniority tier, years asked | RUN | DIS-1 |
| `liveness-api.mjs`, `liveness-browser.mjs`, `liveness-core.mjs`, `check-liveness.mjs` | Is the posting still open | RUN | DIS-2 |
| `detect-reposts.mjs`, `listing-fingerprint.mjs` | Repost and listing identity | RUN | DIS-4 |
| `verify-portals.mjs`, `audit-portals.mjs`, `validate-portals.mjs`, `dead-boards.mjs` | Board health | RUN | DIS-6 |
| `linkedin-import.mjs` (+ `lib/linkedin-import.mjs`) | LinkedIn alert email → jobs | RUN | DIS-8 |
| `discover-ats.mjs`, `discover-new-companies.mjs`, `company-funded.mjs` | Companies → boards; suggestions; funding feed | RUN | CMP-2, CMP-3, CAM-4 |
| `linkedin-join.mjs` | Connections.csv ⋈ tracked companies | RUN | PPL-4 |
| `fetch-jd.mjs` | JD from ATS public API | PORT (TS) | CAP-1 |
| `lib/linkedin-url.mjs` | Normalize profile URLs | PORT (TS) | CAP-2 |
| `prepare-application.mjs`, `web/src/lib/apply/{option-match,submit-guard,resume-label,upload-name,url-guard}.mjs`, `web/src/lib/apply/{greenhouse,diagnose}.ts` | Form-fill rules, never submit | PORT (TS, extension) | APP-1 |
| `application-answers.mjs`, `match-star.mjs` | Answer bank, question → story with figure check | PORT (Python) | PRE-5 |
| `story-provenance-check.mjs` | Numbers in free text must have a source | PORT (Python) | PRE-3, PRE-5 |
| `contact-lookup.mjs` | Saved contact at the same company first | PORT (Python) | RCH-1 |
| `followup-cadence.mjs`, `followup-seed.mjs` | Follow-up schedule | PORT (Python) | FUP-1 |
| `reply-matcher.mjs`, `invite-match.mjs`, `ics-interview.mjs`, `contact-extract.mjs`, `paste-reply.mjs` | Match and classify replies, invites, .ics, recruiter capture | PORT (Python) | FUP-2, INT-2 |
| `funnel-stages.mjs`, `stats.mjs`, `calibrate.mjs`, `analyze-patterns.mjs`, `skip-blockers.mjs`, `upskill.mjs`, `weekly-digest.mjs`, `rejection-latency.mjs` | Funnel, calibration, patterns, interview aggregation | PORT (Python, selectively) | INS-1…4, INT-4 |
| `modes/oferta.md` (Block G), `modes/triage.md`, `modes/contacto.md`, `modes/followup.md`, `modes/email.md`, `modes/cover.md`, `modes/apply.md`, `modes/reply-watch.md`, `modes/interview/debrief.md`, `modes/_writing.md`, `voice-dna.template.md` | Prompt text and writing rules | ADAPT | DEC-1, DIS-3, RCH-1/2, FUP-1/2, PRE-5/6, INT-3 |
| `docs/AUTOMATION.md` §2, `docs/APPLY_AUTOFILL.md`, `docs/LINKEDIN_JOIN.md`, `templates/portals.example.yml` | Reference behaviour and config keys | Reference | DIS-3, APP-1, PPL-4, SET-2 |
| `LICENSE` | MIT licence | Keep in `vendor/career-ops/` | — |

## 8. career-OS files kept or extended

| Area | Files | Change |
|---|---|---|
| Screening | `service/src/career_os/domain/{gates,capability,preferences,likelihood,routing,lanes,keywords}.py`, `worker/screen.py`, `prompts/screening.py`, `rules/{gates,scoring,lanes}.json` | Keep; add Tier A/B routing (DEC-2) and triage reuse (DIS-3). |
| Generation and truth | `worker/{generate,resume_edit,steps,card}.py`, `prompts/{research,kit,resume,audit,fix,fit_edit,preamble}.py`, `domain/{truth,verify,kit}.py`, `latex/{compile,fit,checks,verify_toolchain}.py`, `render/{kit,scorecard}.py` | Keep; `verify.py` returns per-line provenance (PRE-2); add contest flow (PRE-3). |
| API and data | `api/{jobs,contacts,funnel,resume,artifacts,settings,meta,auth,health}.py`, `db/repo.py`, `db/migrations/001–003` | Keep; new migrations (§9); new routers: `today`, `campaigns`, `interviews`, `memory`, `master_resume`, `bridge`. |
| LLM | `llm/{client,context,schemas}.py`, `llm/providers/{anthropic,openai}_provider.py` | Keep (provider-neutral, ADR 0012); add prompt caching for the Twin block; every call goes through the client and is traced (OBS-1); prompts get IDs and versions (OBS-2). |
| Extension | `extension/src/content/*`, `popup/*`, `options/*`, `background.ts`, `api.ts` | Keep; add Person tab (CAP-2) and apply content script (APP-1). The board page (`extension/src/board/*`) moves into the web UI as the Jobs › Board view tab, keeping its stage and dialog logic (`moves.ts`, `Dialogs.tsx`). |
| Twin | `scripts/import_twin.py`, `profile/` | Move to reading Twin directly or hash-checking every run (MEM-1); add write-back for confirmed facts and edits (PRE-3, MEM-3). |

## 9. Data model additions (product view)

`companies` (name, normalized name, tier, board URL, provider, health) · `scan_runs` (time, counts, receipt) · `contacts` (+ status, source, last_contacted_at, why_them, linkedin_url, in_connections) · `contact_steps` (contact, job or campaign, kind, due_at, sent_at, draft) · `campaigns` (name, goal, sequence, daily cap) · `campaign_members` (campaign, contact) · `triggers` (contact, type: date / job_opens / funded / ready, fired_at) · `answer_bank` (question tag, answer, approved_at) · `interview_processes` and `interview_rounds` (stage, date, format, interviewers, asked, insights, felt, next_step) · `replies` (raw text, matched job, class, confirmed_at) · `master_resume_changes` (text, section, source = contest / edit, confirmed_at).

**Observability (§6.11):** `llm_calls` (+ prompt_id, prompt_version, prompt_hash, run_id, effort, cached_tokens, latency_ms, status, error, retries, subject type and id, twin_hashes, payload path) · `prompt_versions` (prompt_id, version, hash, first_used_at) · `decision_log` (kind, subject, inputs, rule file and version, result, overridden_to, at) · `feedback_events` (llm_call or decision, kind, detail, edit_distance, at) · `pipeline_events` (source, kind, status, duration_ms, detail, at) · `eval_cases` (step, inputs, approved_output, added_at).

## 10. Not taken from career-ops, and why

| career-ops part | Why not |
|---|---|
| Markdown tracker as the record (`data/applications.md`, `merge-tracker.mjs`, `dedup-tracker.mjs`, `tracker.mjs`) | career-OS SQLite is the record; the bridge only writes a read-only export for scripts that need it. |
| CV generation from `cv.md` (`generate-pdf.mjs`, `build-cv-html.mjs`, `generate-latex.mjs`, `modes/pdf.md`, `modes/latex-tex.md`) | career-OS LaTeX one-page fit loop and Twin lane files are stronger for this user. |
| `verify-cv-facts.mjs` as the gate | career-OS Stage 0 (verbatim quotes and numbers against files read in the run) is stricter; only its forbidden-phrase list idea is worth borrowing. |
| `web/` Next.js app, `dashboard/` | Replaced by the career-OS UI in the demo. |
| `modes/interview/{plan,practice}.md`, `modes/interview-prep.md` | PB-D15: no generic prep. |
| `sponsor-check.mjs` | UK sponsor register only. A US equivalent is a later idea. |
| `batch/`, `gemini-eval.mjs`, `ollama-eval.mjs`, `openai-eval.mjs`, `openrouter-runner.mjs` | career-OS worker and provider-neutral LLM layer already cover this. |
| `plugins/`, i18n README and mode translations | Not needed for one English-language user. |
| `salary-gap.mjs`, `modes/offer-prep.md`, negotiation | Later, once there is an offer. |

## 11. Phasing (re-baselined on career-ops; estimates, part-time)

| Phase | Delivers | Est. |
|---|---|---|
| A | Move the finished v1 resume review (P4) and funnel (P5) into the new UI; add truth view (PRE-2), contest a gap (PRE-3), Offer stage and board view (JOB-2); **observability foundation** (OBS-1…5), first, before feature work | 5 days |
| B | Bridge + vendored career-ops; Discover (DIS-1…8); Companies (CMP-1…3) | 3 days |
| C | People and campaigns: Person tab (CAP-2), To contact (PPL-1…4), campaigns (CAM-1…6), Reach (RCH-1, RCH-2) | 5 days |
| D | Today (TOD-1…4), follow-ups and replies (FUP-1, FUP-2) | 3 days |
| E | Apply in the extension (APP-1), answers (PRE-5), Tier A/B (DEC-2) | 4 days |
| F | Interviews (INT-1…4), Insights (INS-1…4), Memory (MEM-1…3), developer view and eval replay (OBS-6, OBS-7) | 5 days |

All phases A–F are in scope for the 3-month window (PB-D28); the build budget is raised accordingly. B and C give the most job-search value and come first after A. Total ≈ 25 working days. Every phase instruments its own features through the OBS helpers.

## 12. Open questions

**Resolved 2026-11-04:** Q1 base codebase (PB-D19), Q3 audience (PB-D20), Q4 Offer stage (PB-D21), Q5 form filling in the extension (PB-D23), Q6 replies (PB-D24), Q7 JobRadar (PB-D25), Q8 build scope (PB-D28), Q9 v1 phases (PB-D22), Q10 board view (PB-D27), Q11 Twin streamlining (PB-D29), Q2 partly (tags, PB-D26).

**Still open:** none. (Q2 completed by PB-D30.) Every feature in §6 is shown in the demo (PB-D32).

## 13. Success measures

| Measure | Target |
|---|---|
| Postings seen within 12 h of going live (tracked companies) | ≥ 80% |
| Applications sent ≤ 48 h after posting | ≥ 60% |
| Tier A applications with ≥ 1 contact messaged | ≥ 80% |
| Messages per week / referral asks per week | ~30 / ≥ 4 |
| Resumes sent with an untraceable line | 0 |
| AI spend | ≤ $15 / month |
| Model calls and automatic decisions recorded with prompt / rule version | 100% |
| Applied → screen rate | reviewed weekly; flat for 3 weeks → change lane mix or access split |

## 14. Non-goals

Auto-submitting applications · auto-sending messages or email · scraping LinkedIn or automating actions on it · generic interview prep packs and practice sessions · multi-user accounts · contributing to career-ops upstream (for now) · job boards outside the US · third-party telemetry or analytics.

---

## Appendix A — Decision log

| ID | Date | Decision | Source | Affects |
|---|---|---|---|---|
| PB-D1 | 2026-11-04 | Product ambition: the "ultimate" job application tool — covers making applications, outreach for specific jobs, outreach campaigns, "everything". | Kickoff request | Scope |
| PB-D2 | 2026-11-04 | Personal goal: land a job within 3 months (by early Feb 2027), on low cost. | Kickoff request | Priorities, spend |
| PB-D3 | 2026-11-04 | Agree with the recruiting lead: access, speed and interview performance matter more than more resume polish; build time must not crowd out the search. | "I completely agree with the Recruiting lead." | Priorities, build budget |
| PB-D4 | 2026-11-04 | Complete the build of v1 phases P1–P5 and start using career-OS; v1 alone is not enough. | Reply on plan update | Phasing (see §12 Q9) |
| PB-D5 | 2026-11-04 | Google Sheet + Apps Script dashboard retired. Current workflow: prompt following `add_new_job.md`. | Reply on Twin | v1 Open Question 3 resolved |
| PB-D6 | 2026-11-04 | The extension keeps every captured field editable. | Canvas comment | CAP-1 |
| PB-D7 | 2026-11-04 | Networking campaigns with no job in mind; add people by list upload, single person, or LinkedIn profile; park to contact later; list contents later. | Message 19:29 | CAM-* |
| PB-D8 | 2026-11-04 | Extension popup: simple Job / Person tab switch. | Canvas comment | CAP-1, CAP-2 |
| PB-D9 | 2026-11-04 | Prepare this brief and the UI/UX file in parallel; finalize on "we are done". | Message 19:42 | Process |
| PB-D10 | 2026-11-04 | Build on career-ops (MIT, open source); build on it extensively. | Message 19:51 | Architecture |
| PB-D11 | 2026-11-04 | Show job scan results in the UI. | Message 19:51 | DIS-* |
| PB-D12 | 2026-11-04 | Update the existing career-OS work with career-ops, copying in useful career-ops code (keep MIT notice). Refines PB-D10. | Message 19:54 | §5, §7 |
| PB-D13 | 2026-11-04 | Product features need a dedicated discussion before the plan is final. | Message 19:54 | §6 |
| PB-D14 | 2026-11-04 | Contest a truthfulness gap: state the experience and where; verified against the cached Master Resume; a new fact is added only on confirmation (dated, "added by you"); then the resume updates. | Demo comment | PRE-3 |
| PB-D15 | 2026-11-04 | Interviews record stages, round details and insights; no generic prep packs or practice. | Demo comment | INT-* |
| PB-D16 | 2026-11-04 | A Memory view of the Twin, with edits written back and a change history. | Demo comment | MEM-* |
| PB-D17 | 2026-11-04 | Application answers can be changed by request, checked like Honest gaps; red resume lines can be contested in place; failing scan boards can be retried or relinked; contacts show Last contacted; People opens on a To contact queue across jobs and campaigns; interview rounds can be added and deleted. | Demo comments | PRE-5, PRE-2, DIS-6, PPL-1/2, INT-2 |
| PB-D18 | 2026-11-04 | Open questions are collected and asked later, not during this pass. | Message 20:31 | §12 |
| PB-D19 | 2026-11-04 | career-OS is the base codebase, copying career-ops code in. No upstream contributions to career-ops for now. | Brief review Q1 | §5 |
| PB-D20 | 2026-11-04 | Single user (Priya) for now. | Brief review Q3 | §3 |
| PB-D21 | 2026-11-04 | Add an Offer stage with accepted / declined outcomes. | Brief review Q4 | JOB-2, INS-1 |
| PB-D22 | 2026-11-04 | The original v1 plan (P1–P5) is already finished. Phase A moves that work into the new UI rather than rebuilding it. | Brief review Q9 | §2, §11 |
| PB-D23 | 2026-11-04 | Application form filling runs in the extension, in the user's own Chrome, never submits. | Brief review Q5 | APP-1 |
| PB-D24 | 2026-11-04 | Replies come in by pasting for now; Gmail reading may be added later. | Brief review Q6 | FUP-2 |
| PB-D25 | 2026-11-04 | Retire JobRadar once Discover works; its company list seeds the company table. | Brief review Q7 | DIS-1, CMP-1 |
| PB-D26 | 2026-11-04 | Campaign people get free tags (in addition to why them, status, last contacted, next step, source). | Brief review Q2 | CAM-3 |
| PB-D27 | 2026-11-04 | Keep a kanban board as a secondary view under Jobs. | Brief review Q10 | JOB-2 |
| PB-D28 | 2026-11-04 | Build all phases A–F within the 3-month window. | Brief review Q8 | §11 |
| PB-D29 | 2026-11-04 | Streamline Twin now: remove Google Sheet references from `add_new_job.md` and related files, add a simple tracker file, and package the workflow as an `/apply` skill. **Done 2026-11-04:** `add_new_job.md`, `README.md`, `06_Networking/*` and `04_Prompts/*` updated (originals in `_backup_20261104_sheet_cleanup/`); `03_Applications/TRACKER.md` created from 162 folders (statuses start as Unknown); `/apply` skill proposed. | Brief review Q11 | Twin |
| PB-D30 | 2026-11-05 | One person can be in more than one campaign; one active message sequence at a time per person. | Open-question review | CAM-1, §9 |
| PB-D31 | 2026-11-05 | Light and dark mode (System / Light / Dark switch). | Message 2026-11-05 | UI (UX-D17) |
| PB-D32 | 2026-11-05 | The demo shows every feature in §6, including Board view with a Move to menu (JOB-2), Evaluate all and LinkedIn alert import (DIS-7, DIS-8), cover letter on request (PRE-6), all Insights panels (INS-1…4), Settings (SET-1…3) and Add by hand (CAP-3). The demo is saved for reference in `docs/design/career-os-demo.html` and in the CareerOS project. Visual redesign (retro comic + highlighters) is UI only, UX-D25. | Message 2026-11-05 10:17 | JOB-2, §6, UI (UX-D26, UX-D27) |
| PB-D33 | 2026-11-05 | Decide suggests Tier A or Tier B from the Tier A rule, with the reason; Tier B lets the user pick one of their general resumes in Twin as the base resume. | Demo comment | DEC-2 (UX-D28) |
| PB-D34 | 2026-11-05 | The product is called **twin** (lowercase). The career-OS name stays for the codebase, repository, folders and runs; the Twin folder keeps its name and is shown in the app as Memory. | Message 2026-11-05 10:35–10:36 | Naming, UI (UX-D29) |
| PB-D35 | 2026-11-05 | Developer observability runs in the background so prompts, models, rules and preferences can be tuned later: model-call traces with prompt versions, feedback signals, a decision log with overrides, pipeline events, a developer view and an eval replay. Local only. | Message 2026-11-05 10:45 | Principle 8, §6.11, §9, §11 |

**Carried from v1:** no auto-submit; truthfulness first (Stage 0 voids a resume); local-first, rules live in Twin; model tiering and monthly cap (ADR 0004); scoring v2 (ADRs 0011–0016).

**Status of earlier items:** PB-E1 (fork career-ops?) resolved by PB-D10/D12. PB-E2 (retire JobRadar) resolved by PB-D25. Proposals PB-P1–P9 from the previous draft are now features in §6 (P2 → DEC-2, P4 → CAM-4, P5 → CAM-5, P6 → principle 6, P7 → PRE-2, P9 → TOD-2) or decisions (P1 → §11 and PB-D28, P3 → PB-D21, P8 → PB-D29).

## Appendix B — What changed from brief v1 (2026-10-28)

- Non-goals removed: outreach messages, job discovery, cover letters and answers (now on request), funnel beyond Interview.
- New areas: Today, Discover, Companies, People, Campaigns, Apply assist, Follow-ups and replies, Interview records, Insights, Memory.
- The board is no longer the home page; Today is. The board stays as a Jobs tab.
- Google Sheet import dropped (Sheet retired).
- career-ops code reused under MIT (§5, §7).
