# Architecture — career-OS Job Application Tracker

> Status: **v3, decisions confirmed 2026-10-29** (backend: Python + FastAPI) · Written 2026-10-28
> Companion to `docs/plans/implementation.md` (the build contract, with literal code). This document explains the shape of the system and why it has that shape. The implementation plan is the source for exact schemas, code and file contents. Section references like "plan §10.6" point there.
> Product scope: `docs/product_brief.md`. Resume process: `docs/reference/resume-build-process.md`.

---

## 1. Goals that drive the architecture

| Driver (brief) | Architectural consequence |
|---|---|
| Single user, local-first, private (§3, §10) | Everything runs on the user's machine. One local service bound to `127.0.0.1`. No accounts, no cloud store, no telemetry. |
| Capture from the page the user is on (FR-1) | A Chrome extension with per-site content scripts. Capture is always user-initiated. |
| Automatic triage without asking (§4.2) | A background worker in the service picks up new jobs by status. No human trigger needed. |
| Truthful resumes, verifiable (§7.4, A.10) | Ground truth is loaded into each run, its hashes are recorded, and every quote and number the model returns is checked against it in code. |
| Never lose a job silently (§10) | Every step persists status before and after. Failures become visible states with Retry. Restart recovery marks interrupted runs as failed. |
| Cost-aware (§10, §11) | Two model tiers. Deterministic checks run before any paid call. Per-call cost is recorded and a monthly cap is enforced before every call. |
| Rules editable without code changes (§8) | Personal prose rules and ground truth live in `profile/`, read per run. Numeric rule structure lives in `rules/*.json`, read at start. Code holds formulas, not values. |
| Human stays in control (§4.4) | The system never submits anything and never moves a card past To Apply. Manual edits are never overwritten without confirmation. |

---

## 2. System context

```mermaid
flowchart LR
  user([User])
  subgraph chrome[Chrome]
    ext[career-OS extension]
  end
  subgraph local[User's machine]
    svc[Local service<br/>127.0.0.1:4317]
    db[(SQLite<br/>data/career-os.sqlite)]
    files[[data/applications/&#123;stem&#125;/]]
    profile[[profile/ — gitignored<br/>ground truth + prose rules]]
    rules[[rules/*.json — committed]]
    tex[pdflatex<br/>TinyTeX / MiKTeX]
  end
  sites[(Job sites:<br/>Greenhouse, Lever, Ashby,<br/>Workday, career pages)]
  claude[(Anthropic API<br/>Haiku 5.5 / Opus 5.5<br/>+ web search)]
  twin[[Twin folder<br/>read-only archive]]

  user --> ext
  ext -- reads DOM of the open tab --> sites
  ext -- localhost HTTP + bearer token --> svc
  svc --> db
  svc --> files
  svc -- reads per run --> profile
  svc -- reads at start --> rules
  svc -- spawns --> tex
  svc -- prompts + ground truth --> claude
  twin -. one-time copy by scripts/import_twin.py .-> profile
```

External dependencies and what crosses each boundary:

| Boundary | What crosses | What never crosses |
|---|---|---|
| Extension → job site | DOM reads of the active tab only | No background crawling, no bulk scraping |
| Extension → service | Job drafts, board actions, resume edits | API key, files from disk |
| Service → Anthropic | JD, job fields, ground-truth files, rules prose, resume text | Contacts, notes, other jobs, spend data |
| Service → Twin | Nothing at run time | — (Twin is read once by the import script) |
| Repo → GitHub | Code, `rules/`, docs | `profile/`, `data/`, `.env`, generated PDFs |

---

## 3. Containers

