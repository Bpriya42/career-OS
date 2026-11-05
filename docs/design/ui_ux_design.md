# UI/UX Design — twin

> **Status:** DRAFT v2.3. Updated 2026-11-05 to match the clickable demo ("twin Demo" artifact, formerly "career-OS Demo", version 19; saved copy `career-os-demo.html` next to this file) and `../product_brief_v2.md` v2.3. Owner: Priya Balakrishnan.
> **Name:** the product is called **twin** (lowercase; PB-D34, UX-D29). The codebase, repository, folders and runs keep the name **career-OS**, so "career-OS" in this file means the code. "Twin" with a capital T still means the Twin folder of facts and rules, shown in the app as Memory.
> **Reference order:** the demo is the primary reference for flow and layout (UX-D5). The design canvas "career-OS UI concept" (pages "v1 concept" and "v2 on career-ops") is kept as history; where they differ, the demo wins.
> Every screen lists the product-brief feature IDs it implements (§10 has the full matrix). Decisions are logged in Appendix A; open questions are parked in §11 and asked later.

---

## 1. Principles

1. **Action first.** The home screen answers "what do I do now?", not "where is everything?".
2. **One primary action per row and per screen.** At most three badges or chips per card.
3. **Show the source.** Every generated line, answer and draft can show where it came from; anything without a source is red and blocks the next step.
4. **The user sends and submits.** Every outward action ends in a human step ("Copy", "I sent it", "I submitted it"). Copy never says "Sent" or "Submitted" for the user.
5. **Visible failure.** A failed scan board, generation or fill shows its reason and a Retry; nothing disappears.
6. **Cheap things are free to click.** Scanning, triage, matching and analytics show "$0.00". Anything that spends shows its estimate first.

## 2. Information architecture

**Main navigation (top bar):** Today · Jobs · People · Interviews · Insights · Memory. Settings is reached from the header **Settings** button (desktop) or More (phone); §4.12.

| Space | Sub-views | Brief features |
|---|---|---|
| Today | one ranked queue | TOD-1…4 |
| Jobs | Discover · In progress · Applied · Board view · Companies; Job page (five-step stepper) | DIS-*, CMP-*, JOB-1, JOB-2, DEC-*, PRE-*, RCH-*, APP-1, FUP-1 |
| People | To contact (home) · Person page · Campaign page · Everyone list · Campaigns list | PPL-*, CAM-*, RCH-2 |
| Interviews | active processes · past processes · across-interview patterns | INT-*, FUP-2 |
| Insights | funnel · rates by access, lane and source · rejections by stage · days to apply · patterns and skill gaps · calibration | INS-* |
| Memory | Twin files by group · file view · recent changes | MEM-* |
| Extension popup | Job tab · Person tab · Add by hand | CAP-1…3 |
| Settings | Models and spend · Scan · Targets and caps · Twin and developer · Developer: runs and tuning | SET-1…3, OBS-6, OBS-7 |

**Header (every screen):** first row: logo; main navigation (current item filled with its section colour); "Extension popup" button (opens the popup preview in the web UI; in the product this is the browser extension); **Settings** button (hidden on phone, where Settings is under More). Second row: status strip and theme switch (System · Light · Dark). Status strip: agent state (dot + "Agent idle" / "Scanning…" / "Building resume…"), "AI spend $X / $CAP this month", "Nothing sent · nothing submitted" (TOD-4).

## 3. Global components

| Component | Use | Rules |
|---|---|---|
| Queue row | Today, To contact | Tag sticker · one-line title + one-line context · time estimate · one button (yellow primary for the top items); 2 px outline, 3 px hard shadow |
| Tag colours | Fill uses the §6 meaning: INTERVIEW / INVITE purple; REPLY / NEEDS ACTION / FOLLOW UP orange; APPLY / SCAN / DECIDE blue; CAMPAIGN / LATER → NOW pink | Colour is never the only signal: the tag text names the type |
| Chip | status, freshness, signals | Outlined monospace sticker. Green = fresh, traced, recorded, applied; orange = above band, repost, needs you; pink = campaign or warm path; red = blocked |
| Stepper | Job page, interview stage bar | done (green), current (yellow), not started (outline); each step clickable |
| Panel | grouping | Square corners, 2 px ink outline, 4 px hard shadow, no blur; a section-colour shadow marks the one panel that needs attention now |
| Button | every action | Square, 2 px outline, 3 px hard shadow; presses in on click; primary = yellow fill, destructive = red |
| Toast | confirmation after an action | Ink block with a section-colour shadow; says what happened ("Marked applied. Follow-up due in 7 days."), bottom centre (above the tab bar on phone), 2.4 s |
| Inline confirm | destructive actions | "Delete this round?" Delete / Keep inline; no browser dialogs |
| Progress bar | builds, checks | Shows during multi-second steps (resume build, Master Resume check, fill) |
| Draft box | messages, answers, cover letter | Dashed outline, pre-wrapped text, count against the limit, "only verified facts" note, Copy + "I sent it" |

