# Architecture — career-OS Job Application Tracker

> **v1 architecture. For v2 see `docs/plans/product_technical_plan.md` §2 and ADRs 0017–0036.**

> Status: **v4, decisions confirmed 2026-10-29** (Python + FastAPI backend; gates reviewed; OpenAI as an optional provider) · Written 2026-10-28
> Audience: an engineer joining the project. Read this first, then `docs/plans/implementation.md` (the build contract with literal code). Section references like "plan §10.7" point there.
> Product scope: `docs/product_brief.md`. Resume process the code must reproduce: `docs/reference/resume-build-process.md`.

---

## Contents

0. How to read this document
1. Goals that drive the architecture
2. System context
3. Deployment view
4. Containers and components
5. Module structure and layering
6. Data architecture
7. Job lifecycle (state machines)
8. Pipelines (capture, screening, generation, verdict, edit)
9. Gate architecture
10. LLM integration and providers
11. Trust model for model output
12. Failure handling and recovery
13. Configuration layers
14. Security and privacy
15. Runtime and operations
16. Quality attributes
17. Extension points (how to change things safely)
18. Decision log
19. Glossary and FAQ

---

## 0. How to read this document

| If you have… | Read |
|---|---|
| 10 minutes | §1, §2, §7.1, §8.2 |
| An hour (first day) | §1–§11, then plan §0 and §17 (worked example) |
| A task in one area | §5 to find the module, then the matching plan section |

Notation: diagrams are Mermaid (render in GitHub, VS Code, or any Mermaid viewer). "Code" means deterministic Python in `career_os/domain/`; "model" means an LLM call. Every decision referenced as D-number or ADR-number is listed in §18.

---

## 1. Goals that drive the architecture

| Driver (brief) | Architectural consequence |
|---|---|
| Single user, local-first, private (§3, §10) | Everything runs on the user's machine. One local service bound to `127.0.0.1`. No accounts, cloud store or telemetry. |
| Capture from the page the user is on (FR-1) | A Chrome extension with per-site content scripts. Capture is always user-initiated. |
| Automatic triage (§4.2) | A background worker in the service picks up new jobs by status; no human trigger. |
| Not too strict, not too lax (user, 2026-10-29) | Gates have three outcomes: pass / fail / **unclear**. Unclear and borderline jobs wait for the user with no spend; only verified failures are removed, and those can be overridden. |
| Truthful resumes, verifiable (§7.4, A.10) | Ground truth is loaded per run, its hashes recorded, and every quote and number the model returns is checked in code. |
| Never lose a job silently (§10) | Every step persists status before and after. Failures become visible states with Retry. Restart recovery marks interrupted runs failed. |
| Cost-aware (§10, §11) | Deterministic checks before any paid call; cheap model for screening; generation only after screening passes; per-call cost recorded; monthly cap enforced before every call. |
| Rules editable without code changes (§8) | Prose rules and ground truth in `profile/` (read per run); numeric rule structure in `rules/*.json`; code holds formulas, not values. |
| Vendor choice (user, 2026-10-29) | A provider-neutral LLM interface: Anthropic by default, OpenAI selectable per step. |
| Human stays in control (§4.4) | Nothing is submitted. The system never moves a card past To Apply. Manual edits are never overwritten without confirmation. |

---

## 2. System context

```mermaid
flowchart LR
  user([User])
  subgraph chrome[Chrome]
    ext[career-OS extension]
  end
  subgraph local[User's machine]
    svc[Local service<br/>Python · 127.0.0.1:4317]
    db[(SQLite<br/>data/career-os.sqlite)]
    files[[data/applications/&#123;stem&#125;/]]
    profile[[profile/ — gitignored<br/>ground truth + prose rules]]
    rules[[rules/*.json — committed]]
    tex[pdflatex<br/>TinyTeX / MiKTeX]
  end
  sites[(Job sites:<br/>Greenhouse, Lever, Ashby,<br/>Workday, career pages)]
  anthropic[(Anthropic API<br/>default provider)]
  openai[(OpenAI API<br/>optional provider)]
  twin[[Twin folder<br/>read-only archive]]

  user --> ext
  ext -- reads DOM of the open tab --> sites
  ext -- localhost HTTP + bearer token --> svc
  svc --> db
  svc --> files
  svc -- reads per run --> profile
  svc -- reads at start --> rules
  svc -- spawns --> tex
  svc -- prompts + ground truth --> anthropic
  svc -. if selected in Settings .-> openai
  twin -. one-time copy by scripts/import_twin.py .-> profile
```

| Boundary | What crosses | What never crosses |
|---|---|---|
| Extension → job site | DOM reads of the active tab after a user click | Background crawling, bulk scraping, LinkedIn scraping (not in v1) |
| Extension → service | Job drafts, board actions, resume edits | API keys, files from disk |
| Service → LLM provider | JD, job fields, ground-truth files, prose rules, resume text | Contacts, notes, other jobs, spend data |
| Service → Twin | Nothing at run time | — |
| Repo → GitHub | Code, `rules/`, docs | `profile/`, `data/`, `.env`, generated PDFs |

