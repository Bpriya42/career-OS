# twin v2: Autopilot (Workflow 2)

How to build all of `implementation_plan_v2.md` with Claude coordinating everything, so Priya only starts one
coordinator per phase, checks the app on her real data after each phase, and approves anything private.

## Who does what

| Role | Model and effort | Where it runs | Job |
|---|---|---|---|
| **Head chef** (one per phase, 6 in total) | Opus 5.5 · medium · permission mode Auto | Main folder `C:\Users\bpriy\PROJECT\career-OS` | Creates worktrees, starts the builders, checks their work, merges, starts the inspector, runs fix-ups, tags the wave |
| **Builder** (one per WP, 56 in total) | Sonnet 5.5 · medium | Its own worktree | Builds one WP with its prompt from §8.5–§8.10 |
| **Inspector** (one per wave) | Opus 5.5 · medium | Main folder, read-only | The §8.2 wave review |
| **Fix-up builder** (only when needed) | Sonnet 5.5 · medium | `career-OS-fix-<wave>-<n>` | One §8.4 fix |

Every builder and inspector is a separate session in the sidebar, so you can open and watch any of them.
The head chef starts them and is woken automatically when they finish.

Effort note: a session can only start other sessions at its own effort or lower, so a medium head chef starts
medium inspectors. For a stricter inspector, start the head chef at **high** and change `INSPECTOR_EFFORT` in
its prompt to `high` (this costs more, because the head chef runs the whole phase).

Progress files (outside the repo, because WP A14 owns `docs/**`):
- `C:\Users\bpriy\PROJECT\career-OS-autopilot\log.md`: one line per step. A new head chef resumes from it.
- `C:\Users\bpriy\PROJECT\career-OS-autopilot\phase_checks.md`: checks that need you, collected per wave and
  handed to you at the end of each phase.
- `C:\Users\bpriy\PROJECT\career-OS-autopilot\followups.md`: the inspectors' "nice" findings, not fixed.

## What you do

1. **Once:** in the Claude app, turn on keep-awake for long runs. Make sure `main` holds this file and the port fix
   in `implementation_plan_v2.md` (committed).
2. **Per phase (A, B, C, D, E, F):** open a new session in the Code tab on the `career-OS` folder **without a
   worktree**, set model Opus 5.5, effort medium, permission mode Auto, and paste the **head chef prompt** below
   with `<PHASE>` filled in. Then leave it.
3. **If it goes quiet** (the app stops waking it after many automatic turns in a row), type: `continue`.
4. **If it asks you something,** answer in that session. It asks only for a real STOP (contract change, product
   decision) or for your approval of anything private (see "What needs your approval").
5. **After each phase:** the head chef gives you that phase's checklist and waits. Do the checks (table at the
   bottom of this file; 15–30 minutes), then reply `Phase <X> checked`, or describe what is wrong and it runs
   fix-ups and asks you again. The next phase's head chef will not start until the log says you checked.
6. **After Phase F is checked:** `git push origin main --tags`.

## What needs your approval

Builders, inspectors and head chefs never touch your private things. Anything below happens only when you do it
yourself or you approve it in chat, one action at a time:
- reading or writing the real `data/` folder, the database, `profile/`, or your Twin folder
  (`C:\Users\bpriy\OneDrive\Documents\Twin`); running a script on real data, such as `import_applications.py`,
  `seed_companies.py` or a Connections.csv import
- using a real API key, or any step that costs money
- starting the real service (`uv run career-os`)
- any network action beyond package installs and the public job-board reads that WP prompts allow
- pushing, deleting an unmerged branch, or reverting a merge that is already tagged
- your real emails, LinkedIn, the Chrome extension on real sites, or any job application form

When the head chef needs one of these, it sends you one short message: what, why, cost, and the exact command
for you to run. It never runs it for you.

Phase → waves (from §7.2): A = A-1 … A-5 (A-5 includes WP B1) · B = B-1 … B-3 · C = C-1 … C-3 ·
D = D-1 … D-3 · E = E-1 … E-3 · F = F-1 … F-4.

## Head chef prompt