## 4. Screen specifications

### 4.1 Today (TOD-1…4)

- **Purpose:** everything that needs the user today, in one ranked list.
- **Layout:** eyebrow "Day N"; title "N things, about M minutes"; **Paste a reply** (§4.11a) and "+ Save job or person" buttons; weekly targets row; one insight banner; the queue; a footnote explaining the ranking.
- **Queue item types, in rank order:** INTERVIEW (round within 48 h → Open, goes to Interviews) · INVITE (reply that reads as an invite → Review, classifies and creates the process) · REPLY (contact replied → Open draft, goes to the person) · LATER → NOW (saved person's trigger fired → Open, person page with referral ask) · APPLY (job in progress → Continue, opens the job at its next step) · SCAN ("Morning scan: N worth a look" → Review, opens Discover) · CAMPAIGN ("N connection notes due" → Work list, opens the campaign) · FOLLOW UP (applied ≥ 7 days → Open draft) · DECIDE (borderline → Decide, runs the screen).
- **Weekly targets:** Applications, Messages, Referral asks, New people, Prep hours as "n/target", monospace numbers.
- **Insight banner:** at most one sentence, only when the data supports it (TOD-3).
- **States:** empty → "Nothing due. Next scan at 13:00." with links to Discover and To contact; loading → skeleton rows.
- **Keyboard:** no session mode for now (UX-D20); revisit later.

### 4.2 Jobs › Discover (DIS-1…8)

- **Purpose:** what the scan found, sorted for free; spend only on what the user picks.
- **Sub-tabs with counts:** Discover · In progress · Applied · Board view · Companies.
- **Scan status strip:** "Morning scan done 7:04" (or "Scan done just now"); "214 companies · 6 boards"; "126 seen → 46 new → 18 passed filters"; "5 closed postings dropped"; "$0.00"; "Next scan 13:00"; **Scan now**.
- **Results:** three collapsible groups: **Worth a look** (open), **Maybe** (open), **Skip** (collapsed, "kept so you can overrule"). Row: title; company · location · tier · source; freshness chip (green if < 24 h); one signal chip (warm path purple, repost or above band warning); **Evaluate**; **Skip**.
- **Side panels:** **Why didn't I see…?** (count filtered this scan, breakdown by reason, "Show filtered"); **Board health** (each failing board: name, reason, status chip Not responding / Retrying… / Working, **Retry**; **Retry all** in the panel header; after a retry that still fails because the board moved, **Update board link**, which relinks and rescans) (UX-D7).
- **Actions above the results:** **Evaluate all N worth a look · est. $X** (shown when the Worth a look group has jobs; $0.01 each on the cheap model) and **Paste a LinkedIn job alert**.
- **Evaluate:** opens the job at Decide after the cheap screen ("Screened for $0.01" toast). Evaluate all screens every Worth a look job, moves them to In progress, and adds the cost to the spend strip; nothing is spent before the click (DIS-7).
- **Paste a LinkedIn job alert (DIS-8):** panel with one text box ("The alert email, as you received it") → **Add jobs to Discover** · Cancel · "No Google account needed · $0.00". New jobs land in Worth a look with source "LinkedIn alert"; jobs already tracked are not added twice (toast: "2 jobs added · 1 already tracked").
- **States:** no new results → "No new postings since 7:04. Next scan 13:00."; scan running → status strip shows progress; scan failed → strip turns warning with the reason and Retry.

### 4.3 Jobs › In progress / Applied

- List rows: title, company · location, a chip ("Next: Prepare", "Applied · day 8", "Screen"), **Open** (goes to the job at its next step, or Follow up when applied).
- Empty: "Nothing yet. Evaluate a job in Discover."

### 4.3a Jobs › Board view (JOB-2)

- Secondary sub-tab. Columns: In progress · Applied · Screen · Interview · Offer · Rejected · Skipped, each with a count; the columns scroll sideways inside the page.
- Card: title, company, and an outcome chip when there is one ("Offer · accepted", "Rejected after screen"); a **Move to** menu, which works on phone as well as desktop (UX-D27). Drag and drop may be added on desktop later; it uses the same rules.
- Moving to **Rejected** asks "Rejected from?" (no screen · after screen · after interview). Moving to **Offer** asks "Offer outcome?" (pending · accepted · declined). The outcome feeds Insights (rejections by stage, funnel). Moves use the existing career-OS transition rules.

### 4.4 Jobs › Companies (CMP-1…3)

- Table: Company · Tier (A / B / C select) · Open roles · People you know · Board (provider + health). Wide tables scroll inside their panel.
- **Add companies (CMP-2):** paste company names (one per line) → **Find job boards** → preview: each name with the board found (provider, open roles) or "No public job board found" (add a careers URL instead) → **Add N to tracked companies** (default tier B; tier editable in the table).
- **Suggested companies (CMP-3):** two lists, each row with **Add** and **Dismiss**: "Seen by your scans, not tracked" (company, roles seen, where) and "Recently funded" (company, round, date). Adding a funded company can also fire campaign triggers for saved people there.

### 4.5 Job page (JOB-1, DEC-*, PRE-*, RCH-*, APP-1, FUP-1)

**Header:** back link "‹ Jobs"; title; company · location · posted age · source. **Stepper:** 1 Decide · 2 Prepare · 3 Reach · 4 Apply · 5 Follow up, each "Done / Now / —".

**Decide (DEC-1, DEC-2).** Five decision tiles: Eligibility ("Pass · 4/4" + gates summary), Capability (range + main gap), Preference, Access (Cold/Warm + people count; warning tint), Action (ink tile: "Apply now · tailored" or "Apply · base resume" + posted age). **Suggestion panel** (yellow shadow): "Suggested: Tier A · tailor a resume" or "Suggested: Tier B · quick apply with a base resume", chip "Your Tier A rule", one sentence of reason (fit range and gap, posting age, contact or none), and a **Base resume** select listing the general resumes in Twin › `02_Resume_System/General_Resume` (preselected by lane: research roles get the research resume); note "The rule is in Settings › Targets and caps. You can always choose the other option." Buttons: **Tailor resume (Tier A)**, **Quick apply with base resume (Tier B · $0)**, **Skip this job**; the suggested one is primary and ends with "· suggested" (UX-D28).

**Prepare (PRE-1…6).**
- **Tier B (base resume):** panel "Base resume attached", chip "Tier B · $0", the file name and its Twin path, "used as it is, no tailoring for this job"; **Continue to Reach** (primary) and **Tailor instead (Tier A) · est. $0.30**.
- Before building: panel "Build the tailored resume", one sentence on what is read and checked, progress bar, **Build resume · est. $0.30**.
- **Truth view** (main column): legend "green traced · blue reworded · red no source". Traced bullet: green tint. Reworded bullet: blue tint, keyword in bold, and a source box: file name, a word diff (old struck through, new in green), "Wording only · number unchanged · keyword added". Untraceable bullet: red tint and border, "No source in your Master Resume or lane files. Download is blocked." and three buttons: **Remove line**, **Replace with closest true bullet**, **I have this experience**.
- **Contest panel** (opens below the bullets from either "I have this experience" or "Contest this gap"): fields "What did you do?" (textarea), "Where?" (select: Master Resume roles, projects, coursework, or "Not on my Master Resume yet"), "Proof link (optional)"; **Check against Master Resume**, Cancel. States: *checking* (progress); *match found* (green border, the matching Master Resume line, "uses your wording; any number must appear in that line", **Update resume**, Edit); *not in Master Resume* (warning border, the new fact shown as a "+" addition with section, "added by you today" and proof, **Add to Master Resume and update resume**, Edit wording). After either confirm, the red line becomes a traced line whose source reads "Master_Resume.md › [section] · existing line" or "· added by you today"; score and keyword % update; download unlocks (PB-D14, UX-D6).
- **Side column:** Score panel (score, "1 page · 97% full · keywords 84%", truth status line, **Download PDF** disabled with "(blocked)" while any line is red). **Honest gaps** (each gap with a plain suggestion, **Contest this gap**; after a contest: "None open"). **Cover letter (PRE-6)**: "Only on request. Up to 250 words, same truth check as the resume." and **Write a cover letter · est. $0.02**; the draft then shows in a draft box with "96 / 250 words · every claim traced" and **Copy**. **Application questions**: count; each question with its drafted answer; **Ask for a change** opens "What should change?" + **Update answer** + note "New experience you mention goes through the same Master Resume check"; an updated answer shows "Updated · every claim checked against your Master Resume" (UX-D7).

**Reach (RCH-1, RCH-2).** "People for this job" with the company-type advice line; each suggested person: name or role, why (warm path first), **Draft note**. Draft box: message, "212 / 300 characters · only verified facts", **Copy**, **I sent it** (primary). Side: "Search LinkedIn" with the search string and "Opens a LinkedIn search in a new tab. Nothing is scraped."

**Apply (APP-1).** Panel "Fill the application" with chip "Stops before Submit"; line on the knock-out check result; a grid of form fields that fill one by one (filled = green border, needs you = warning tint, e.g. demographic questions); then "Filled 7 of 8. Review it, answer the flagged field, and click Submit on the site yourself." and **I submitted it**. In the product this runs in the extension on the real form tab, in the user's own signed-in Chrome; the web page mirrors progress (UX-D16).

**Follow up (FUP-1).** "Applied on day N. If there's no reply, a short email to the hiring manager is due on day N+7." Before Apply: "Available after you apply."

### 4.6 People (PPL-1…4)

- **Left column:** **To contact · N** button (primary when active); Campaigns list (name · N due); Everyone list (name · company); "Your LinkedIn connections" panel: one sentence on the export, **Import Connections.csv** (after import: "Imported · N matches", disabled).
- **To contact (home):** title, "jobs and campaigns together · most urgent first"; table: Person · For (chip: "Job · title" or purple "Campaign · name") · What's due · Last contacted ("Never" muted) · action (**Find & draft** for job rows → opens that job's Reach step; **Open** for people). Footnote: daily cap applies to new connection notes only (UX-D9).
- **Person page:** name, title · company; chips (status, campaign, source); primary action by state (**Contact now**, **Copy reply**, **Copy referral ask**); tiles: Your notes · Last contacted · Next; draft box when a message is due; Timeline (one row per event).
- **Statuses shown:** Later (purple), Ready · note drafted, Note sent, Connected, Replied (green), Woken: job opened (warning), In your connections.
- **Import result:** toast "N connections read · M work at companies you track · warm paths added"; matched person opens; the job at that company shows "You know 1".