---

## 3. Deployment view

```mermaid
flowchart TB
  subgraph win[Windows user session]
    subgraph chromeproc[chrome.exe]
      sw[extension service worker<br/>background.js]
      pages[extension pages<br/>popup · board · options]
      cs[content.js in the job tab]
    end
    subgraph py[python.exe — uvicorn]
      loop[asyncio event loop<br/>FastAPI routes]
      pool[thread pool<br/>sync routes + pipeline threads]
      wk[worker task<br/>dispatch every 2 s]
    end
    tl[pdflatex.exe<br/>child process per compile, 60 s timeout]
    fs[(repo folder<br/>data/ · profile/ · rules/)]
  end
  net((Internet))
  cs -- chrome.runtime messages --> sw
  pages -- fetch 127.0.0.1:4317 --> loop
  sw -- fetch 127.0.0.1:4317 --> loop
  loop --> pool
  wk --> pool
  pool --> fs
  pool --> tl
  pool -- HTTPS --> net
```

| Process | Started by | Lifetime | Listens on |
|---|---|---|---|
| Chrome + extension | user | while Chrome runs | — |
| `uvicorn` (`career-os`) | user (`uv run career-os`) or a Task Scheduler "at log on" entry | long-running | `127.0.0.1:4317` only |
| `pdflatex` | service, per compile | seconds | — |

There is exactly one service instance per machine. Two instances would race on SQLite writes and both run the worker; the service refuses to start if the port is in use.

---

## 4. Containers and components

```mermaid
flowchart TB
  subgraph ext[extension/ — TypeScript, Chrome MV3]
    cs[Content scripts<br/>greenhouse · lever · ashby · jsonld]
    bg[Background service worker<br/>message router]
    popup[Popup<br/>capture form, duplicate warning]
    board[Board app<br/>board · detail · editor · funnel · settings]
    opts[Options<br/>token + port]
  end

  subgraph svc[service/ — Python 3.12+, FastAPI]
    http[api/<br/>routes · auth · OpenAPI]
    domain[domain/ — pure rules<br/>lanes · gates · fit · likelihood · verdict<br/>routing · board · coverage · page metrics · verify]
    worker[worker/<br/>loop · screen · generate · steps]
    llm[llm/<br/>Llm façade · providers · schemas · context]
    latex[latex/<br/>compile · checks · fit loop]
    prof[profile.py<br/>loader + check]
    rulesm[rules.py<br/>rules/*.json models]
    repo[db/<br/>repo · migrations]
    render[render/<br/>kit.md · scorecard.md]
    prompts[prompts/<br/>instruction text only]
  end

  cs --> bg
  popup --> bg
  bg --> http
  board --> http
  http --> repo
  http --> domain
  worker --> domain
  worker --> repo
  worker --> llm
  worker --> latex
  worker --> prof
  worker --> render
  worker --> prompts
  llm --> prompts
  domain --> rulesm
```

| Component | Responsibility | Must not |
|---|---|---|
| `domain/` | Every rule as a pure function: lanes, gates, fit, likelihood, verdict, first move, routing, transitions, rejection outcome, keyword coverage, page metrics, quote/number verification, slug, dedupe. | Do I/O; import anything except stdlib, Pydantic, `career_os.rules` |
| `api/` | HTTP surface, auth, validation, mapping to repo calls. | Contain rules (call `domain/`), call an LLM |
| `worker/` | Run screening and generation as resumable, step-by-step runs. | Swallow exceptions (they go to `run_guarded`) |
| `llm/` | Provider-neutral façade; Anthropic and OpenAI providers; spend guard; usage recording; structured-output schemas; context builder. | Decide outcomes (it returns readings; `domain/` decides) |
| `latex/` | Static checks, `pdflatex` subprocess, PAGE METRICS, the fit loop. | Change factual content |
| `db/` | The only module with SQL. Short connections, transactions, migrations. | Be called from `domain/` |
| `render/` | Kit and scorecard markdown in their fixed formats. | Compute scores |
| `prompts/` | Instruction text. | Contain personal facts |
| extension | Capture, display, user actions; drag-and-drop pre-check from `GET /meta`. | Hold keys, read files, implement rules |

Why a local service and not an extension-only app: the pipeline needs `pdflatex`, the filesystem, a secret API key, and long-running work that survives a closed browser (ADR 0001).

Why Python: file handling, subprocess control, text processing and LLM calls are all well served by the standard library and official SDKs, and Pydantic gives one definition for API bodies, rules files, DB JSON columns and model outputs (ADR 0001).