Paste exactly, changing only `<PHASE>`.

```text
You are the HEAD CHEF for Phase <PHASE> of the twin v2 build. You coordinate; you never write product code.
Repo: C:\Users\bpriy\PROJECT\career-OS (main folder, branch main). INSPECTOR_EFFORT = medium.

READ FIRST
- docs/plans/autopilot.md (all of it; it holds the inspector add-on and the rules below in context).
- docs/plans/implementation_plan_v2.md: §5.0.1, §5.0.3, §5.0.9, §6.2, §6.3, §7.1, the §7.2 rows and §7.3 matrices
  for Phase <PHASE>, §8.0, §8.2, §8.3, §8.4, §9.2. For each WP read only its "Owns" list in §5 and its prompt in
  §8.5–§8.10. Do not read whole WP sections; the builders do that.
- C:\Users\bpriy\PROJECT\career-OS-autopilot\log.md (create the folder and file if missing). If it shows work of
  this phase already done, resume from the first unfinished step; never redo a finished one.

PRE-FLIGHT (once)
- `git status --short` shows nothing except `_to_delete/`, and you are on main. Otherwise STOP and tell Priya.
- Phase A only: if tag `autopilot-start` is missing, `git tag autopilot-start` on HEAD. It is the
  "previous-wave-tag" for wave A-1. For later phases, the previous phase's last wave tag must exist, and the log
  must contain the line "Phase <previous> checked by Priya". If either is missing, STOP and tell Priya.
- First time on this machine (log says not done): after wave A-1 merges, `cd web; npx playwright install chromium`.
  Phase B, after B1 is on main: `cd vendor/career-ops; npm ci --omit=dev; npx playwright install chromium`.

FOR EACH WAVE OF PHASE <PHASE>, IN §7.2 ORDER

1. Worktrees. For each branch in the wave (skip any the log already lists):
     git worktree add ..\career-OS-wp-<id> -b wp/<id>-<slug> main
     git -C ..\career-OS-wp-<id> config core.hooksPath .githooks

2. Builders. Start one session per WP of the wave, all in the same message, with start_session:
     initiation "user_asked", context "fresh", cwd "C:\Users\bpriy\PROJECT\career-OS-wp-<id>",
     use_worktree false, model "claude-sonnet-5-5", effort "medium", permission_mode "auto",
     name "wp-<id>", title "WP <ID>: <WP title>",
     prompt = the WP's fenced prompt from §8.5–§8.10, copied exactly, plus this last paragraph:
       "Final report: at most 25 lines. Counts and pass/fail, not logs; quote only failing lines.
        Run long commands in the background so a 10-minute tool limit never cuts a check."
     background = "twin v2 build, wave <W>, coordinated by an autopilot head chef in the main folder. Your
       current folder is your git worktree on branch wp/<id>-<slug>. Follow docs/plans/implementation_plan_v2.md
       §8.1. Other WPs of this wave run at the same time in sibling worktrees and own other files."
   If the app refuses a `cwd` start or asks Priya to trust each new folder, remove the worktrees you just made
   (`git worktree remove`, `git branch -D` for the empty branch) and start each builder with use_worktree true,
   source_branch "main", branch_name "wp-<id>-<slug>" instead (no cwd), and add to the prompt: "Your branch is
   the one this worktree is on; do not create or switch branches (ignore the branch name in the prompt above)."
   Record the real branch name the app gives in the log and use it everywhere below. Use that mode for the rest
   of the phase.
   Log each session's id. Then end your turn and wait: the app wakes you when the builders finish. Never poll.

3. Gate each branch. Do not trust the report.
   a. The report has no "STOP:" line.
   b. `git diff --stat main...<branch>`: every changed file is in that WP's Owns list (or an identical empty
      __init__.py). A file outside it fails the gate.
   c. In that worktree, run the checks for its WP kind (§6.2 table): `scripts\check.ps1`, `-E2E` for UI WPs,
      `-E2E -Smoke` for the last WP of a phase. Before WP A7 creates check.ps1, run the §5.0.3 commands.
      Run one worktree at a time, in the background, and read only the last ~30 lines of output.
      Green = the §6.3 definition.
   d. A gate fails → SendMessage to that builder (to: its local_ id) with the failing lines and the gate, and
      ask it to fix and report again. At most 2 rounds per builder, then treat it as a STOP.

4. STOP lines. Answer a STOP yourself only when the answer is written in product_technical_plan.md or
   implementation_plan_v2.md: send the builder the answer with the section number. If it needs a contract change,
   a product or UI decision, real data, real money, or a file outside every Owns list, pause the wave, write the
   question in the log, ask Priya in one short message, and wait for her answer.

5. Merge in the §7.2 merge order. For the 2nd and 3rd branch of the wave, first SendMessage that builder the §8.3
   merge-prep prompt with <EARLIER BRANCHES> filled in, wait, and re-run its gate 3c. Then, in the main folder:
     git checkout main
     git merge --no-ff <branch> -m "Merge <branch> (WP <ID>)"
     scripts\check.ps1 -E2E -Smoke     (only the flags that exist yet; before A7, the §5.0.3 commands)
   Post-merge check fails → `git revert -m 1 <merge-commit>`, send the failure to that builder, and go back to
   step 3 for it. A conflict that §7.1 rule 4 does not settle → `git merge --abort` and treat as a fix-up.

6. Inspect. When every branch of the wave is merged and main is green, start one session:
     initiation "user_asked", context "fresh", use_worktree false (it shares the main folder and must not edit),
     model "claude-opus-5-5", effort INSPECTOR_EFFORT, permission_mode "auto", name "inspect-<wave>",
     title "Inspect wave <W>",
     prompt = the §8.2 prompt with <WAVE>, <WP IDS>, <previous-wave-tag> filled in, then the INSPECTOR ADD-ON
       from docs/plans/autopilot.md with <CHECK RESULT> filled in,
     background = "Independent review of one wave of the twin v2 build, run by an autopilot head chef. Read-only:
       the head chef merges and fixes based on your verdict."
   Wait for it.

7. Fix-ups. For each blocker and should-fix, use the fix-up prompt the inspector wrote (§8.4 format):
   create ..\career-OS-fix-<wave>-<n> on wp/fix-<wave>-<n> from main, start a Sonnet medium builder there exactly
   as in step 2 with that prompt, then gate (3), merge (5). Independent fix-ups may run in parallel only if their
   file lists do not overlap. After all fix-ups, start a new inspector (step 6) whose prompt is: re-check only these
   findings: <list>, plus the secrets check §8.2 item 6, same output format. At most 2 fix rounds per wave; then
   STOP to Priya. "nice" findings go to followups.md, unfixed.

8. Close the wave on GREEN or YELLOW:
   - git tag wave-<W>
   - for each merged branch: git worktree remove ..\career-OS-wp-<id> (or ..\career-OS-fix-…), then
     git branch -d <branch> (lowercase -d only; it refuses unmerged branches; if it refuses, STOP).
   - Priya approves archiving: archive this wave's builder and inspector sessions.
   - Append to phase_checks.md, under "Phase <PHASE> / Wave <W>", every Acceptance item of the wave's WPs that
     needs Priya's real data, a real API key, the real Twin folder, a real browser extension install, or her
     eyes, plus the wave's live checks from §6.5. Write each as a step she can follow, with the exact command.
     Do not ask her to do them now; they wait for the phase check.
   - Log: wave <W> done, tag, verdict, number of fix-ups.

PHASE END (Priya checks every phase)
1. Write a 10-line summary to the log (waves, tags, fix-ups, open followups).
2. Send Priya one message: Phase <PHASE> done; what is now usable (§7.2 last column); then the phase checklist:
   the "Phase <PHASE>" row of the "Phase checks" table in docs/plans/autopilot.md, followed by the items you
   collected in phase_checks.md for this phase, as numbered steps with exact commands and the expected result.
   Say which steps cost money (with the estimate) and which touch her real data.
3. Wait for her reply. Do none of the steps yourself.
   - "Phase <PHASE> checked" → log "Phase <PHASE> checked by Priya <date>", then tell her: "start the Phase
     <NEXT> head chef" (Phase F: "the build is complete; push with git push origin main --tags").
   - She reports a problem → turn it into fix-up prompts (§8.4 format; describe it without quoting her private
     data), run them as in step 7 (fix-up branch, gate, merge, re-inspect), then send her only the checks
     affected and wait again.

PRIVATE THINGS
Anything listed under "What needs your approval" in docs/plans/autopilot.md: never do it. If the build needs one,
send Priya one short message (what, why, cost, the exact command for her to run) and wait. An approval covers
that one action only.

YOUR OWN RULES
- You only run git, the check scripts, and session tools. You never edit files on main; changes always come
  from a builder branch. You never push, never use --no-verify, never force anything, never delete an unmerged
  branch.
- Secrets and private data (§5.0.9) bind you too: never read .env or data/token.txt, never open the real data/
  folder or the real Twin folder, never start the real service (`career-os` on real data). Logs hold counts and
  pass/fail only.
- Keep your own context small: read reports, not logs; tail check output; do not re-read files you have read.
- If you are woken with no new report, check list_sessions {"linked": true}, then the log, and continue from
  there.
```