### 4.7 Campaign (CAM-1…6)

- **Header:** back "‹ People"; tag "CAMPAIGN · NO JOB"; name; goal sentence.
- **Add people panel:** four tiles: Upload a list (CSV or Connections.csv; match columns, preview, import) · Paste profile links · Save from LinkedIn (extension or phone share) · Add by hand.
- **People table:** Person (+ company) · Why them · Status · Last contacted · When · Source · Tags (UX-D8, UX-D15). Filter by status and by tag. Tags are free text (alumni, ex-Deloitte, founder…).
- **Side:** "“Later” wakes up when…" (date you pick; a job opens at their company; their company raises money; you mark yourself ready) · Sequence (D0 note no ask · D+2 one easy question · D+30 stay in touch · Job → ask for a referral) · Guardrails (daily cap 5, you send every message, only what you can see is saved).
- **Trigger behaviour:** when a trigger fires, the person's status becomes "Woken", the When column names the cause ("Job opened: AI Engineer"), a referral-ask draft is ready, and a LATER → NOW item appears on Today.

### 4.8 Interviews (INT-1…4, PB-D15)

- **No generic prep** (UX-D10).
- **Active process panel:** company · role; **+ Add round**; stage bar (Applied → Recruiter screen → Technical → Onsite / final → Offer). At Offer, record accepted / declined (UX-D14).
- **Add round form:** Stage (recruiter screen, online assessment, take-home, technical, hiring manager, onsite / final, other) · Date and time · Format · Interviewer(s); **Add round**, Cancel. No date → "To schedule" (UX-D12).
- **Round card:** "Round N · stage", date · format · interviewer; status chip (Scheduled / Recorded / To schedule); **Delete** → inline "Delete this round?" Delete / Keep. Scheduled round (accent border) shows the record form: What did they ask? · Insights and details (team, process, people, anything useful later) · How it went (Went well / Mixed / Went badly) · Next step they mentioned · **Record this round**. Recorded round shows the four answers as tiles. A next step naming a technical round adds that round as "To schedule".
- **Side:** Past interview processes (company · role, stages reached, outcome) · Across all your interviews (recurring questions and rough spots with counts, "Built from what you record after each round").
- **Empty:** "No active interviews. When a reply is an invite, the job moves to Screen and its first round appears here."