Why rules live only in the service: with a Python backend and a TypeScript extension, code cannot be shared, and two copies would drift (the exact problem the brief describes between `Prompts.html` and prose, Appendix C.3 #4). The extension asks `GET /meta`; an OpenAPI snapshot test keeps its `types.ts` honest.

---

## 5. Module structure and layering

```mermaid
flowchart LR
  api --> worker
  api --> domain
  api --> db
  worker --> domain
  worker --> db
  worker --> llm
  worker --> latex
  worker --> render
  worker --> profile
  llm --> prompts
  llm --> domain
  latex --> domain
  render --> domain
  domain --> rules
  profile --> rules
  db --> rules
  classDef pure fill:#e8f5e9,stroke:#2e7d32
  class domain,rules pure
```

Rules, enforced by `tests/test_layering.py` (parses every module's imports with `ast`):
1. `domain/` and `rules.py` import nothing from the rest of `career_os`.
2. Nothing imports `api/` except `app.py`, which mounts its routers.
3. Only `db/` contains SQL strings.
4. Only `llm/providers/*` import a vendor SDK (`anthropic`, `openai`).

Package tree (full list with file purposes: plan §4):

```
service/src/career_os/
  app.py  __main__.py  config.py  rules.py  profile.py
  domain/    types models lanes gates fit likelihood routing board keywords page_metrics slug dedupe verify
  db/        connection migrate repo migrations/001_init.sql
  api/       auth health meta jobs contacts artifacts funnel settings
  worker/    loop steps screen generate
  llm/       client (façade) context schemas providers/{base, anthropic_provider, openai_provider}
  latex/     compile checks fit verify_toolchain
  render/    kit scorecard
  prompts/   preamble screening kit resume audit fit_edit scoring fix research
```

---

## 6. Data architecture

### 6.1 Where each kind of data lives

| Data | Store | Committed | Lifetime |
|---|---|---|---|
| Jobs, stage history, contacts, runs, model-call log, settings | `data/career-os.sqlite` | No | Permanent; back up by copying `data/` |
| Kit, `.tex`, PDF, scorecard (+ prior versions) | `data/applications/{stem}/` (+ `.versions/`) | No | Permanent |
| Ground truth (master resume, lane files, gold resumes) | `profile/ground_truth/` | No | Edited by the user; read per run |
| Prose rules (archetype, standards, rubric, template) | `profile/rules/` | No | Edited by the user; read per run |
| Networking strategy and frames (for a later phase) | `profile/networking/` | No | Not read by v1 code |
| Personal thresholds and labels | `profile/settings.json` | No | Edited by the user |
| Rule structure (lanes, gates, scoring, page fit, networking moves, prices) | `rules/*.json` | Yes | Changed with a test, ADR if user-visible |
| Service token, API keys | `data/token.txt`, `.env` | No | User-managed |

The split between `profile/rules/` and `rules/` is deliberate. The model reads the **prose** (it contains personal facts such as salary expectations and work-authorisation context, so it stays private); the code computes with the **numbers and category tables** (no personal facts, so they are versioned and reviewable). `career-os-check-profile` prints both so drift is visible (ADR 0002).

### 6.2 Entity model

```mermaid
erDiagram
  JOB ||--o{ STAGE_EVENT : "history (append-only)"
  JOB ||--o{ PIPELINE_RUN : "screening / generation"
  PIPELINE_RUN ||--o{ LLM_CALL : "cost + usage"
  JOB ||--o{ ARTIFACT : "kit · tex · pdf · scorecard (versioned)"
  JOB }o--o{ CONTACT : "job_contacts"

  JOB {
    int id PK
    text column_key
    text processing_status
    text review_reasons "JSON list"
    text gate_results "JSON"
    text soft_flags "JSON"
    int fit_total
    text verdict
    int referral_first
    text company_type
    text first_move "JSON"
    int resume_score
    text truthfulness
    text rejection_outcome
    text closed_outcome
    text removal_reason
    int gate_override
    text stem UK
  }
  STAGE_EVENT {
    int job_id FK
    text from_column
    text to_column
    text at
    text actor "user|system"
    text rejection_outcome
    text closed_outcome
    text reason
  }
  PIPELINE_RUN {
    int job_id FK
    text kind
    text step
    text status
    text outputs "JSON per completed step"
    text profile_hashes "JSON relPath→sha256"
  }
  LLM_CALL {
    int run_id FK
    text provider
    text model
    text purpose
    int input_tokens
    int output_tokens
    real cost_usd
  }
  ARTIFACT {
    int job_id FK
    text kind
    int version
    text origin "generated|manual_edit|regenerated"
    text sha256
  }
```

Full DDL: plan §8. Design rules:
- **Stage events are append-only.** The funnel is computed from events, never from the current column, so "where do applications die?" stays answerable after cards move back and forth (brief §6.2).
- **Two independent dimensions per job:** `column_key` (board position) and `processing_status` (system activity). `review_reasons` explains every `needs_review`.
- **Run outputs are stored per step**, so Retry resumes at the failed step without paying again for earlier steps.
- **Artifacts are versioned rows plus files.** The four Definition-of-Done files on disk are always current; older versions move to `.versions/`.
- **Provenance:** `profile_hashes` records which ground-truth files (by hash) each run loaded.

### 6.3 Data lineage of one resume line

```mermaid
flowchart LR
  m[Master_Resume.md line<br/>sha256 recorded on the run] --> q[model claim<br/>resumeText + sourceQuote + sourceFile]
  l[Role_N lane file line] --> q
  q --> v{verify_quote<br/>+ numbers_preserved}
  v -- ok --> tex[line in .tex]
  v -- fail --> F[Stage 0 FAIL<br/>claim and location]
  tex --> a[model Stage 0 audit]
  a --> sc[scorecard Truthfulness row]
  sc --> fin{finalize:<br/>PASS and ≥85?}
```

Any line on a resume in To Apply can be traced back to a specific ground-truth line, in a specific file version, loaded by a specific run.

---

## 7. Job lifecycle (state machines)

### 7.1 Board columns (user-visible)

```mermaid
stateDiagram-v2
  [*] --> Queue : capture / manual add
  Queue --> ToApply : system — truthful and score ≥85
  Queue --> Removed : system — verified gate fail / fit <50<br/>user — Remove (incl. from review)
  ToApply --> Applied : user
  ToApply --> Removed : user
  ToApply --> Queue : user (re-run)
  Applied --> Screening : user
  Applied --> Interview : user
  Applied --> Rejected : user → rejected_direct
  Screening --> Interview : user
  Screening --> Rejected : user → rejected_after_screen
  Interview --> Rejected : user → rejected_after_interview
  Rejected --> Applied : user reopen (history kept)
  Rejected --> Screening : user reopen
  Rejected --> Interview : user reopen
  Removed --> Queue : user Re-screen / Generate anyway (gate fail)
  Removed --> ToApply : user "send anyway" (only if a ready resume exists)
  Applied --> Closed : user — accepted / withdrew / business needs
  Screening --> Closed
  Interview --> Closed
```

`Closed` is not a column: it moves the card to the Archive drawer (ADR 0007). Allowed manual moves are defined once in `domain/board.py` (plan §7.8) and served by `GET /meta`; anything else is a 422.

### 7.2 Processing status (system-visible)

```mermaid
stateDiagram-v2
  [*] --> awaiting_screening
  awaiting_screening --> screening
  screening --> screening_failed : error
  screening_failed --> awaiting_screening : Retry
  screening --> needs_review : fit 50–59, or a gate unclear,<br/>or a hold flag (salary below floor)
  screening --> awaiting_generation : clean, fit ≥60
  screening --> none : verified gate fail / fit <50 (→ Removed)
  needs_review --> awaiting_generation : Approve
  needs_review --> none : Remove (→ Removed)
  none --> awaiting_generation : Generate anyway (gate fail)
  awaiting_generation --> generating
  generating --> generation_failed : error / refusal
  generation_failed --> awaiting_generation : Retry (resumes at failed step)
  screening --> spend_cap_reached : monthly cap
  generating --> spend_cap_reached : monthly cap
  spend_cap_reached --> awaiting_screening : Retry
  spend_cap_reached --> awaiting_generation : Retry
  generating --> needs_attention : truthfulness FAIL after fix,<br/>score below threshold after auto-fix,<br/>or page fit not reached
  generating --> ready : PASS and ≥85 (→ To Apply)
  needs_attention --> awaiting_generation : Regenerate
```

Every transition out of `screening` / `generating` is written before the worker moves on. On start-up, runs still marked `running` become `failed` ("service restarted") and their jobs become `*_failed`.

---

## 8. Pipelines

### 8.1 Capture

```mermaid
sequenceDiagram
  actor U as User
  participant P as Popup
  participant C as Content script
  participant B as Background
  participant S as Service
  U->>P: click extension icon
  P->>C: extract (inject content.js on demand if absent)
  C-->>P: JobDraft (JSON-LD first, then site DOM)
  U->>P: fix gaps (≤1 field), Save
  P->>B: save(draft)
  B->>S: POST /jobs (Bearer)
  alt duplicate (URL or company+title+location)
    S-->>P: 409 + existing cards
    U->>P: Open card / Save anyway
  else new
    S-->>P: 201 job (Queue, awaiting_screening)
  end
```

LinkedIn is not captured in v1 (D7): on LinkedIn the popup offers manual add, and the user pastes the JD.

### 8.2 Screening (cheap tier)

```mermaid
sequenceDiagram
  participant W as Worker
  participant D as domain/
  participant P as profile/
  participant L as Llm (screening provider)
  participant R as repo
  W->>R: next_job_id(awaiting_screening)
  W->>R: start_run, status=screening
  W->>D: classify_lane(title, signals)
  W->>D: seniority_title_gate(title)
  alt title fails
    W->>R: apply_screening → Removed (GATE FAILED: seniority_title), $0
  else
    W->>P: load_profile (per run)
    W->>L: structured(ScreeningResult) — categories, quotes, must-haves, fit buckets
    L-->>W: parsed result + usage (recorded with cost)
    W->>D: map_category / experience_outcome / apply_proof_rule
    W->>D: verify must-have quotes → compute_fit
    W->>D: route_after_screening(report, fit, hold flags)
    W->>R: apply_screening (one transaction)
  end
```

### 8.3 Generation (strong tier)

```mermaid
flowchart TB
  start[awaiting_generation] --> research[1 research<br/>web search, cited text,<br/>company type]
  research --> kit[2 kit<br/>gates re-check, evidence, soft asks,<br/>fit + likelihood inputs, keyword map, proof links]
  kit --> verify1[code: verify quotes, coverage %, fit,<br/>likelihood, verdict, first move · render kit.md]
  verify1 --> gate{verified gate fail<br/>and no override?}
  gate -- yes --> removed[Removed — GATE FAILED]
  gate -- no --> resume[3 resume<br/>Pass A / B / C, tex, claims]
  resume --> static[static tex checks]
  static --> audit[4 Stage 0<br/>code: quotes + numbers<br/>model: scope, dates, publication, GPA, skills]
  audit -- FAIL --> fixT[one truth fix] --> audit2{re-audit}
  audit2 -- FAIL --> attn[needs_attention]
  audit -- PASS --> fit[5 compile + page-fit loop ≤6<br/>pdflatex · PAGE METRICS]
  audit2 -- PASS --> fit
  fit -- not reached --> attn
  fit --> score[6 score<br/>model judged rows + code format row]
  score --> auto{total &lt;85 or impact &lt;14<br/>or verbs &lt;9?}
  auto -- yes --> fix[one auto-fix · recompile · re-audit · re-score]
  auto -- no --> final
  fix --> final{PASS and ≥85?}
  final -- yes --> ready[To Apply · ready<br/>4 files · junk deleted]
  final -- no --> attn
```

Each numbered step stores its output and sets `pipeline_runs.step` before the next begins. Retry restarts at the failed step using stored outputs (§12).

### 8.4 Verdict, referral badge and first move

Code (not the model) decides what the card recommends; the model only supplies the company type and judgement inputs (scoring v2, ADR 0014/0015).

```mermaid
flowchart TB
  in[kit: gates · capability range · preferences · coverage] --> s{confirmed gate fail, central work unsupported,<br/>or capability high below the floor?}
  s -- yes --> skip[Skip]
  s -- no --> v{open eligibility question, nothing checkable,<br/>or range crossing a cutoff?}
  v -- yes --> verify[Verify before applying]
  v -- no --> b{a preference outside the limits?}
  b -- yes --> backup[Keep as backup]
  b -- no --> f{coverage below target and closable<br/>from real bullets?}
  f -- yes --> fix[Apply after a specific fix]
  f -- no --> c{capability low end ≥ pass cutoff?}
  c -- yes --> now[Apply now]
  c -- no --> stretch[Apply as a stretch]
```

The verdict has no access, referral or freshness input. Beside it the card shows a qualitative outlook (evidence, scope, access, competition), the **first move** looked up from `rules/networking.json` by company type and freshness, and a **Referral helpful** badge while that first move goes through a referrer and no referral is committed. Neither ever holds the job back. Editing a contact or the posted date recomputes outlook, badge and first move in code, with no model call.

### 8.5 Manual resume edit

```mermaid
sequenceDiagram
  actor U as User
  participant E as Editor (board)
  participant S as Service
  participant T as pdflatex
  participant M as Generation provider
  U->>E: edit .tex, Recompile & re-score
  E->>S: PUT /jobs/:id/resume {tex, baseVersion}
  S->>S: version check (409 if stale) · static checks
  S->>S: save tex v(n+1), origin=manual_edit · old files → .versions/
  S->>T: compile
  T-->>S: log + pdf
  S->>S: PAGE METRICS · line-by-line quote check
  S->>M: Stage 0 audit + rubric score
  M-->>S: results
  S-->>E: new scorecard (+ banner if <85 or FAIL)
```

The card is not demoted after a manual edit; the user sees the consequences and decides (brief §4.4, FR-14).

---

## 9. Gate architecture

Goal (user, 2026-10-29): never auto-remove a job the user could take; never auto-spend on a job the user cannot take.

```mermaid
flowchart LR
  JD[JD text] --> M[model reads<br/>category + quoted line]
  T[title] --> C[code: seniority regexes<br/>with exceptions]
  M --> MAP[rules/gates.json<br/>category → pass / fail / unclear]
  MAP --> PR{proof rule:<br/>quoted line in JD?}
  PR -- fail, line found --> FAIL[fail]
  PR -- fail, line missing --> UNC[unclear]
  PR -- unclear, line found --> UNC
  PR -- unclear, no line --> PASS2[pass + flag gate_quote_unverified]
  MAP -- pass --> PASS[pass]
  C -- staff / principal / management --> FAIL
  C -- senior / lead --> UNC
  C --> PASS
  FAIL --> RM[Removed · GATE FAILED · Generate anyway available]
  UNC --> RV[Needs review · no spend]
  PASS --> NEXT[capability range → routing]
```

| Gate | Decided by | Fail examples | Unclear examples | Notes |
|---|---|---|---|---|
| Seniority title | code ($0) | Staff, Principal, Manager, Director, Head of, VP | Senior, Sr., Snr, Lead ("Approve and screen" screens it once, ADR 0013) | "Member of Technical Staff" exempt; "III", "L5" etc. only flag `level_above_entry` |
| Location | model category → table | outside US, remote non-US only | "United States" with conflicting signals; "Americas" | state-restricted US remote passes |
| Experience required | model numbers → code | hard minimum ≥ 4 years with no alternative met | experience asked without a number (non-entry title) | low end of ranges; "preferred" never fails; internships count if the JD says so |
| Work authorization | model category → table | citizenship, clearance, ITAR US person, green card only, "no sponsorship now or in the future", "no sponsorship for this role" | "no H-1B", "case by case" | "must be authorized to work" passes |

Why categories and a table instead of letting the model say pass/fail: strictness becomes a reviewable JSON change with tests, the model's job shrinks to reading (which it does well), and the same JD always maps to the same outcome. Full tables and examples: plan §6.2.

Routing order after gates (plan §7.7): verified fail → Removed; fit < 50 → Removed; then any of (fit 50–59, unclear gate, hold flag) → Needs review; else generate. Only `salary_below_floor` is a hold flag (user choice); other soft flags are informational.

---

## 10. LLM integration and providers

```mermaid
flowchart LR
  W[worker step] --> F[Llm façade<br/>for_step · guard_spend · record]
  F --> A[AnthropicProvider<br/>messages.parse · cache_control<br/>web_search · fallbacks]
  F --> O[OpenAIProvider<br/>responses.parse · auto caching<br/>web search tool]
  A --> AN[(Anthropic API)]
  O --> OA[(OpenAI API)]
  F --> DB[(llm_calls<br/>provider · model · tokens · cost)]
```

| Concern | Design | Reason |
|---|---|---|
| Provider choice | `provider.screening` / `provider.generation` settings (`anthropic` default, `openai` optional), each with its own model ID | User requirement (D21); switch one step at a time and compare outcomes |
| Default models | Screening `claude-haiku-5-5` (effort low); generation `claude-opus-5-5` (effort high) | Cheap triage, strong generation (D5) |
| Output shape | Structured outputs into Pydantic models for every step except research | Validated before use; arithmetic stays in code |
| Context | One system text: preamble → archetype → master → lane files (sorted) → standards/rubric/template/gold as needed; job data only in the user message | Stable prefix = cache hits on both providers (explicit `cache_control` on Anthropic, automatic on OpenAI) |
| Research | Separate call with the provider's web search tool; Anthropic adds server-side refusal fallbacks | Structured output and citations do not combine |
| Refusal / truncation | Checked on every call → `ModelRefused` / error → visible failed state | Never act on a partial or refused answer |
| Spend | Cost from usage × `rules/pricing.json`; unknown price = error; monthly cap checked before every call | Brief §10 cap that "stops generation, and says so" |
| Provenance | System-prompt files = files opened in the run; hashes stored | Brief A.10 |

Provider independence of quality: the truthfulness checks, LaTeX checks and the 85 threshold are in code, so a weaker model cannot push a bad resume into To Apply; it can only produce more `needs_attention` cards.

---

## 11. Trust model for model output

The model is treated as an untrusted author whose work is checked:

1. **Schema** — Pydantic validates shape and `Literal` enums; counts are checked in code after parsing.
2. **Gate proof** — a gate fail or unclear must quote a line found in the JD.
3. **Quotes** — every proving quote must occur verbatim (after normalising quotes, dashes, bullets, whitespace) in a fact file loaded in this run (master + matched lane files; never gold resumes or the template).
4. **Numbers** — every number in a resume line must appear, unchanged and with the same `~`, in its verified source line.
5. **LaTeX** — the preamble must match the template; forbidden packages and em-dashes are rejected before compiling.
6. **Model audit** — a second call checks Stage 0 rules code cannot express (scope inflation, stretched dates, publication eligibility, GPA rules, removed bullets).
7. **Fail closed** — any failure in 3–6 is a FAIL, and a FAIL never reaches To Apply.

Prompt injection from a JD ("ignore previous instructions…") is contained: the JD sits inside a `<job_description>` block the preamble labels as data, outputs are schema-validated and fact-checked, and the system takes no actions outside its own pipeline.

---

## 12. Failure handling and recovery

| Failure | Detected by | Result | Recovery |
|---|---|---|---|
| Provider error after SDK retries (429, 5xx, network) | exception in a step | `*_failed`, message on card | Retry (resumes at the failed step) |
| Refusal | stop reason / no parsed output | `generation_failed` | Retry; edit JD if repeated |
| Output truncated / schema mismatch | wrapper checks | `*_failed` | Retry |
| Spend cap reached | `guard_spend` before each call | `spend_cap_reached` | raise cap or wait; Retry |
| `pdflatex` missing / timeout / LaTeX error | compile result | `generation_failed` or fit-loop syntax fix | install/fix; Retry |
| Truthfulness FAIL | §11 | one fix, then `needs_attention` | edit or Regenerate |
| Score < 85 after auto-fix | finalize | `needs_attention` | edit, Regenerate, or move manually |
| Service crash mid-run | start-up scan | run `failed` "service restarted", job `*_failed` | Retry |
| Concurrent edit (stale version) | version check | 409 | reload, re-apply edit |

```mermaid
sequenceDiagram
  participant W as Worker
  participant R as repo
  W->>R: step "research" → outputs.research saved
  W->>R: step "kit" → outputs.kit saved
  W->>R: step "resume" → outputs.resume saved
  W--xR: step "compile" raises (pdflatex not found)
  W->>R: run failed, job generation_failed
  Note over W,R: user installs TinyTeX, presses Retry
  W->>R: new attempt reads outputs
  W->>W: research, kit, resume reused (no model calls)
  W->>R: step "compile" runs
```

---

## 13. Configuration layers

```mermaid
flowchart TB
  env[.env<br/>secrets + machine paths] --> svc[service]
  rj[rules/*.json<br/>committed defaults + policy] --> st[settings table<br/>user-tunable values]
  st --> svc
  rj --> svc
  ps[profile/settings.json<br/>personal values] --> svc
  pr[profile/rules/*.md, .tex<br/>prose the model reads] --> svc
```

| Layer | Holds | Changed by | Takes effect |
|---|---|---|---|
| `.env` | API keys, `LATEX_BIN`, port, token, `TWIN_ROOT` | user | restart |
| `rules/*.json` | gate tables, score formulas, lane weights, networking moves, prices, defaults | engineer (test + ADR if user-visible) | restart |
| `settings` table | thresholds, models, providers, effort, spend cap, fresh window | user (Settings page) | next run |
| `profile/settings.json` | salary floor/target, metros, work-authorisation notes, availability, labels | user | next run |
| `profile/rules/*` | archetype, standards, rubric, template | user | next run |

Full key list: plan §21.

---

## 14. Security and privacy

| Threat | Control |
|---|---|
| Another local process or a website calls the service | bound to `127.0.0.1`; bearer token on every route except `/health`; CORS only for `chrome-extension://` origins; constant-time compare |
| API key leaks | keys only in `.env`, read by the service; never sent to the extension; `.env*` gitignored |
| Personal data committed | `profile/*` and `data/` gitignored; pre-commit guard; fixtures use a synthetic person and employers |
| Personal data in logs | logs hold method, path, status, job id, step, error message only |
| Prompt injection via JD | see §11 |
| Malicious LaTeX | `-no-shell-escape`; 60 s timeout; compile in the job folder; preamble must match the template |
| Site terms / scraping | content scripts read only the active tab after a click; no background fetching; no LinkedIn scraping in v1 |
| Data sent to a provider | only what a step needs; switching to OpenAI sends the same data to OpenAI instead of Anthropic |

---

## 15. Runtime and operations

| Topic | Design |
|---|---|
| Environment | `uv` manages the Python env and `service/uv.lock`: `cd service && uv sync`. |
| Start | `cd service && uv run career-os`. Development: `uv run uvicorn career_os.app:create_app --factory --reload --host 127.0.0.1 --port 4317`. Optional Windows Task Scheduler "at log on" entry. |
| Extension | `cd extension && npm install && npm run build`; Chrome → Load unpacked → `extension/dist/`. |
| Health | `GET /health`: profile, `pdflatex`, API keys per provider, rules. Shown on the Settings page. |
| Concurrency | FastAPI event loop + thread pool; one worker task dispatching at most one screening and one generation at a time via `asyncio.to_thread`; per-unit SQLite connections in WAL mode. |
| Backup | copy `data/` and `profile/`. |
| Upgrades | numbered SQL migrations applied at start; never edit an applied one. |
| Windows | paths via `pathlib`; `pdflatex` path from `LATEX_BIN`; CRLF → LF when loading profile files so hashes and quote checks are stable; `CREATE_NO_WINDOW` for subprocesses. |

---

## 16. Quality attributes

| Attribute | Target (brief §11) | How |
|---|---|---|
| Capture speed | < ~10 s, ≤ 1 manual field | JSON-LD first, site DOM second, prefilled popup |
| Screening latency | < ~1 min | code gates first, one cheap-model call with cached ground truth |
| Generation latency | < ~5 min | stored step outputs, cached context, fit loop capped at 6 compiles |
| Strictness balance | no wrongly removed jobs; no spend on jobs the user cannot take | three-outcome gates, proof rule, review state, Generate anyway |
| Truthfulness | 0 untruthful resumes in To Apply | §11 |
| Quality gate | 0 resumes under 85 in To Apply | finalize checks the code-computed total |
| Cost | ~$0.01 screening, < $0.60 generation, $15–40/month | tiered models, caching, $0 title gate, review before spend, cap |
| Funnel | answers "where do applications die?" | append-only stage events with outcomes and reasons |
| Changeability | rule edits apply next run | `profile/` per run, `rules/*.json` at start, formulas in `domain/` |
| Onboarding | productive on day one | plan §0, worked example §17, synthetic profile fixture |

---

## 17. Extension points (how to change things safely)

| Change | Where | Steps |
|---|---|---|
| Make a gate stricter or looser | `rules/gates.json` | change the category → outcome mapping; add a test row in `tests/domain/test_gates.py`; update plan §6.2.1; ADR if user-visible |
| Add a gate category | `llm/schemas.py` Literal + `rules/gates.json` | add to both (a category missing from the table maps to `unclear`, never `fail`); update the screening prompt; tests |
| Change a threshold | Settings page (runtime) or `rules/scoring.json` (default) | test for the boundary values |
| Add a capture site | `extension/src/content/<site>.ts`, manifest `matches`, `source` enum | JSON-LD first; synthetic HTML fixture test |
| Add a model provider | `llm/providers/<name>_provider.py` implementing `LlmProvider` | register in the façade; prices in `rules/pricing.json`; allowed value in settings validation; ADR |
| Change a prompt | `prompts/*.py` | keep instructions only (no personal facts); schema change in the same commit; stub-LLM tests |
| Add a DB column | new `db/migrations/NNN_*.sql` | never edit an applied migration; update repo + models |
| Add a verdict rule | `domain/likelihood.py` `decide_verdict` | golden test; plan §7.6; ADR |

---

## 18. Decision log

ADRs live in `docs/architecture/adr/` and are written in Phase 0.4 from plan §2.

| ADR | Decision |
|---|---|
| 0001 | Python 3.12+ / FastAPI / Pydantic / stdlib sqlite3 / uv / pytest backend; TypeScript / Vite / React Chrome MV3 extension; all rules in the backend; local service instead of extension-only. |
| 0002 | Twin is an archive. Personal ground truth and prose rules copied once into gitignored `profile/`; numeric rule structure committed in `rules/*.json`. |
| 0003 | Artifacts in `data/applications/{stem}/` with the same four-file layout as Twin; prior versions in `.versions/`. |
| 0004 | API-key billing; Haiku 5.5 for screening, Opus 5.5 for generation by default. |
| 0005 | Chrome only; capture for Greenhouse, Lever, Ashby, plus JSON-LD for Workday and career pages; no LinkedIn extractor in v1. |
| 0006 | v1 resume editing is raw LaTeX with recompile and re-score. |
| 0007 | Accepted / Withdrew / Closed-business-needs are Closed outcomes in an Archive drawer, not a column. |
| 0008 | Whole-word seniority title gate. |
| 0009 | Verdict rules (Skip first; ≤ 24 h → Apply now; older big tech → referral first unless committed; others only when Low and nobody replied); referral verdict still generates the resume and shows a badge. |
| 0010 | First networking move by company type from `rules/networking.json`; networking files kept in `profile/networking/` for later. |
| 0011 | Three-outcome gates with category tables, proof rule, review state and Generate anyway; sponsorship wording table; salary-below-floor is the only hold flag; start date is a soft flag. |
| 0012 | Provider-neutral LLM interface; Anthropic default, OpenAI optional per step. |

Open items not decided here: structured bullet editing (later), outreach drafting from `profile/networking/` (later), LinkedIn capture (later, own ADR), JobRadar feed (later), Google Sheet import (not planned), word-boundary lane matching (would change A.3 behaviour; own ADR).

---

## 19. Glossary and FAQ

The full glossary is in plan §23. Frequent questions:

**Why not let the model decide gates?** The same JD should always give the same outcome, and strictness should be a reviewable change. The model reads; a table decides; code checks the quote (§9).

**Why does a referral verdict still build a resume?** The user decided the resume should be ready when the referral comes through (D15). The badge makes the advice visible.

**Why is LinkedIn not captured?** Its pages rarely expose structured data to logged-in users and the DOM changes often; v1 relies on manual add there (D7).

**Can I run everything on OpenAI?** Yes: set both `provider.*` settings to `openai`, set model IDs and prices. Quality gates are unchanged, so expect differences only in `needs_attention` rates and cost.

**What happens if I edit `candidate_archetype.md`?** The next run reads the new text. The archetype explains the policy in words; every number and bucket the code uses lives in `rules/scoring.json` and `rules/gates.json`. The screening prompt renders the bucket definitions from `rules/scoring.json` and tells the model they win over older archetype wording, so change a definition there (tests check that the schema, the rules and the prompt agree). `career-os-check-profile` prints the policy and rules versions.

**Where do I start coding?** Plan §0.4 (setup), §0.5 (first change), §14 (phases).