```mermaid
flowchart TB
  subgraph ext[extension/ — Chrome MV3]
    cs[Content scripts<br/>per-site extractors]
    bg[Background service worker<br/>message router]
    popup[Popup<br/>capture form]
    board[Board app<br/>board · detail · editor · funnel · settings]
    opts[Options<br/>token + port]
  end

  subgraph svc[service/ — Python 3.12+, FastAPI]
    http[API routes<br/>FastAPI + Uvicorn, bearer auth]
    domain[domain/ — pure rules<br/>lanes · gates · fit · likelihood · routing<br/>board · coverage · page metrics · verify]
    worker[Worker<br/>asyncio task · screening lane · generation lane<br/>pipeline runs in threads]
    llm[LLM client<br/>anthropic SDK · spend guard · usage log · cache]
    latex[LaTeX runner<br/>subprocess pdflatex · metrics · fit loop]
    prof[Profile loader]
    repo[Repository<br/>stdlib sqlite3, WAL]
    render[Renderers<br/>kit.md · scorecard.md]
  end

  cs --> bg
  popup --> bg
  bg --> http
  board --> http
  board -. GET /meta: columns + allowed moves .-> http
  http --> repo
  http --> domain
  worker --> domain
  worker --> repo
  worker --> llm
  worker --> latex
  worker --> prof
  worker --> render
```

| Container | Responsibility | Must not |
|---|---|---|
| `service/` | Own all state, all files, all model calls, all compilation, and **every rule** (in `career_os.domain`, pure functions with no I/O). Authoritative for every transition. | Bind to anything except `127.0.0.1`; log personal content; auto-submit |
| `extension/` | Capture, display, user actions. Validates drag-and-drop with the transition table from `GET /meta` for fast feedback; the service re-checks. | Hold the API key, read the filesystem, call the Anthropic API, implement a rule of its own |

Why a local service at all (and not an extension-only app): the pipeline needs `pdflatex`, the filesystem (`profile/`, artifacts), a secret API key, and long-running work that survives a closed browser. Chrome extensions can do none of these safely. (ADR 0001)

Why Python for the backend: the work is file handling, subprocess control, text processing and LLM calls, all well served by the standard library and the official `anthropic` SDK; Pydantic models give one definition for API bodies, rule files and structured model outputs. (ADR 0001)