### 4.9 Insights (INS-1…4)

- Eight panels, all using the green section colour:
  - **Funnel, last 30 days** (Applied, Screen, Interview, Offer as bars) with one plain-language reading (INS-1).
  - **Screen rate by access** (Cold, Contact replied, Referred), "Tells you how to split next week's hours" (INS-2).
  - **Screen rate by lane** (INS-2).
  - **Rejections by stage**: No screen (fix: access and timing) · After screen (fix: pitch, assessments) · After interview (fix: technical depth); counts include outcomes set on the board (INS-1).
  - **Screen rate by source**: Company boards · LinkedIn alert · HN Who's hiring · Built In (INS-2).
  - **Days from posting to apply**: 0–2 · 3–7 · 8+ days, "Applying in the first two days is worth protecting" (INS-2).
  - **Patterns and skill gaps**: most common blocker in skipped roles, what roles rejected without a screen had in common, interview rough spots (INS-4).
  - **Do scores predict outcomes?** (advisory sentence, INS-3).
- Rule: a rate is hidden until its group has 20 applications ("not enough data yet"). Screen rate by tier is in the brief (INS-2) and uses the same bar panel; the demo does not draw it separately.

### 4.10 Memory (MEM-1…3)

- **Sync bar:** "In sync with Twin" dot, "Last read 7:04 today · 24 files", drift warning line, **Review drift** (proposes fixing the lane file; the Master Resume wins).
- **Left:** groups Facts about you · Role lanes · Rules · Proof · Networking · Built by the app; each file as a link.
- **File view:** name, Twin path (monospace), purpose, "Used by: …", contents, **Edit** (saves back to Twin), **History**. A fact added through a contest appears highlighted as an addition.
- **Recent changes:** date · file · what changed (and whether from Twin or the app).

### 4.11 Extension popup (CAP-1…3)