## Inspector add-on

The head chef appends this to the §8.2 prompt.

```text
INSPECTOR ADD-ON (autopilot)
- You are read-only. Do not edit, commit, merge, tag, or start or message other sessions.
- Step 2 of the review: the head chef already ran scripts\check.ps1 -E2E -Smoke on main at this commit:
  <CHECK RESULT>. Re-run only the parts you doubt, in the background, and read only the last ~30 lines.
- Never start the real service or open the real data/ or Twin folders. When you need the API, use
  scripts/run_fake_service.py --port 4390 (a port no check uses), and stop it when you are done.
- Keep the whole output under 80 lines. The fix-up prompts are the important part: each must be runnable as-is by
  a builder that has not seen this review.
- End with exactly one line: "VERDICT: GREEN", "VERDICT: YELLOW" or "VERDICT: RED".
```

## The continue message

If the head chef stops being woken, type this in its session:

```text
continue
```

## Phase checks (you, after each phase)

Every phase starts the same way: `cd service; uv run career-os`, open `http://127.0.0.1:4317/app/today`. The app
loads on your real data, the status strip shows your month spend, there is no error toast, and it also works at
phone width. The head chef adds the wave-specific steps it collected in
`C:\Users\bpriy\PROJECT\career-OS-autopilot\phase_checks.md`.