Why every rule lives in the service only: lane classification, routing thresholds, transitions and rejection derivation must give one answer. With a Python backend and a TypeScript extension, sharing code is not possible, so the extension holds no rules and asks the service (`GET /meta`). This avoids recreating the drift the brief warns about between `Prompts.html` and prose (Appendix C.3 #4). The extension's hand-written `types.ts` is kept honest by an OpenAPI snapshot test in the service.

### 3.1 Concurrency model

FastAPI serves requests on its event loop; plain `def` routes run in its thread pool. The worker is one asyncio task started in the app's lifespan. It dispatches at most one screening and one generation at a time, each via `asyncio.to_thread`, because the pipeline code (Anthropic SDK client, `sqlite3`, `subprocess`) is synchronous. Every unit of work opens its own short SQLite connection (WAL mode, `busy_timeout`), so API threads and worker threads never share a connection.

---

## 4. Data architecture

### 4.1 Where each kind of data lives

| Data | Store | Committed | Lifetime |
|---|---|---|---|
| Jobs, stage history, contacts, runs, model-call log, settings | `data/career-os.sqlite` | No | Permanent; back up by copying the file |
| Application kit, `.tex`, PDF, scorecard (+ prior versions) | `data/applications/{stem}/` (+ `.versions/`) | No | Permanent |
| Ground truth (master resume, lane files, gold resumes) | `profile/ground_truth/` | No | Edited by the user; read per run |
| Prose rules (archetype, standards, rubric, template) | `profile/rules/` | No | Edited by the user; read per run |
| Personal thresholds and labels | `profile/settings.json` | No | Edited by the user |
| Rule structure (lane weights, gate terms, score buckets, page-fit limits, prices) | `rules/*.json` | Yes | Changed by ADR |
| Service token | `data/token.txt` or `.env` | No | Generated once |
| API key | `.env` | No | User-managed |

The split between `profile/rules/` and `rules/` is deliberate: the model reads the **prose** (it contains personal facts such as salary expectations and work-authorisation context, so it stays private), and the code computes with the **numbers** (no personal facts, so they are versioned and reviewable). `career-os-check-profile` prints both so drift is visible. (ADR 0002)

### 4.2 Entity model

```mermaid
erDiagram
  JOB ||--o{ STAGE_EVENT : "history (append-only)"
  JOB ||--o{ PIPELINE_RUN : "screening / generation"
  PIPELINE_RUN ||--o{ LLM_CALL : "cost + usage"
  JOB ||--o{ ARTIFACT : "kit · tex · pdf · scorecard (versioned)"
  JOB }o--o{ CONTACT : "job_contacts"

  JOB {
    text column_key
    text processing_status
    int fit_total
    text verdict
    int resume_score
    text truthfulness
    text rejection_outcome
    text removal_reason
    text stem
  }
  STAGE_EVENT {
    text from_column
    text to_column
    text at
    text actor
    text rejection_outcome
    text reason
  }
  PIPELINE_RUN {
    text kind
    text step
    text status
    text profile_hashes
  }
```

Full DDL: plan §8.

Design rules:
- **Stage events are append-only.** The funnel is computed from events, never from the current column. That is what makes "where do my applications die?" answerable after cards move back and forth (brief §6.2: previous stage "never overwritten").
- **Two independent dimensions per job**: `column_key` (where it is on the board) and `processing_status` (what the system is doing with it). The brief §6.3 requires both.
- **Artifacts are versioned rows plus files.** The four Definition-of-Done files on disk are always the current version, so the folder looks exactly like a Twin `03_Applications/` folder. Older versions move to `.versions/`.
- **Provenance is stored with every run**: `profile_hashes` records which ground-truth files (by hash) the run loaded. Any resume can be traced to the exact facts it was built from.

---

## 5. Job lifecycle

### 5.1 Board columns (user-visible)

```mermaid
stateDiagram-v2
  [*] --> Queue : capture / manual add
  Queue --> ToApply : system — screened ≥60, resume ≥85 and truthful
  Queue --> Removed : system — gate failed / fit <50<br/>user — remove (incl. borderline)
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
  Removed --> Queue : user re-screen
  Removed --> ToApply : user "send anyway" (only if a ready resume exists)
  Applied --> Closed : user — accepted / withdrew / business needs
  Screening --> Closed
  Interview --> Closed
```

`Closed` is not a column. It is an outcome that moves the card to the Archive drawer (ADR 0007). Allowed manual moves are defined once in `career_os/domain/board.py` (plan §7.8) and served to the extension by `GET /meta`; the service rejects anything else with 422.

### 5.2 Processing status (system-visible)

```mermaid
stateDiagram-v2
  [*] --> awaiting_screening
  awaiting_screening --> screening
  screening --> screening_failed : error
  screening_failed --> awaiting_screening : Retry
  screening --> needs_review_borderline : fit 50–59
  screening --> awaiting_generation : fit ≥60
  screening --> none : gate failed / fit <50 (→ Removed)
  needs_review_borderline --> awaiting_generation : Approve
  needs_review_borderline --> none : Remove (→ Removed)
  awaiting_generation --> generating
  generating --> generation_failed : error / refusal
  generation_failed --> awaiting_generation : Retry (resumes at failed step)
  generating --> spend_cap_reached : monthly cap
  screening --> spend_cap_reached : monthly cap
  spend_cap_reached --> awaiting_screening : Retry / cap raised
  spend_cap_reached --> awaiting_generation : Retry / cap raised
  generating --> needs_attention : truthfulness FAIL after fix<br/>or score below threshold after auto-fix<br/>or page fit not reached
  generating --> ready : PASS and score ≥85 (→ To Apply)
  needs_attention --> awaiting_generation : Regenerate
```

Every arrow out of `screening` / `generating` is written to the database before the worker moves on. On start-up, any run still marked `running` is marked `failed` ("service restarted") and its job goes to the matching `*_failed` state, so a crash is visible and retryable instead of silent.

---

## 6. Pipelines

### 6.1 Capture

```mermaid
sequenceDiagram
  actor U as User
  participant P as Popup
  participant C as Content script
  participant B as Background
  participant S as Service
  U->>P: click extension icon
  P->>C: extract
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

### 6.2 Screening (cheap tier)

```mermaid
flowchart LR
  A[Job in Queue<br/>awaiting_screening] --> L[classifyLane<br/>code]
  L --> G{Seniority title gate<br/>code}
  G -- fail --> R1[Removed<br/>GATE FAILED — title<br/>$0 spent]
  G -- pass --> F[Soft flags<br/>code]
  F --> M[Haiku 5.5, effort low<br/>3 gates + evidence map + fit buckets<br/>structured JSON]
  M --> V[Verify quotes<br/>code]
  V --> S[computeFit<br/>code]
  S --> RT{routeAfterScreening<br/>code}
  RT -- gate failed --> R2[Removed<br/>GATE FAILED — gate — JD line]
  RT -- under 50 --> R3[Removed<br/>low score + breakdown]
  RT -- 50 to 59 --> Q[Queue<br/>needs review borderline]
  RT -- 60 or more --> GEN[awaiting_generation]
```

The model chooses **buckets** (for example "mostly_building", "yoe_1_3"); code turns buckets into points with `rules/scoring.json`. The model never produces a total, so totals are reproducible and the formula lives in one place.

### 6.3 Generation (strong tier)

```mermaid
flowchart TB
  start[awaiting_generation] --> research[1 research<br/>Opus + web search<br/>cited markdown]
  research --> kit[2 kit<br/>Opus structured: gates, evidence, soft asks,<br/>fit + likelihood inputs, keyword map, proof links]
  kit --> verify1[verify quotes · compute fit, coverage,<br/>likelihood, verdict · render kit.md]
  verify1 --> gate{any gate failed?}
  gate -- yes --> removed[Removed — GATE FAILED]
  gate -- no --> resume[3 resume<br/>Opus structured: Pass A/B/C, tex, claims]
  resume --> static[static tex checks]
  static --> audit[4 Stage 0<br/>code: quotes + numbers<br/>model: scope, dates, publication, GPA, skills]
  audit -- FAIL --> fixT[one truth fix] --> audit2{re-audit}
  audit2 -- FAIL --> attn[needs_attention]
  audit -- PASS --> fit[5 compile + page-fit loop ≤6 iterations<br/>pdflatex · PAGE METRICS]
  audit2 -- PASS --> fit
  fit -- not reached --> attn
  fit --> score[6 score<br/>Opus judged rows + code format row]
  score --> auto{total &lt;85 or impact &lt;14<br/>or verbs &lt;9?}
  auto -- yes --> fix[one auto-fix · recompile · re-audit · re-score]
  auto -- no --> final
  fix --> final{PASS and ≥85?}
  final -- yes --> ready[To Apply · ready<br/>4 files · junk deleted]
  final -- no --> attn
```

Each numbered step writes its output and `pipeline_runs.step` before the next begins. Retry restarts at the failed step using the stored outputs of earlier steps, so a failure late in the run does not repeat (or re-pay for) research and kit.

### 6.3a Verdict, referral badge and first move

After the kit step, code (not the model) decides what the card recommends. The model only supplies the company type and its judgement inputs.

```mermaid
flowchart TB
  in[likelihood band · missing must-haves · posting age · company type · contacts] --> s{Long-shot or 2+ Missing?}
  s -- yes --> skip[Skip]
  s -- no --> f{posted within 24 h?}
  f -- yes --> now[Apply now<br/>message people afterwards]
  f -- no --> bt{big tech or high-profile AI lab<br/>and no committed referral?}
  bt -- yes --> ref[Apply only with referral]
  bt -- no --> low{band Low and<br/>nobody has replied?}
  low -- yes --> ref
  low -- no --> cov{High/Medium and<br/>coverage ≥80%?}
  cov -- yes --> now2[Apply now]
  cov -- no --> fix[Apply after resume fix]
```

A referral verdict never holds the job back: the resume is still generated and the card reaches To Apply with a **Get referral first** badge. Separately, the card shows a **first move** (who to contact and which message frame) looked up from `rules/networking.json` by company type and freshness. Editing a contact or the posted date recomputes the verdict, badge and first move with no model call.

### 6.4 Manual resume edit

```mermaid
sequenceDiagram
  actor U as User
  participant E as Editor (board)
  participant S as Service
  participant T as pdflatex
  participant M as Opus
  U->>E: edit .tex, Recompile & re-score
  E->>S: PUT /jobs/:id/resume {tex, baseVersion}
  S->>S: version check (409 if stale) · static checks
  S->>S: save tex v(n+1), origin=manual_edit · move old files to .versions/
  S->>T: compile
  T-->>S: log + pdf
  S->>S: PAGE METRICS · line-by-line quote check
  S->>M: Stage 0 audit + rubric score
  M-->>S: results
  S-->>E: new scorecard (+ banner if <85 or FAIL)
```

The card is not demoted after a manual edit; the user sees the consequences and decides (brief §4.4, FR-14).

---

## 7. LLM integration

| Concern | Design | Reason |
|---|---|---|
| Model tiers | Screening `claude-haiku-5-5` (effort `low`). Research, kit, resume, audit, fit edits, scoring `claude-opus-5-5` (effort `high`). Both are settings. | Brief §7.3 asks for a cheap screening model; generation quality decides whether the resume passes the 85 gate. |
| Output shape | Structured outputs (`client.messages.parse` with Pydantic models) for every step except research | Results are validated before use; arithmetic stays in code |
| Thinking | Not configured; both models run adaptive thinking by default. Depth set with `effort`. | Current API: disabled thinking and fixed budgets are rejected on these models |
| Prompt caching | One system block: preamble → archetype → master → lane files (sorted) → standards/rubric/template/gold as needed, with `cache_control`. Job data only in the user message. | Ground truth is the large, stable part of every call in a run and across jobs in the same lane |
| Research | Separate plain-text call with the web search server tool; handles `pause_turn`; uses server-side refusal fallbacks (`fallbacks: "default"`) | Structured outputs cannot be combined with citations |
| Refusals and truncation | `stop_reason` checked on every call; refusal → `generation_failed` with reason; `max_tokens` → failure, not a partial result | Never act on a partial or refused answer |
| Spend | Cost computed per call from `usage` and `rules/pricing.json`, stored in `llm_calls`; monthly cap checked before every call | Brief §10 cost cap that "stops generation, and says so" |
| Provenance | Files placed in the system prompt = "files actually opened in that run"; their hashes stored on the run | Brief A.10 provenance rule |

Planning cost per job (from the brief's targets, at the cached prices in `rules/pricing.json`): screening well under $0.01 with caching; generation targeted under $0.60. Real numbers come from `GET /spend` after the first ten jobs.

### 7.1 Trust model for model output

The model is treated as an untrusted author whose work is checked:

1. **Schema** — Pydantic validates shape and `Literal` enums; counts and ranges are checked in code after parsing.
2. **Quotes** — every proving quote must occur verbatim (after normalising quotes, dashes, bullets and whitespace) in a ground-truth file loaded in this run. Gold resumes and the template are excluded as fact sources.
3. **Numbers** — every number in a resume line must appear, unchanged and with the same `~`, in its verified source line.
4. **LaTeX** — the preamble must match the template; forbidden packages, font and margin changes and em-dashes are rejected before compiling.
5. **Model audit** — a second call checks the Stage 0 rules code cannot express (scope inflation, stretched dates, publication eligibility, GPA rules, removed bullets).
6. **Fail closed** — any failure in 2–5 is a FAIL. A FAIL never reaches To Apply.

---

## 8. Security and privacy

| Threat | Control |
|---|---|
| Another local process or website calls the service | Bound to `127.0.0.1`; bearer token required on every route except `/health`; CORS allows only `chrome-extension://` origins; constant-time token compare |
| API key leaks | Key only in `.env`, read by the service; never sent to the extension; `.env*` gitignored |
| Personal data committed | `profile/*` and `data/` gitignored; pre-commit check rejects staged `profile/` files; fixtures use a synthetic person and employers |
| Personal data in logs | Request logs contain method, path and status only; authorization header redacted; no JD, resume, contact or model text logged |
| Prompt injection from a JD (e.g. "ignore previous instructions") | JD is placed in the user message inside a delimited block and labelled as data; outputs are schema-validated and fact-checked against ground truth, so injected content cannot add claims that pass verification; the system never takes actions outside its own pipeline (no email, no submit) |
| Malicious LaTeX | `-no-shell-escape`; 60-second timeout; compile runs in the job folder only; preamble must match the template |
| Bulk scraping / site ToS | Content scripts only read the active tab after a user action; no background fetching of job sites |

---

## 9. Runtime and operations

| Topic | Design |
|---|---|
| Environment | `uv` manages the Python environment and lockfile (`service/uv.lock`); `cd service && uv sync`. |
| Start | `cd service && uv run career-os` (Uvicorn on `127.0.0.1:4317`). For development, `uv run uvicorn career_os.app:create_app --factory --reload --host 127.0.0.1 --port 4317`. A Windows Task Scheduler entry "at log on" is optional and set up by the user. |
| Extension install | `cd extension && npm install && npm run build`, then Chrome → Extensions → Developer mode → Load unpacked → `extension/dist/` |
| Health | `GET /health` reports profile status, `pdflatex` path/version, whether an API key is set. Shown on the board Settings page. |
| Concurrency | One screening and one generation at a time (two independent lanes). Enough for ~150 jobs/month; keeps spend predictable and logs readable. |
| Backup | Copy `data/` and `profile/` (both are outside git). |
| Upgrades | SQL migrations numbered and applied on start; never edit an applied migration. |
| Windows specifics | All paths built with `node:path`; `pdflatex` path from `LATEX_BIN`; CRLF normalised to LF when loading profile files so hashes and quote checks are stable. |

---

## 10. Quality attributes and how they are met

| Attribute | Target (brief §11) | How |
|---|---|---|
| Capture speed | < ~10 s, ≤ 1 manual field | JSON-LD first, site DOM second, prefilled popup |
| Screening latency | < ~1 min | Code gates first, one Haiku call with cached ground truth |
| Generation latency | < ~5 min | One run, cached context across steps, page-fit loop capped at 6 compiles |
| Truthfulness | 0 untruthful resumes in To Apply | §7.1 trust model; To Apply only on PASS |
| Quality gate | 0 resumes under 85 in To Apply | Finalize step checks the code-computed total |
| Cost | ~$0.01 screening, < $0.60 generation, $15–40/month | Tiered models, caching, $0 seniority gate, cap |
| Funnel answers "where do applications die?" | Yes | Append-only stage events with rejection outcome and removal reason |
| Changeability | Editing a rule changes behaviour next run | `profile/` read per run; `rules/*.json` read at start; formulas in `career_os/domain/` |

---

## 11. Decision log

ADRs live in `docs/architecture/adr/`. These are to be written from the decisions in plan §2 and accepted by the user before Phase 1.

| ADR | Decision |
|---|---|
| 0001 | Backend `service/`: Python 3.12+, FastAPI, Uvicorn, Pydantic v2, stdlib `sqlite3`, `anthropic` SDK, uv, pytest. Extension `extension/`: TypeScript, Chrome MV3, Vite, React. All rules live in the backend. Local service instead of extension-only. |
| 0002 | Twin is an archive. Personal ground truth and prose rules copied once into gitignored `profile/`; numeric rule structure committed in `rules/*.json`. |
| 0003 | Artifacts in `data/applications/{stem}/` with the same four-file layout as Twin; prior versions in `.versions/`. |
| 0004 | Anthropic API key billing; Haiku 5.5 for screening, Opus 5.5 for generation; both configurable. |
| 0005 | Chrome only; capture for Greenhouse, Lever, Ashby, plus JSON-LD for Workday and career pages. No LinkedIn extractor in v1 (manual add). |
| 0006 | v1 resume editing is raw LaTeX with recompile and re-score. |
| 0007 | Accepted / Withdrew / Closed-business-needs are Closed outcomes, not a column. |
| 0008 | Whole-word reading of the seniority title gate. |
| 0009 | Verdict rules: Skip first; posted within 24 h → Apply now; older big tech → referral first unless committed; others → referral first only when Low and nobody replied. A referral verdict still generates the resume and lands in To Apply with a badge. |
| 0010 | Card shows a first networking move by company type (`rules/networking.json`); no message drafting in v1; networking files kept in `profile/networking/` for later. |

Open items not decided here: structured bullet editing (Later), JobRadar feed contract (Later), Google Sheet import (not planned), word-boundary lane matching (would change A.3 behaviour; needs its own ADR).