- **One popup, two tabs: Job | Person** (segmented control). Opens on the tab matching the page ("Greenhouse posting detected" / "LinkedIn profile detected"); one click switches (UX-D2).
- **Job tab:** editable Role title, Company, Location, Posted (date), Job description; note "Salary, work mode, posted time and URL are editable too"; instant check line (gates, capability, people you know, duplicate); **Save to Jobs** (UX-D1).
- **Person tab:** editable Name, Title, Company; **Add to** (Campaign: [name] · A job · Just save for later); **Contact when** (When a job opens at their company · Now · On a date… · When I mark ready); **Why them / where you met**; **Save person** (purple); "Saves only what is visible on this page".
- **Add by hand (CAP-3):** **Add by hand (no page)** clears the fields and the header reads "No page · adding by hand"; works on both tabs; **Use the page instead** returns to the detected page.
- **Close:** Close link and Escape.

### 4.11a Paste a reply (FUP-2)

- **Opened from:** "Paste a reply" on Today (next to "+ Save job or person"), on a job's Follow up step, and later from the Applied list.
- **Input:** one large text box ("include From and Subject if you have them"), a checkbox for an attached calendar invite (.ics), **Classify** ("runs locally · $0.00"). The demo offers sample emails: rejection, interview invite, assessment request, auto-confirmation, offer.
- **Result:** two tiles. **Matched to** shows the company and role, or "not marked applied yet". With no match, it shows "Which application is this?" and a job picker. **Classified as** shows the class (Interview invite · Responded · Needs action · Rejected · Offer · Auto-confirmation · Noise) with the phrase that decided it ("because it says …").
- **Suggested changes** (bulleted, specific):
  - Rejected → move to Rejected with the stage and stop follow-ups.
  - Interview invite → move to Screen and create the process with round 1, using the date, time and link from the .ics.
  - Needs action → task on Today with the deadline from the email.
  - Auto-confirmation → note "received", keep the day-7 follow-up, and mark Applied if it wasn't.
  - Offer → move to Offer and record the decision deadline.
  - Responded → add to the timeline with a reply draft.
  - Noise → nothing.
- **Contact capture:** when a person signed the email, a checked box offers "Save [name] ([title]) to People, linked to [company]".
- **Confirm changes** (primary) · Back · "Nothing changes until you confirm". After confirming, a toast names the change and the app goes to where it landed (Interviews for an invite, Today for a task, Jobs › Applied otherwise).
- **Today:** a NEEDS ACTION item shows the task, its due date and a Done button.

### 4.12 Settings (SET-1…3)

Opened from the header **Settings** button (desktop) or More › Settings (phone). Note "Sample values. Saved on this computer." Four panels, then **Save settings** (toast "Settings saved").
- **Models and spend (SET-1):** a model per step: Screening, Company research, Application kit, Resume writing, Truth audit, Outreach and answers; each a select of "Haiku 5.5 · cheap" / "Opus 5.5 · strong" (defaults: Opus for Resume writing and Truth audit, Haiku for the rest). Monthly AI spend cap (USD, default 15): "Generation stops, and says so, when the cap is reached."
- **Scan (SET-2):** Scan times (07:00, 13:00); Titles to include; Titles to exclude (Senior, Sr, Staff, Principal, Lead, Manager, Director); Location (United States, US remote); Your years of experience; Roles above your band (**Label them** / Hide them). Line: "214 tracked companies · 6 job boards · edit them in Jobs › Companies."
- **Targets and caps (SET-3):** Applications / week 12 · Messages / week 30 · Referral asks / week 4 · New people / week 8 · Prep hours / week 20 · New notes / day (cap) 5 · Follow up after (days) 7; "Tier A (tailored resume) when": "Fit 70+ and posted under 72 h, or you know someone there" / "Always ask me".
- **Twin and developer:** Twin folder path ("Every step reads your facts and rules from here. View and edit them in Memory."); checkbox **Show "Under the hood" labels** (developer setting, off by default, UX-D21).
- **Developer: runs and tuning (OBS-6, OBS-7):** a collapsed panel below the four, "off by default · everything stays on this computer". Contents: **Recent model calls** table (Time · Step · Prompt with version, e.g. `resume@v12` · Model · Tokens in / out, cached shown · Cost · What you did: Accepted / Edited 2 lines / 1 line had no source / Copied as-is); **Prompt versions** for one step side by side with counts (used as-is %, truth-check fails %, average cost); **Where you overrode a suggestion** (e.g. "you chose A when B was suggested 4×, all at Tier A companies. Consider adding company tier to the rule"); **Errors this week**; **Export runs (JSONL)** and **Replay N saved cases · est. $X** ("Replays only when you click · counts toward the monthly cap"). In the product, opening a run shows its prompt, response, cost and linked feedback. The data behind it (OBS-1…5) is recorded in the background on every screen.

## 5. Key flows