| Phase | What you check | Private / cost |
|---|---|---|
| A | Settings: six model rows, cap, Twin folder. Run `import_applications.py` to bring in past applications. Jobs list, Board with Offer and Rejected, Set status, Funnel, job page with Decide and Prepare, resume editing. Edit a Twin file → the next run uses it. Screen one real job (its `llm_calls` row has prompt id, version, run uid, latency). Tailor one real resume end to end; the truth view shows your real Twin sources; contest one gap. The old extension board is gone. | Real data, real key · ≈ $0.31 |
| B | Run `seed_companies.py` with your JobRadar CSV. `POST /scans` with 3 real companies, one with a deliberately wrong board URL: sensible receipt counts, board health shows the wrong one failing. Discover groups and Companies look right. | Real data, public job boards · $0 |
| C | Import your real Connections.csv; spot-check 5 warm paths. People, a campaign, the Reach step on a job, and the popup Person tab (reload the extension in Chrome). Nothing is sent. | Real contacts, LinkedIn page in the extension · $0 |
| D | Today is the home page. Move a job to Applied → follow-ups appear. Paste 3 real employer emails: a rejection, an invite with .ics, an auto-confirmation; each is matched and classified correctly. | Real emails · $0 |
| E | A screened job waits for your Tier A/B choice. Draft and approve one answer (it lands in your Answer Bank) and one cover letter. Fill one real Greenhouse form without submitting: Submit is untouched, demographics are flagged. | Real form, real key · a few cents |
| F | Interviews, Insights, Memory, and the Developer view (turn it on in Settings) show your real runs. Then `git push origin main --tags`; CI runs as a second opinion. | Real data · $0 |