1. **Morning:** Today → SCAN row → Discover → Evaluate a fresh Tier A job → Decide → Tailor resume.
2. **Truthful resume:** Prepare → Build resume → red line → I have this experience → check → Update resume (or Add to Master Resume) → Download PDF.
3. **Apply with access:** Reach → Draft note → Copy → I sent it → Apply → Fill the form → answer flagged field on the site → Submit on the site → I submitted it → follow-up scheduled.
4. **Save a person for later:** LinkedIn profile → extension Person tab → Add to campaign, Contact when "a job opens there" → Save → appears as Later in the campaign.
5. **Trigger fires:** scan finds a role at that person's company → person Woken → LATER → NOW on Today → person page → Copy referral ask → status Note sent, Last contacted Today.
6. **Reply to interview:** Today INVITE → Review → job moves to Screen, process created → after the call, Record this round → next round added → patterns update.
7. **Board failing:** Discover → Board health → Retry → still failing → Update board link → rescan.
8. **Warm paths:** People → Import Connections.csv → matches at tracked companies → jobs show "You know 1" → Reach suggests them first.
9. **LinkedIn alert:** Discover → Paste a LinkedIn job alert → Add jobs to Discover → Evaluate all.
10. **Board move:** Jobs › Board view → Move to Rejected → "after screen" → Insights › Rejections by stage counts it.
11. **Reply pasted:** Today → Paste a reply → Classify → Confirm changes → lands on Interviews, Today or Jobs › Applied.

## 6. Visual system — "retro comic + highlighters" (UX-D25)

**Feel:** bold and energetic, monochrome base, retro comic-book shapes, colourful highlighters, built to be easy to scan for an ADHD brain. Not a generic AI-website look: no cream backgrounds, gradients, glows, emoji, or default AI-site fonts.

**Colour means the same thing everywhere** (the main ADHD aid):

| Highlighter | Hex | Meaning |
|---|---|---|
| Yellow | #FFE94D | Today / do this now / primary buttons / current step |
| Blue | #8FD3FF | Jobs, scans, discovery; reworded resume lines |
| Pink | #FF9AD5 | People, outreach, campaigns |
| Purple | #C9AAFF | Interviews |
| Green | #8CF0A8 | Done, traced, verified, applied |
| Orange | #FFB45C | Needs you: replies, deadlines, warnings, Memory |
| Red | #FF8080 | Blocked: no source, destructive actions |

Each main section has its colour: the navigation item fills with it, the page title gets a highlighter stroke of it, and charts use it. Text on any highlighter is always ink (#111) in both themes.

**Base:** light — white ground and panels, ink #111 text and outlines, rules #D4D4D4. Dark — #121212 ground, #1C1C1C panels, #F2F2F2 outlines and shadows, #F5F5F5 text; highlighters keep the same values. Text-only status colours have darker light-mode versions for contrast (green #0A7331, orange #A84700, red #B81717, pink #A3106F, link blue #0B57D0) and lighter dark-mode versions.

**Shapes (retro comic):** square corners; 2 px ink outlines on panels, rows, buttons, inputs and chips; hard offset shadows (4 px on panels, 3 px on buttons and rows, 6 px on popups) with no blur. Buttons press in on click (they move 3 px and the shadow disappears). Dashed outlines mark secondary boxes (sources, drafts, developer labels).

**Type:** headings in **Young Serif** (retro serif) at 30 px page / 19 px section (25 px page on phone), "confident but compact"; body in **Atkinson Hyperlegible** 15 px (designed for legibility); numbers, tags, paths and labels in **IBM Plex Mono**. Page titles carry a highlighter stroke (light: across the lower half of the text; dark: a low underline stroke so white text stays readable).

**Signature elements:** the logo: "twin" in Young Serif on a yellow sticker (2 px outline, hard shadow), in the header and the extension popup; tags as outlined monospace stickers; the guided tour as a yellow sticky note; toasts as ink blocks with a section-colour shadow.

**Theme switch (UX-D17):** System (default) · Light · Dark in the header's second row, remembered on the device; the design is equally finished in both.

## 7. Accessibility and responsive

- Real buttons, links and labelled inputs; visible focus ring; Escape closes the popup.
- Text contrast at least 4.5:1 in both themes; status never by colour alone.
- Controls at least 40 px tall (44 px for primary actions).
- Phone width (~400 px): a **bottom tab bar** replaces the top navigation (Today · Jobs · People · Interviews · More → Insights, Memory, Settings), each tab with its colour square; the tour card starts collapsed and sits above the bar; the header Settings button is hidden; the board view scrolls sideways; rows stack; tables scroll inside their panel; the stepper scrolls sideways; Today, To contact and the person page must be fully usable (outreach is often sent from the phone, UX-P10).
- Respects reduced motion (no animated progress fill).

## 8. Copy rules

Plain sentences from the user's side: "Download PDF (blocked)", "I sent it", "I submitted it", "Nothing is spent until you decide". Toasts say what happened. Errors say what went wrong and what to do ("2 company boards not responding · Retry"). Never claim a message was sent or a form submitted.

## 9. Demo-only elements (not product features)

- **Guided tour** (15 steps, bottom-right yellow note: Your morning · Discover · Decide · Prepare · Reach · Apply · Follow up · Board view · Save a person for later · A campaign with no job · A trigger fires · A reply becomes an interview · Interviews · Insights · Settings) and simulated data.
- **"Under the hood" labels** (which code each part comes from: career-ops file or career-OS module) are switched on in Settings › Twin and developer. In the product this stays as a developer setting, off by default (UX-D21).
- **Simulation buttons:** "Skip ahead 7 days", "Simulate: Northbeam posts a job", "Upload sample CSV", "Add a pasted link", sample emails in Paste a reply, the sample LinkedIn alert.
- **Saved copy:** the demo is saved as `docs/design/career-os-demo.html` (opens in any browser, no install) and in the CareerOS project as `claude/career-os-demo.html` (UX-D26).
- **Sample data:** companies marked "(sample)", bracketed placeholders for names and facts, illustrative numbers in Insights.

## 10. Feature coverage matrix

| Brief feature | Screen | In demo |
|---|---|---|
| CAP-1, CAP-2, CAP-3 | 4.11 Popup | yes (CAP-3 via "Add by hand (no page)") |
| TOD-1, TOD-2, TOD-3, TOD-4 | 4.1 Today, header | yes |
| DIS-1…8 | 4.2 Discover | yes |
| CMP-1…3 | 4.4 Companies | yes |
| JOB-1, DEC-1, DEC-2 | 4.5 Decide | yes |
| JOB-2 | 4.3a Board view, 4.8 stage bar | yes |
| PRE-1…6 | 4.5 Prepare | yes |
| RCH-1, RCH-2 | 4.5 Reach | yes |
| APP-1 | 4.5 Apply | yes (simulated) |
| FUP-1 | 4.5 Follow up, 4.1 Today | yes |
| FUP-2 | 4.11a Paste a reply, 4.1 Today, 4.8 | yes |
| PPL-1…4 | 4.6 People | yes |
| CAM-1…6 | 4.7 Campaign | yes |
| INT-1…4 | 4.8 Interviews | yes |
| INS-1…4 | 4.9 Insights | yes (sample numbers; tier rate not drawn separately) |
| MEM-1…3 | 4.10 Memory | yes |
| SET-1…3 | 4.12 Settings | yes |
| OBS-1…5 | background on every screen; shown in 4.12 Developer | yes (sample rows) |
| OBS-6, OBS-7 | 4.12 Developer: runs and tuning | yes (sample data) |

## 11. Open questions (parked; to ask Priya later)

**Resolved 2026-11-04:** campaign fields (tags added, UX-D15), board view (kept, UX-D14), where form filling runs (extension, UX-D16).

**Resolved 2026-11-05:** navigation (UX-D18), phone (UX-D19), keyboard mode (UX-D20), Under the hood (UX-D21), demo additions (UX-D22), people in several campaigns (UX-D23). Every brief feature is now in the demo (UX-D26).

**Still open:** none.

---

## Appendix A — Decision log

| ID | Date | Decision | Source | Screen(s) |
|---|---|---|---|---|
| UX-D1 | 2026-11-04 | Capture popup keeps every captured field editable (title, company, location, work mode, salary min/max, posted date and time, URL, full JD); missing fields empty and fillable. | Canvas comment | 4.11 |
| UX-D2 | 2026-11-04 | One popup with a Job / Person tab switch; opens on the matching tab. | Canvas comment | 4.11 |
| UX-D3 | 2026-11-04 | Networking campaigns without a job get their own UI: upload list, add one person, save/share a LinkedIn profile; park to contact later. | Message 19:29 | 4.6, 4.7, 4.11 |
| UX-D4 | 2026-11-04 | Job scan results get a place in the UI, built on career-ops. | Message 19:51 | 4.2 |
| UX-D5 | 2026-11-04 | Show the UX as a clickable demo of the flow instead of static designs; canvas kept as reference. | Message 19:54 | all |
| UX-D6 | 2026-11-04 | Contest a gap from Honest gaps: experience + where + optional proof → checked against cached Master Resume → update from existing line, or add a confirmed new fact → resume updates, download unlocks. | Demo comment | 4.5 Prepare |
| UX-D7 | 2026-11-04 | Board health: Retry per board, Retry all, Update board link. Application answers changeable by request. Red resume line contestable in place. | Demo comments | 4.2, 4.5 |
| UX-D8 | 2026-11-04 | Contacts show Last contacted (date + how long ago, or "Never"), in the campaign table and person page; updates on "I sent it". | Demo comment | 4.6, 4.7 |
| UX-D9 | 2026-11-04 | People opens on a To contact queue across jobs and campaigns, ranked by urgency; job rows open Reach. Connections.csv import keeps only matches at tracked companies and marks warm paths. | Demo comments | 4.6 |
| UX-D10 | 2026-11-04 | No generic interview prep; Interviews records processes, rounds, what was asked, insights, how it went, next step; patterns across interviews. | Demo comment | 4.8 |
| UX-D11 | 2026-11-04 | Memory tab for viewing the Twin: sync and drift, grouped files, file view with Edit and History, recent changes. | Demo comment | 4.10 |
| UX-D12 | 2026-11-04 | Interview rounds can be added (stage, date/time, format, interviewers; no date = To schedule) and deleted with inline confirm. | Demo comment | 4.8 |
| UX-D13 | 2026-11-04 | This spec is matched to the demo and to product-brief feature IDs; the demo is the primary reference. | Message 20:30 | all |
| UX-D14 | 2026-11-04 | Keep a kanban Board view as a secondary Jobs sub-tab; pipeline includes an Offer stage (accepted / declined). | Brief review (PB-D21, PB-D27) | 4.3a, 4.8 |
| UX-D15 | 2026-11-04 | Campaign people have free Tags, shown as a column and filter. | Brief review (PB-D26) | 4.7 |
| UX-D16 | 2026-11-04 | Form filling runs in the extension on the real form tab; the web page mirrors progress. | Brief review (PB-D23) | 4.5 Apply |
| UX-D17 | 2026-11-05 | Light and dark mode with a header switch: System (default, follows the device) · Light · Dark, remembered on the device; applies to the web UI and the extension popup. | Message 2026-11-05 | all, §6 |
| UX-D18 | 2026-11-05 | Navigation confirmed: Today · Jobs · People · Interviews · Insights · Memory; Settings from the header. | Open-question review | all |
| UX-D19 | 2026-11-05 | Phone: responsive web first (Today, To contact, person page fully usable at phone width); phone share-from-LinkedIn later. | Open-question review | §7 |
| UX-D20 | 2026-11-05 | No keyboard session mode on Today for now. | Open-question review | 4.1 |
| UX-D21 | 2026-11-05 | Keep "Under the hood" as a developer setting, off by default. | Open-question review | §9, Settings |
| UX-D22 | 2026-11-05 | Add to the demo before final: Companies › add companies by name and suggested companies. | Open-question review | 4.4 |
| UX-D23 | 2026-11-05 | A person can appear in several campaigns (PB-D30). | Open-question review | 4.6, 4.7 |
| UX-D24 | 2026-11-05 | Show the paste-a-reply flow in the demo: paste or load a sample email → match to a job → classify with the deciding phrase → suggested changes → save the sender as a contact → confirm. | Message 2026-11-05 | 4.11a |
| UX-D25 | 2026-11-05 | Redesign the feel: bold and energetic, monochrome base with all highlighter colours used as consistent meaning (ADHD-friendly), retro comic-book shapes (square corners, thick outlines, hard shadows, press-in buttons), Young Serif headings with Atkinson Hyperlegible body, both themes designed equally, bottom tab bar on phone; avoid generic AI-website styling. | Messages 2026-11-05 10:04–10:08 | §6, §7, all screens |
| UX-D26 | 2026-11-05 | Every remaining brief feature is shown in the demo: Board view (JOB-2), Evaluate all and LinkedIn alert import (DIS-7, DIS-8), cover letter on request (PRE-6), all Insights panels (INS-1…4), Settings (SET-1…3), Add by hand in the popup (CAP-3). The demo (version 16) is saved for reference in `docs/design/career-os-demo.html` and in the CareerOS project. | Message 2026-11-05 10:17 | 4.2, 4.3a, 4.5, 4.9, 4.11, 4.12, §9 |
| UX-D27 | 2026-11-05 | Board cards move with a "Move to" menu (works on phone); drag on desktop is optional later. Settings gets a header button (More on phone); "Under the hood" moves from a header toggle into Settings. | Demo build 2026-11-05 | 4.3a, 4.12, §2, §9 |
| UX-D28 | 2026-11-05 | Decide shows a suggested tier with its reason (from the Tier A rule) and makes that button primary; Tier B picks a general resume from Twin › General_Resume; Prepare shows the attached base resume with "Tailor instead". | Demo comment | 4.5 Decide, Prepare |
| UX-D29 | 2026-11-05 | Product renamed to **twin**: logo, page title and in-app copy say twin; labels that name code (Under the hood) still say career-OS, which stays the codebase and repo name. | Message 2026-11-05 10:35–10:36 | §6, header, popup |
| UX-D30 | 2026-11-05 | Settings gets a collapsed "Developer: runs and tuning" panel (model calls with prompt versions, version comparison, overrides, errors, export, replay); off by default in the product. | Message 2026-11-05 10:45 | 4.12, §2 |

**Earlier proposals, built into the demo and confirmed by UX-D18 (navigation) and UX-D22 (demo review):** UX-P1 intent-based navigation (now with Memory), UX-P2 ranked Today queue (keyboard mode dropped, UX-D20), UX-P3 five-step job page, UX-P4 truth view, UX-P5 People as a contact list, UX-P6 campaign page, UX-P8 status strip, UX-P9 visual system (§6, restyled by UX-D25), UX-P10 phone width, UX-P11 Discover, UX-P12 scan line on Today.

**Superseded:** UX-P7 interview prep (by UX-D10); v1 three-column Today (by the ranked queue); two side-by-side popups (by UX-D2); canvas v2 screens where they differ from the demo (by UX-D5, UX-D13).
