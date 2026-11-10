# twin: Product and Technical Plan (v2)

> **Status:** Sections 1–8 confirmed by Priya (2026-11-05). Sections 5–9 (work packages, tests, waves, prompts) are in the companion file `implementation_plan_v2.md`.
> **Owner:** Priya Balakrishnan. **Planner:** Claude Opus 5.5. **Builders:** Claude Sonnet 5.5 (medium effort), 2–3 parallel branches per wave.
> **Sources of truth, in order:** `docs/product_brief_v2.md` (v2.3) → `docs/design/ui_ux_design.md` (v2.3) → `docs/design/career-os-demo.html` → this file → `docs/plans/roadmap-v2.md` (partly superseded) → `docs/architecture/architecture.md` (v1).
> **Naming:** the product is **twin**. The code, repo, folders, Python package (`career_os`) and runs stay **career-OS**. **Twin** (capital T) is the facts folder at `C:\Users\bpriy\OneDrive\Documents\Twin`, shown in the app as **Memory**.

## How to use this file

- This file is the **what and why**: the audit, the architecture decisions (ADRs), the data model with full DDL, and every contract (API, shared TypeScript types, bridge file formats, rules files, settings keys).
- `implementation_plan_v2.md` is the **how**: work packages, step-by-step instructions with code, tests, waves and the Sonnet prompts. Each work package there cites the sections here that it implements.
- A coding agent must treat every table, column, endpoint, type name, field name, settings key and file path in this file as **exact**. When something here looks wrong, the agent **stops and reports**. It never guesses.

## Contents

1. [Repo audit](#1-repo-audit)
2. [Architecture](#2-architecture)
3. [Data model and migrations](#3-data-model-and-migrations)
4. [Contracts](#4-contracts)
- [Appendix P: planning decisions](#appendix-p-planning-decisions)

---

## 1. Repo audit

Verified on 2026-11-05 against the repo (branch `feat/phase-5` = `origin/main` @ `ad957e2` content), the live database (read-only), the Twin folder, and career-ops on GitHub at commit `35b7c53`.

### 1.1 Baseline

| Item | Finding |
|---|---|
| Git | Local `main` is **4 commits behind** `origin/main` (PR #8 "Phase 5" is merged on GitHub). `origin/main` and `feat/phase-5` have the same files. |
| Untracked | `docs/product_brief_v2.md`, `docs/design/` (UI spec and demo), `docs/plans/roadmap-v2.md`, `docs/plans/implementation_planning_prompt.md`, `_to_delete/`. **Setup step 0 commits the docs to `main`** (decision PL-D1). |
| Service checks | `uv run ruff check .` clean; `uv run ruff format --check .` clean (140 files); `uv run pytest -q`: **467 passed in 183 s**, plus 1 `SyntaxWarning` (`tests/domain/test_verify.py:121`, unescaped `\>`). |
| Extension checks | `npm run typecheck` clean; `npm test`: **46 passed (9 files)**; `npm run build` OK. |
| CI | `.github/workflows/ci.yml`: service job (uv sync --locked, ruff check, ruff format --check, pytest) and extension job (Node 22, npm ci, build, typecheck, test) on Ubuntu. |
| Pre-commit | `.githooks/pre-commit` blocks commits under `profile/`. It needs `git config core.hooksPath .githooks` in each clone or worktree. |

### 1.2 Toolchain

| Tool | Installed | Needed | Status |
|---|---|---|---|
| Python | 3.13.1 via uv 0.7.17 | `>=3.12` (pyproject) | OK |
| Node | v22.17.0, npm 11.1.0 | career-ops `^22.13.0 \|\| >=23.4.0` | OK |
| Front end | React 19.3, TypeScript 7.0, Vite 8.3, Vitest 5.0, jsdom 29 | — | Reused for `web/` |
| pdflatex | TinyTeX (`LATEX_BIN` in `.env` ends with a stray `.`; Windows tolerates it) | — | OK |
| Playwright | not installed | career-ops pins `playwright@1.64.1`; UI checks | Installed in Phase A (web tests) and Phase B (vendor) |
| git | 2.46.0.windows.1 (`git fetch` prints a harmless `credential-manager-core` warning) | — | OK |

### 1.3 Service map (`service/src/career_os/`, ≈7,400 lines)

| Package | Files | Today | Brief §8 |
|---|---|---|---|
| `domain/` (pure) | `gates capability preferences likelihood routing lanes keywords truth verify kit board card dedupe models types settings slug page_metrics` | Scoring v2, Stage 0, board transitions | Keep. Add DEC-2 tier, PRE-2 provenance, DIS-3 triage. |
| `worker/` | `loop screen generate(704) resume_edit steps card versions` | `Worker.run_forever()` polls every 2 s. Two lanes (screening, generation), one job each, via `asyncio.to_thread`. **No time-based scheduling.** | Add scheduler, task lane, housekeeping lane. |
| `llm/` | `client context schemas providers/{base,anthropic_provider,openai_provider}` | `Llm.structured()` and `Llm.research()` are the only provider entry points. Spend cap guarded. Anthropic `cache_control` caching **already implemented**. | Add tracing and prompt IDs. |
| `prompts/` | `preamble screening research kit resume audit fix fit_edit regenerate scoring` | Plain f-string builders. **No IDs or versions.** | OBS-2. |
| `api/` | `jobs contacts funnel resume artifacts settings meta auth health` | 19 routes. Bearer token. OpenAPI snapshot test. | Keep, plus new routers. |
| `db/` | `connection migrate repo(1,204 lines, 72 methods) migrations/001–004` | Only place with SQL | Extend. |
| `latex/`, `render/` | `compile fit checks verify_toolchain`, `kit scorecard` | One-page fit loop, scorecard | Keep. |
| top level | `app.py config.py rules.py profile.py __main__.py` | Reads the `profile/` **copy** of Twin. Rules validated at start-up (`rules.rulesVersion` = hash of scoring.json + gates.json). | Twin read directly (ADR-0022). |

Layering rules enforced by `service/tests/test_layering.py`: (1) `domain/` and `rules.py` import nothing else from `career_os`; (2) only `app.py` imports `api/`; (3) only `db/` contains SQL strings; (4) only `llm/providers/*` import `anthropic` or `openai`.

### 1.4 Data (live database, read-only)

- Applied migrations: `001_init.sql`, `002_scoring_v2.sql`, `003_title_review.sql`, `004_regenerate_request.sql`.
- Tables: `jobs`, `stage_events`, `contacts`, `job_contacts`, `pipeline_runs`, `artifacts`, `llm_calls`, `settings`, `schema_migrations`.
- Rows: jobs 9, stage_events 11, contacts 0, pipeline_runs 27, artifacts 9, llm_calls 69. `data/applications/` holds 5 folders.
- `llm_calls.purpose` values in use: `screening research kit resume audit consistency_check fit_edit autofix truth_fix score`.
- Live settings: `model.screening = gpt-6-luna`, `model.generation = gpt-6.1-sol` (OpenAI), `spend.monthlyCapUsd = 40`.
- `jobs.column_key` CHECK: `queue,to_apply,applied,screening,interview,rejected,removed` (**no `offer`**). `contacts.status` CHECK: `not_contacted,messaged,replied,referral_committed`.

### 1.5 Extension (`extension/`, ≈4,700 lines)

- MV3. Entries: popup (`src/popup`), options (`src/options`, Models page), board page (`src/board`: `App Board Card Detail(671) Dialogs moves Funnel Settings ResumeEditor Archive`), background service worker, one IIFE content script.
- Capture extractors: Greenhouse, Lever, Ashby, JSON-LD. (A Workday fixture exists, but there is no Workday extractor; out of scope.)
- `src/api.ts` calls `http://127.0.0.1:4317` with a token from `chrome.storage.local`. `src/messages.ts` (`callService`, `errorText`, `OFFLINE_MESSAGE`). `src/types.ts` (416 lines) is a hand-written mirror of the API.
- CORS (`app.py`) allows `^chrome-extension://[a-p]{32}$` only.
- Styling: `src/ui.css` and `src/board/board.css`, an older system-ui, rounded design. None of the UI §6 tokens exist yet.

### 1.6 Twin, profile, career-ops

- **Twin** at `C:\Users\bpriy\OneDrive\Documents\Twin` (`.env` `TWIN_ROOT`). It **is a git repo**, under OneDrive.
  - `02_Resume_System/General_Resume/` holds `20260818_General_FullStack_AI_Engineer_Resume.tex`, `20260824_General_Research_Engineer_Resume.tex` (+ `.pdf`), and three more PDFs with mixed names.
  - `03_Applications/` has 174 entries. `TRACKER.md` lists 162 rows, and **every status is `Unknown`** (no applied dates; company and role in one string).
  - `JobRadar/config/` contains only `*.example` files.
- **profile/**: a copy made by `scripts/import_twin.py` (allowlisted files plus `IMPORT_MANIFEST.json` hashes), and `profile/settings.json` (hand-made from `rules/profile-settings.template.json`).
- **career-ops** `35b7c53` (v1.38.0, 2026-11-04): 3,106 files, 46 MB (`tests/` 18 MB, `docs/` 8 MB, `web/` 4 MB, `modes/` 3.3 MB, `providers/` 1.6 MB). Every path named in brief §6/§7 exists. `vendor/`, `NOTICE.md` and a bridge do not exist yet.

### 1.7 Gaps and doc/code mismatches (resolved by this plan)

| # | Mismatch | Resolution |
|---|---|---|
| M1 | Brief §8 lists migrations 001–003; repo has 004. Roadmap-v2 says 004 adds Offer; it does not. | New migrations start at 005 (§3). Offer is added in 007. |
| M2 | Brief stage names differ from `column_key` values. | Keep values; map labels (§3.3). Add `offer`. |
| M3 | `closed_outcome='accepted'` overlaps Offer accepted/declined. | `offer_outcome` column; accepting also sets `closed_outcome='accepted'`. |
| M4 | Brief puts `decision_log.py` and `feedback.py` in `domain/` (breaks layering rules 1 and 3). | New `obs/` package; domain returns pure `Decision` objects (ADR-0028). |
| M5 | `llm_calls.run_id` is an integer FK to `pipeline_runs`; brief wants a run ID for any group of calls. | Add `run_uid TEXT` (ADR-0029). |
| M6 | Brief says "add prompt caching"; it exists for Anthropic. | No work; OpenAI caches automatically. |
| M7 | Brief SET-1 defaults (Anthropic, $15) vs live (OpenAI, $40). | Provider-neutral; live values kept; brief defaults only on a fresh install (PL-D2). |
| M8 | Twin read only via `profile/` copy (ADR 0002, `.env.example`). | Read and write Twin directly (ADR-0022). |
| M9 | Targets and Tier A rule in `profile/settings.json` (brief) vs editable settings in SQLite. | All editable settings in SQLite (ADR-0023). |
| M10 | Roadmap-v2 still has prep packs and JobRadar import. | Brief v2 wins (PB-D15, PB-D25). |
| M11 | README says "pre-implementation"; architecture.md is v1; no ADR for web UI, Node or bridge. | ADRs 0017–0036 (§2); README updated in Phase A. |
| M12 | Insights needs ≥20 applications per group; DB has 9 jobs. | Import past applications (PL-D3, §3.3 migration 007, WP in Phase A). |
| M13 | Brief calls `dead-boards.mjs` RUN, but it is a **library** (exports, no CLI). | Used indirectly through `scan.mjs` and `verify-portals.mjs`; not run directly. |
| M14 | Brief lists `fetch-jd.mjs` as PORT (extension) only. | Also **RUN** from the service for Discover → Evaluate (§4.20). |
| M15 | `scan-history.tsv` is positional; the header may be shorter than newer rows; cells are formula-escaped. | Reader uses the declared 15-column order and un-escapes (§4.20). |
| M16 | `check-liveness.mjs` prints text only, no JSON. | Parse its text lines with a strict regex, fixture-tested; always pass `--no-record` (§4.20). |
| M17 | Moving to Rejected: UI asks "Rejected from?"; API derives the outcome from the source column. | `MoveBody.rejectionOutcome` optional override (§4.3). |

---

## 2. Architecture

### 2.1 System context

```mermaid
flowchart LR
  P((Priya))
  subgraph Laptop["Priya's laptop (everything local)"]
    CH[Chrome + twin extension<br/>popup, capture, apply fill]
    WEB[twin web UI<br/>http://127.0.0.1:4317/app/]
    SVC[career-OS service<br/>FastAPI + worker + SQLite]
    NODE[Node 22 subprocess<br/>vendor/career-ops scripts]
    TW[(Twin folder<br/>OneDrive, git repo)]
    DATA[(data/<br/>SQLite, artifacts, traces, logs,<br/>career-ops-root)]
  end
  LLM[Anthropic / OpenAI APIs]
  ATS[Public ATS APIs<br/>Greenhouse, Lever, Ashby, …]
  LI[LinkedIn pages<br/>visible DOM only]
  P --> CH & WEB
  CH -- Bearer token --> SVC
  WEB -- session cookie --> SVC
  SVC -- spawn, allowlisted env --> NODE
  NODE -- HTTP, zero tokens --> ATS
  SVC -- evaluation and writing only, capped --> LLM
  SVC <--> TW
  SVC <--> DATA
  NODE <--> DATA
  CH -. reads visible page .-> LI
```

Rules shown in the diagram: nothing leaves the laptop except model calls (capped, traced) and public ATS fetches (zero tokens). The extension never sends or submits anything. Node never touches SQLite.

### 2.2 Containers and components

```mermaid
flowchart TB
  subgraph EXT["extension/ (MV3)"]
    POP[popup: Job / Person tabs]
    CS[content scripts:<br/>capture, linkedin-profile, apply/]
    BG[background: API relay]
    OPT[options: port + token]
  end
  subgraph WEBAPP["web/ (React SPA, served at /app/)"]
    SHELL[App shell: nav, status strip, theme]
    PAGES[Today · Jobs · People · Interviews · Insights · Memory · Settings]
  end
  SHARED["shared/: types, http core, routes, theme.css, moves"]
  subgraph SERVICE["service/src/career_os"]
    API[api/* routers]
    WK[worker/: loop, scheduler, screen, generate, tasks]
    DOM[domain/: pure rules and decisions]
    LLMC[llm/client: the only model entry point]
    PR[prompts/: versioned]
    BR[bridge/: career-ops runner, writers, readers, ingest]
    OBS[obs/: trace, prompts, decisions, feedback, events, logging, redact, retention]
    DB[db/: repo + migrations]
    TWN[twin_paths, twin_write, profile]
  end
  POP & CS --> BG --> API
  PAGES --> API
  WEBAPP & EXT --> SHARED
  API --> WK & DOM & DB & OBS & TWN
  WK --> DOM & DB & LLMC & BR & OBS & TWN
  LLMC --> PR & OBS
  BR --> DB & OBS
  OBS --> DB
```

### 2.3 Module layering (updated rules)

```mermaid
flowchart LR
  app --> api
  api --> worker & domain & db & obs & bridge & llm & twin
  worker --> domain & db & llm & latex & render & profile & obs & bridge & twin
  llm --> prompts & domain & obs
  bridge --> db & obs & rules
  obs --> db & rules
  twin --> rules
  profile --> rules & twin
  latex --> domain
  render --> domain
  domain --> rules
  classDef pure fill:#e8f5e9,stroke:#2e7d32
  class domain,rules pure
```

`twin` here means the modules `twin_paths.py` and `twin_write.py`. `test_layering.py` gains three rules:

| Rule | Statement | Check |
|---|---|---|
| 5 | Only `career_os.llm.client` imports `career_os.llm.providers` | AST import scan |
| 6 | Provider methods `.structured(` and `.research(` are called only inside `Llm._invoke` | AST: find `Call` nodes whose `func.attr` is `structured`/`research` on an expression rooted in `self._provider(`; they must sit inside `FunctionDef _invoke` |
| 7 | Only `career_os.bridge.runner` imports `subprocess` and mentions `"node"` (except `latex/compile.py`, `latex/verify_toolchain.py`, `twin_write.py` for `git`) | AST import scan with an allowlist |

### 2.4 Runtime view

```mermaid
flowchart LR
  subgraph proc["one Python process: uv run career-os"]
    UV[uvicorn event loop<br/>API requests in thread pool]
    W[Worker.run_forever<br/>every 2 s]
    L1[lane: screening]
    L2[lane: generation]
    L3[lane: tasks<br/>bridge runs, imports]
    L4[lane: housekeeping]
    S[schedule.py<br/>scan slots, daily jobs]
  end
  W --> L1 & L2 & L3 & L4
  S -->|queues worker_tasks| L3
  L3 -->|subprocess| N[node scan.mjs …]
```

Each lane runs at most one unit at a time in `asyncio.to_thread`. Lanes are independent, so a 15-minute scan never blocks screening.

### 2.5 Decision summary

| ADR | Title | Phase |
|---|---|---|
| 0017 | Web UI package `web/` + `shared/` code | A |
| 0018 | Serve the SPA at `/app/` from the service | A |
| 0019 | Session cookie for the web UI | A |
| 0020 | In-house router; polling data hooks | A |
| 0021 | One theme file; self-hosted fonts | A |
| 0022 | Read Twin directly; atomic write-back with git commits | A |
| 0023 | All editable settings in SQLite; six model groups | A |
| 0024 | Vendor career-ops as a pruned committed copy | B |
| 0025 | Bridge runtime and managed data root | B |
| 0026 | Worker scheduler and `worker_tasks` queue | A (scheduler, housekeeping) / B (tasks) |
| 0027 | Logging and error responses | A |
| 0028 | `obs/` package; pure decisions; layering 5–7 | A |
| 0029 | Model-call tracing in one choke point | A |
| 0030 | Prompt registry with lock file | A |
| 0031 | Decision log with dedup and overrides | A |
| 0032 | Feedback signals | A |
| 0033 | Pipeline events and daily JSONL logs | A |
| 0034 | Privacy, redaction, retention, size caps | A |
| 0035 | Developer view and eval replay | F |
| 0036 | Contracts-first scaffolding per phase; fake LLM provider | A |

Each ADR below is written to `docs/architecture/adr/00NN-<slug>.md` by the Phase A contracts work package, using the existing template (`0000-template.md`: Status, Context, Decision, Consequences).

### 2.6 ADRs

#### ADR-0017: Web UI in `web/`, shared code in `shared/`

**Context.** The brief replaces the extension board page with a full web UI (Today, Jobs, People, Interviews, Insights, Memory, Settings). Extension pages live at `chrome-extension://…` and can't be opened from another device or tab-shared easily; the board's React code and types should be reused.

**Decision.**
- New Vite + React app at `web/` with the extension's exact versions. `web/package.json`:

```json
{
  "name": "twin-web",
  "private": true,
  "type": "module",
  "scripts": {
    "dev": "vite",
    "build": "vite build",
    "typecheck": "tsc --noEmit",
    "test": "vitest run",
    "e2e": "playwright test"
  },
  "dependencies": {
    "react": "^19.3.1",
    "react-dom": "^19.3.1",
    "@fontsource/young-serif": "<exact version, ≥2 weeks old>",
    "@fontsource/atkinson-hyperlegible": "<exact version, ≥2 weeks old>",
    "@fontsource/ibm-plex-mono": "<exact version, ≥2 weeks old>"
  },
  "devDependencies": {
    "@types/react": "^19.3.0",
    "@types/react-dom": "^19.3.0",
    "@vitejs/plugin-react": "^6.1.2",
    "@playwright/test": "<exact version, ≥2 weeks old>",
    "jsdom": "^29.1.1",
    "typescript": "^7.0.2",
    "vite": "^8.3.5",
    "vitest": "^5.0.5"
  }
}
```

- New top-level `shared/` folder with TypeScript source only (no `package.json`). Both apps import it as `@shared/...`:

```jsonc
// web/tsconfig.json and extension/tsconfig.json (added keys)
{ "compilerOptions": { "baseUrl": ".", "paths": { "@shared/*": ["../shared/*"] } }, "include": ["src", "../shared"] }
```

```ts
// web/vite.config.ts and extension/vite.config.ts (added)
resolve: { alias: { "@shared": fileURLToPath(new URL("../shared", import.meta.url)) } },
```

- `shared/` layout:

```
shared/
  types/        index.ts + one file per area (§4.1)
  http.ts       errorText(), OFFLINE_MESSAGE, ApiReply<T>
  routes.ts     typed route table (ADR-0020)
  moves.ts      board move rules text (moved from extension/src/board/moves.ts)
  theme.css     tokens + component classes (ADR-0021)
  format.ts     money(), ago(), dateShort(), minutes()
```

- `extension/src/types.ts` becomes `export * from "@shared/types";` so existing imports keep working.
- `extension/src/board/*` moves to `web/src/jobs/board/` in Phase A. The extension board page entry (`board` in `extension/vite.config.ts`) and its files are deleted once Jobs › Board view passes its checks. Options keeps only port and token; the Models editor moves to web Settings.
- The popup gets an **Open twin** link to `http://127.0.0.1:<port>/app/today`.

**Consequences.** Two front-end packages share one source of types. No npm workspaces. The extension keeps building on its own.

#### ADR-0018: Serve the SPA at `/app/`

**Decision.**
- `web/vite.config.ts` sets `base: "/app/"` and `build.outDir: "dist"`.
- New `service/src/career_os/api/webapp.py` (mounted by `app.py`, **no token dependency**):

```python
"""Serves web/dist at /app/ (ADR-0018) and issues the session cookie (ADR-0019)."""
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse

from career_os.api.auth import COOKIE, session_value

router = APIRouter(include_in_schema=False)
LOCAL_HOSTS = {"127.0.0.1", "localhost"}
NOT_BUILT = (
    "<!doctype html><meta charset=utf-8><title>twin</title>"
    "<p>The web UI is not built yet. Run <code>npm run build</code> in <code>web/</code>.</p>"
)


def _dist(request: Request) -> Path:
    return request.app.state.cfg.repo / "web" / "dist"


@router.get("/app")
@router.get("/app/{path:path}")
def app_page(request: Request, path: str = ""):
    if request.url.hostname not in LOCAL_HOSTS:  # DNS-rebinding guard
        raise HTTPException(403, "twin only answers on 127.0.0.1 or localhost")
    dist = _dist(request)
    candidate = (dist / path).resolve()
    if path and candidate.is_file() and dist.resolve() in candidate.parents:
        return FileResponse(candidate)  # hashed assets, fonts
    index = dist / "index.html"
    if not index.is_file():
        resp = HTMLResponse(NOT_BUILT)
    else:
        resp = FileResponse(index, headers={"cache-control": "no-store"})
    resp.set_cookie(COOKIE, session_value(request.app.state.cfg.token),
                    httponly=True, samesite="strict", path="/")
    return resp
```

- The API keeps its current root paths (`/jobs`, `/settings`, …). UI routes all start with `/app/`, so there is no collision.
- Development: `cd web && npm run dev` serves on `http://127.0.0.1:5173/app/` and proxies every non-`/app` path to `http://127.0.0.1:4317` (Vite `server.proxy`). In dev, the cookie is obtained by opening `http://127.0.0.1:4317/app/` once (same host, cookie path `/`).

#### ADR-0019: Session cookie for the web UI

**Decision.** `api/auth.py` accepts either the extension's Bearer token or the web cookie. Cookie-authenticated **non-GET** requests must also carry `X-Twin: 1` (a custom header forces a CORS preflight from any other origin, which fails), on top of `SameSite=Strict`.

```python
COOKIE = "twin_session"


def session_value(token: str) -> str:
    return hashlib.sha256(f"twin-session:{token}".encode()).hexdigest()


async def require_token(request: Request, authorization: str = Header(default="")) -> None:
    expected = request.app.state.cfg.token
    supplied = authorization.removeprefix("Bearer ").strip()
    if supplied and secrets.compare_digest(supplied.encode(), expected.encode()):
        return
    cookie = request.cookies.get(COOKIE, "")
    if cookie and secrets.compare_digest(cookie.encode(), session_value(expected).encode()):
        if request.method != "GET" and request.headers.get("x-twin") != "1":
            raise HTTPException(status_code=403, detail="missing X-Twin header")
        return
    raise HTTPException(status_code=401, detail="unauthorized")
```

`web/src/lib/api.ts` always sends `credentials: "same-origin"` and `X-Twin: 1`.

#### ADR-0020: In-house router and polling hooks

**Decision.**
- `shared/routes.ts` is the single route table. `web/src/lib/router.ts` implements `useRoute()`, `navigate(href)` and `<Link>` with the History API (~80 lines). No react-router.

```ts
// shared/routes.ts
export type JobStep = "decide" | "prepare" | "reach" | "apply" | "followup";
export type JobsTab = "discover" | "in-progress" | "applied" | "board" | "companies";

export type Route =
  | { name: "today" }
  | { name: "jobs"; tab: JobsTab }
  | { name: "job"; id: number; step: JobStep }
  | { name: "people" }                       // To contact
  | { name: "people-everyone" }
  | { name: "person"; id: number }
  | { name: "campaigns" }
  | { name: "campaign"; id: number }
  | { name: "interviews" }
  | { name: "insights" }
  | { name: "memory"; path: string | null }
  | { name: "settings" }
  | { name: "settings-developer" }
  | { name: "not-found" };

export const SECTION_OF: Record<Route["name"], "today" | "jobs" | "people" | "interviews" | "insights" | "memory" | "settings"> = {
  today: "today", jobs: "jobs", job: "jobs", people: "people", "people-everyone": "people", person: "people",
  campaigns: "people", campaign: "people", interviews: "interviews", insights: "insights", memory: "memory",
  settings: "settings", "settings-developer": "settings", "not-found": "today",
};

export function parse(pathname: string): Route { /* exact patterns in §4.2 (route patterns table) */ }
export function href(r: Route): string { /* inverse of parse; always starts with /app/ */ }
```

- Data: `web/src/lib/api.ts` (`apiGet`, `apiSend`) and `web/src/lib/useApi.ts`:

```ts
export function useApi<T>(path: string | null, opts?: { pollMs?: number }): {
  data: T | null; error: string | null; loading: boolean; reload: () => Promise<void>;
}
```

- Poll intervals: header status strip 5 s; Today and Discover 10 s; a job page 3 s while any `processingStatus` is `screening`/`generating`, else 15 s; everything else on demand (`reload()` after actions). No SSE or websockets.

#### ADR-0021: Theme

**Decision.**
- `shared/theme.css` starts with the demo's `:root` token block **verbatim** (`docs/design/career-os-demo.html` lines 13–36): light tokens, the dark block under `@media (prefers-color-scheme: dark){:root:not([data-theme="light"]){…}}`, `:root[data-theme="dark"]{…}`, and the per-section `--sec` mapping, which in the product is set on `<body data-section="…">` instead of `data-view`.
- Below the tokens, the same file defines the UI §3 component classes (exact list in `implementation_plan_v2.md` WP A-UI0): `.panel`, `.panel.attn`, `.btn`, `.btn.primary`, `.btn.danger`, `.chip` + `.c-ok/.c-warn/.c-camp/.c-bad`, `.tag` + `.t-interview/.t-reply/.t-apply/.t-campaign`, `.stepper`, `.queue-row`, `.draft-box`, `.toast`, `.inline-confirm`, `.progress`, `.tabbar` (phone), `.hl-title` (highlighter stroke), `.mono`.
- Fonts are imported once in `web/src/main.tsx` and `extension/src/popup/main.tsx`:

```ts
import "@fontsource/young-serif/400.css";
import "@fontsource/atkinson-hyperlegible/400.css";
import "@fontsource/atkinson-hyperlegible/700.css";
import "@fontsource/ibm-plex-mono/400.css";
import "@fontsource/ibm-plex-mono/500.css";
import "@shared/theme.css";
```

- Theme switch: System · Light · Dark. Sets or removes `document.documentElement.dataset.theme` and stores `localStorage["twin.theme"]` inside `try/catch`.

#### ADR-0022: Twin read directly; atomic write-back with git commits (amends ADR 0002)

**Context.** PRE-3 (contest), MEM-3 (edit) and PRE-5 (answer bank) write facts; the next run must read them. The Twin folder is a git repo inside OneDrive.

**Decision.**
- `service/src/career_os/twin_paths.py` owns the **one** map from logical files to Twin paths (today's `import_twin.py` allowlist plus new entries):

```python
TWIN_FILES: dict[str, str] = {
    "master": "02_Resume_System/Master_Resume.md",
    "lane:agentic": "02_Resume_System/Role_Variants/Role_1_Agentic_AI_Engineer.md",
    "lane:aiml": "02_Resume_System/Role_Variants/Role_2_AIML_Engineer.md",
    "lane:fullstackai": "02_Resume_System/Role_Variants/Role_3_FullStack_AI_Engineer.md",
    "lane:applied": "02_Resume_System/Role_Variants/Role_4_Applied_GenAI_Engineer.md",
    "lane:swe": "02_Resume_System/Role_Variants/Role_5_Software_Engineer_FullStack.md",
    "lane:research": "02_Resume_System/Role_Variants/Role_6_Research_Engineer.md",
    "lane:data": "02_Resume_System/Role_Variants/Role_7_Data_Engineer.md",
    "archetype": "01_Profile/candidate_archetype.md",
    "standards": "02_Resume_System/Resume_Standards.md",
    "rubric": "02_Resume_System/Resume_Scoring_Rubric.md",
    "template": "02_Resume_System/Resume_Template.tex",
    "networking_strategy": "06_Networking/Networking_Strategy.md",
    "outreach_frames": "06_Networking/Outreach_Message_Frames.md",
    "followup_guide": "06_Networking/Application_Follow_Up_Email_Guide.md",
}
TWIN_DIRS: dict[str, str] = {
    "gold": "02_Resume_System/Gold_Resumes",
    "general_resumes": "02_Resume_System/General_Resume",
    "applications": "03_Applications",
}
APP_FILES: dict[str, str] = {  # files the app creates in Twin ("Built by the app")
    "answer_bank": "10_twin_app/Answer_Bank.md",          # PL-D13
    "interview_records": "10_twin_app/Interview_Records.md",
}
```

- `profile.py` reads from `Path(settings["twin.root"])` through `TWIN_FILES`. `profile/settings.json` stays where it is. `scripts/import_twin.py` and `profile/ground_truth`, `profile/rules`, `profile/networking` are retired (the scripts are deleted; the folders are left alone on disk and stay git-ignored). Every run keeps snapshotting `{path: sha256}`.
- `service/src/career_os/twin_write.py` is the **only** writer:

```python
@dataclass(frozen=True)
class TwinWrite:
    rel_path: str            # Twin-relative, forward slashes
    new_text: str
    base_sha: str | None     # sha256 of the text the caller read; None for a new file
    source: Literal["contest", "edit", "answer_bank", "interview"]
    summary: str             # commit message tail, e.g. "add fact to Experience › Deloitte"
    section: str | None = None
    job_id: int | None = None


@dataclass(frozen=True)
class TwinWriteResult:
    after_sha: str
    git_status: Literal["committed", "not_committed_local_edits", "not_a_repo", "failed"]
    git_commit: str | None


class StaleTwinFile(Exception): ...   # file changed since read → API 409 code "stale"


def write(root: Path, w: TwinWrite) -> TwinWriteResult: ...
```

  Steps inside `write()`: resolve the path and refuse anything outside `root` → read the current bytes, normalise CRLF→LF, compare the sha with `base_sha` (mismatch → `StaleTwinFile`) → write `<file>.twin-tmp` → `os.replace` with 3 retries at 0.2 s, 0.6 s, 1.5 s on `PermissionError` (OneDrive locks) → git step → return.

- **Git step (PL-D5 = commit per change):** `git -C <root> status --porcelain -- <rel_path>` *before* writing. If the file already had uncommitted edits, skip the commit and return `not_committed_local_edits`. Otherwise, after writing: `git -C <root> add -- <rel_path>` and `git -C <root> commit -m "twin(app): <summary>" --author "twin app <twin-app@localhost>" -- <rel_path>`. A non-zero exit returns `failed` (the file is still written). `git` runs with a 20 s timeout and `CREATE_NO_WINDOW`.
- The caller records a `twin_changes` row (§3) with the result.

#### ADR-0023: Settings live in SQLite; six model groups

**Decision.**
- Everything editable in the app is a row in `settings` (key → string). §3.6 is the full catalogue with defaults and validation. `profile/settings.json` keeps candidate facts only; it gains a `contact` block for APP-1 (§4.15).
- Model selection moves from 2 steps to **6 groups**: `screening`, `research`, `kit`, `resume`, `audit`, `outreach`. Mapping of call sites:

| Prompt / call | Group |
|---|---|
| `screening` | screening |
| `research` (web search) | research |
| `kit` | kit |
| `resume`, `fit_edit`, `regenerate`, `fix`, `truth_fix`, `autofix` | resume |
| `audit`, `consistency_check`, `score` | audit |
| outreach notes, follow-up emails, answers, cover letter, contest match/rewrite, reply (none: code) | outreach |

- Migration 006 copies existing values (§3.4). Fresh-install defaults: Haiku 5.5 for screening, research, kit, outreach; Opus 5.5 for resume and audit; cap $15.

#### ADR-0024: Vendor career-ops as a pruned committed copy

**Decision.**
- `scripts/vendor_career_ops.py --commit 35b7c53` downloads `https://codeload.github.com/career-ops-hq/career-ops/tar.gz/<commit>` into the scratch/temp folder, extracts it into a fresh empty directory, copies the **kept set** into `vendor/career-ops/`, and writes `vendor/career-ops/VENDOR.json`.
- **Kept set:** every root `*.mjs`; `lib/`, `providers/`, `plugins/`, `modes/`, `templates/`, `config/`; `web/src/lib/apply/`; `docs/*.md` (top level of `docs/`, no images); every root `*.json` (the scripts read `tracker-aliases.json` and other root JSON files), `LICENSE`, `package-lock.json` and `.nvmrc` if present. Everything else is dropped.
- `--tests` additionally extracts `tests/` into the git-ignored `vendor/career-ops-tests/` (used by PORT work packages for fixtures).
- `VENDOR.json`:

```json
{
  "repo": "career-ops-hq/career-ops",
  "commit": "35b7c5315837478ae35316429669a954923ccd6b",
  "version": "1.38.0",
  "fetchedAt": "2026-11-…Z",
  "files": { "scan.mjs": "<sha256>", "lib/cli-flags.mjs": "<sha256>", "…": "…" }
}
```

- `service/tests/bridge/test_vendor_manifest.py` re-hashes every file under `vendor/career-ops/` (excluding `node_modules/`) and fails on any difference or extra file.
- Runtime: `cd vendor/career-ops && npm install --omit=dev --no-package-lock` (upstream ships no `package-lock.json` at 35b7c53, so `npm ci` cannot run), then `npx playwright install chromium`. `vendor/career-ops/node_modules/` is git-ignored.
- `NOTICE.md` at the repo root lists every RUN, PORT and ADAPT source with "Copyright (c) 2026 Santiago Fernández de Valderrama, MIT". Each ported file's header names its source path and commit.
- `.gitattributes` adds `vendor/** -text` so line endings are never rewritten (hashes stay stable on Windows).

#### ADR-0025: Bridge runtime and managed data root

**Decision.** Package `service/src/career_os/bridge/`:

| Module | Responsibility |
|---|---|
| `runner.py` | The only place that starts `node`. `run(script, args, *, timeout_s, stdin=None) -> BridgeResult`. |
| `env.py` | Builds the child environment from an allowlist. |
| `scripts.py` | Allowlist of scripts and argument builders (§4.20.2). |
| `writers.py` | Writes `portals.yml`, `config/profile.yml`, `data/applications.md`, `imports/*` from SQLite. |
| `readers.py` | Parses `scan-history.tsv`, `pipeline.md` `## Pending`, `portal-health.tsv`, `scan-runs.tsv`, receipts and script JSON. |
| `ingest.py` | Turns parsed rows into `scan_results`, `companies.health`, `company_suggestions`, contacts (Connections). |
| `paths.py` | `RootPaths` for `data/career-ops-root/`. |

```python
@dataclass(frozen=True)
class BridgeResult:
    script: str
    args: list[str]
    exit_code: int            # -1 = timed out (process tree killed)
    stdout: str               # full stdout (scripts print JSON here)
    stderr_tail: str          # last 8 KB, already redacted
    duration_ms: int

    @property
    def ok(self) -> bool: return self.exit_code == 0
```

Child environment (`env.py`), built from scratch, never `os.environ.copy()`:

```python
PASS_THROUGH = ("PATH", "SYSTEMROOT", "WINDIR", "COMSPEC", "PATHEXT", "TEMP", "TMP",
                "USERPROFILE", "HOME", "APPDATA", "LOCALAPPDATA", "PLAYWRIGHT_BROWSERS_PATH")


def child_env(root: Path) -> dict[str, str]:
    env = {k: os.environ[k] for k in PASS_THROUGH if k in os.environ}
    env.update({"CAREER_OPS_ROOT": str(root), "NO_COLOR": "1", "FORCE_COLOR": "0"})
    return env  # no API keys, no SERVICE_TOKEN, ever
```

Process control (`runner.py`): `subprocess.Popen([node, script_path, *args], cwd=root, env=child_env(root), stdin=PIPE if stdin else DEVNULL, stdout=PIPE, stderr=PIPE, creationflags=CREATE_NO_WINDOW on Windows)`; `communicate(timeout=timeout_s)`; on timeout `taskkill /T /F /PID <pid>` (Windows) or `os.killpg` (POSIX), then `exit_code=-1`. `node` resolves through `shutil.which("node")`; missing → `BridgeUnavailable("Node.js 22 is not installed …")` → API 503.

Managed data root `data/career-ops-root/`:

```
data/career-ops-root/
  portals.yml              written before every run (JSON-as-YAML, §4.20.3)
  config/profile.yml       written before every run
  data/applications.md     written before runs that read the tracker (linkedin-join, linkedin-import)
  data/scan-history.tsv    career-ops ledger: never edited by career-OS
  data/pipeline.md         career-ops inbox: read, never edited
  data/portal-health.tsv   career-ops ledger: read only
  data/scan-runs.tsv       career-ops ledger: read only
  data/blacklist.md        empty file created once (scan.mjs reads it)
  imports/Connections-<sha12>.csv   uploaded exports
  tmp/                     per-run input files (discover-ats --in, alerts)
```

Verified career-ops facts the bridge relies on (commit `35b7c53`):
- Data root: `CAREER_OPS_ROOT` (or `CAREER_OPS_DATA_DIR`) wins over every other source (`path-resolver.mjs getCareerOpsRoot`). Per-file overrides: `CAREER_OPS_PORTALS`, `CAREER_OPS_SCAN_HISTORY`, `CAREER_OPS_PIPELINE` (not used).
- `scan.mjs` calls `dotenv.config({ path: <DATA_ROOT>/.env })`. **The bridge never writes `.env` there**, and `test_bridge_env.py` asserts the file does not exist after every bridge test.
- `scan.mjs --json` redirects `console.log` to stderr and prints exactly one JSON line on stdout (§4.20.4). Exit codes: `0` ok, `2` at least one board failed (receipt valid), `1` fatal.
- `scan.mjs` writes `.manifesto-noted` in the cwd only when stdout is a TTY; never in the bridge.
- `discover-ats.mjs` writes nothing without `--write`; **the bridge never passes `--write`**.

#### ADR-0026: Worker scheduler and task queue

**Decision.**
- `worker/loop.py` lanes become `screening`, `generation`, `tasks`, `housekeeping`. Each lane: at most one unit at a time.
- `worker_tasks` table (§3.5) is the queue for every non-job background unit. API endpoints that start background work insert a task and return `202 TaskOut` (§4.2).
- `worker/schedule.py`, called every loop tick (2 s), acts at most once per minute:

```python
def due_actions(now_local: datetime, settings: dict[str, str], last: LastRuns) -> list[TaskRequest]:
    """Pure: which tasks to queue now. `last` holds the latest scan start and housekeeping run."""
    out: list[TaskRequest] = []
    slots = [time.fromisoformat(t) for t in settings["scan.times"].split(",") if t.strip()]
    due_slots = [s for s in slots if now_local.time() >= s]
    if due_slots:
        latest_slot = datetime.combine(now_local.date(), max(due_slots), now_local.tzinfo)
        if last.scan_started_at is None or last.scan_started_at < latest_slot:
            out.append(TaskRequest(kind="scan", args={"trigger": "schedule"}, requested_by="schedule"))
    hk_time = datetime.combine(now_local.date(), time(3, 0), now_local.tzinfo)
    if now_local >= hk_time and (last.housekeeping_at is None or last.housekeeping_at < hk_time):
        out.append(TaskRequest(kind="housekeeping", args={}, requested_by="schedule"))
    return out
```

  This catches up exactly once after sleep and never stacks missed slots. A `scan` task is not queued if one is already `queued` or `running`.
- Housekeeping (daily): retention purge (ADR-0034), log pruning, date-trigger check (Phase C), liveness re-check of saved jobs posted within 30 days still in `queue`/`to_apply` (Phase B).
- Today items and follow-up due dates are computed on read; no scheduled job.

#### ADR-0027: Logging and error responses

**Decision.**
- `obs/logging.py: configure(cfg)` is called once in `create_app()`. Handlers:
  - `JsonlHandler(data/logs)`: one JSON object per line in `data/logs/YYYY-MM-DD.jsonl` (local date). When the file passes `obs.logMaxMb`, it continues in `YYYY-MM-DD.1.jsonl`, `.2`, …
  - Console handler with the existing human format.
  - The existing `_DropQueryString` access filter stays.
- Every record passes through `redact()` (ADR-0034) before formatting.
- Record shape:

```json
{"ts":"2026-11-06T07:00:03.412Z","level":"INFO","logger":"career_os.bridge","event":"bridge.run","msg":"scan.mjs exit 0","run_uid":null,"job_id":null,"task_id":12,"duration_ms":183220}
```

- User-facing errors are unchanged: FastAPI `{"detail": "<plain sentence>"}`. New endpoints may add `"code"` (§4.0.4). Every failure becomes a visible state with a Retry: job `*_failed`, task `failed`, board `failing`, scan run `failed`.

#### ADR-0028: `obs/` package and pure decisions

**Decision.**
- `service/src/career_os/obs/`: `trace.py`, `prompts.py`, `decisions.py`, `feedback.py`, `events.py`, `logging.py`, `redact.py`, `retention.py`. It may import `db`, `rules` and `domain` (types only). `api`, `worker`, `llm`, `bridge` import it.
- `domain/decision.py` (pure):

```python
@dataclass(frozen=True)
class Decision:
    kind: DecisionKind                  # Literal, §3.7
    subject_type: SubjectType           # "job" | "contact" | "campaign" | "scan_result" | "followup" | "reply" | "today_item"
    subject_id: int | None
    inputs: Mapping[str, Any]           # JSON-serialisable; everything the rule read
    rule_ref: str                       # "today.json@3f2a9c1b07de"
    result: Mapping[str, Any]           # JSON-serialisable
    result_key: str                     # short label for grouping: "A", "worth", "rank:3"
```

- Domain functions return `Decision` alongside their result; callers pass it to `obs.decisions.record()`.
- `rules.py` gains `Rules.fileVersions: dict[str, str]` = `{"today.json": "<sha256[:12]>", …}` for every file in `rules/`, computed at load. `rule_ref` = `f"{file}@{version}"`.

#### ADR-0029: Model-call tracing in one choke point (OBS-1)

**Decision.**
- New public signatures in `llm/client.py`:

```python
@dataclass(frozen=True)
class Subject:
    type: Literal["job", "contact", "campaign", "eval", "none"]
    id: int | None = None


class Llm:
    def structured(self, *, group: Group, prompt: PromptSpec, subject: Subject, run_uid: str,
                   system_text: str, user: str, schema: type[T], twin_hashes: dict[str, str] | None = None,
                   pipeline_run_id: int | None = None, max_tokens: int = 16000) -> Traced[T]: ...

    def research(self, *, prompt: PromptSpec, subject: Subject, run_uid: str, user: str,
                 pipeline_run_id: int | None = None) -> Traced[ResearchResult]: ...


@dataclass(frozen=True)
class Traced(Generic[T]):
    value: T
    llm_call_id: int
```

- Both methods call `self._invoke(...)`, the **only** method that calls a provider. `_invoke`:
  1. resolves provider/model/effort from `settings[f"provider.{group}"]` etc.;
  2. refuses an unpriced model;
  3. checks the cap; if reached, writes a `status='cap_blocked'` row with zero tokens and raises `SpendCapReached`;
  4. calls the provider with up to 2 retries (backoff 2 s, 8 s) on `ProviderUnavailable` whose message carries 429/5xx/timeout; provider SDKs are constructed with `max_retries=0`;
  5. measures latency;
  6. writes the gzip payload `data/traces/YYYY/MM/DD/<call_uid>.json.gz` = `{"system": …, "user": …, "response": <parsed JSON or text>, "schema": "<schema class name>"}` (redacted);
  7. inserts the `llm_calls` row with every column (§3.4 migration 005);
  8. upserts `prompt_versions`;
  9. emits a `llm.call` log line.
  On every failure path it still writes the row (`status` = `error` | `refused` | `schema_error`) before raising.
- `run_uid`: `obs.trace.new_run_uid()` → `uuid4().hex`. Generation and screening store theirs on `pipeline_runs.run_uid`. Synchronous drafts (notes, answers, cover letters, contests) create one per user action.
- `twin_hashes`: the `opened` dict returned by `ground_truth_system()`.

#### ADR-0030: Prompt registry (OBS-2)

**Decision.**
- `obs/prompts.py`:

```python
@dataclass(frozen=True)
class PromptSpec:
    id: str                      # "resume"
    version: str                 # "12"; bump on any change to the module source
    module: str                  # "career_os.prompts.resume"
    includes: tuple[str, ...] = ()   # other prompt modules whose text is embedded, e.g. ("career_os.prompts.preamble",)
    source: str | None = None    # ADAPT origin, e.g. "career-ops modes/contacto.md @35b7c53"

    @property
    def hash(self) -> str:       # sha256 over LF-normalised source of module + includes, first 16 hex
        ...
```

- Every module in `prompts/` defines `PROMPT = PromptSpec(...)`. Modules with more than one prompt define one spec each (`PROMPT_MATCH`, `PROMPT_REWRITE`).
- `service/src/career_os/prompts/registry.lock.json`:

```json
{ "resume": { "version": "1", "hash": "9c1f…" }, "screening": { "version": "1", "hash": "…" } }
```

- `tests/prompts/test_registry.py` fails when: a spec's hash ≠ the lock hash and its version == the lock version ("bump PROMPT_VERSION in <module>"); a version changed but the lock wasn't updated ("run `uv run career-os-prompts lock`"); two specs share an id; a `prompts/*.py` module has no spec.
- `career-os-prompts lock` (new console script) rewrites lock entries **only** for ids whose version differs from the lock; it refuses when a hash changed without a version bump.

#### ADR-0031: Decision log (OBS-4)

```python
# obs/decisions.py
def record(repo: Repo, d: Decision, *, dedup_hours: int = 24) -> int:
    """Insert unless the same (kind, subject, inputs_hash) exists within dedup_hours; return the row id either way."""

def user_chose(repo: Repo, kind: DecisionKind, subject_type: str, subject_id: int, chosen: str) -> bool:
    """Find the latest decision for this subject and kind. If `chosen` != its result_key, set
    overridden_to=chosen and overridden_at=now and return True. Idempotent."""
```

`inputs_hash` = sha256 of `json.dumps(inputs, sort_keys=True, separators=(",", ":"))`. Call sites are listed per work package in `implementation_plan_v2.md`.

#### ADR-0032: Feedback signals (OBS-3)

```python
# obs/feedback.py
def record(repo: Repo, kind: FeedbackKind, *, llm_call_id: int | None = None, decision_id: int | None = None,
           subject_type: str | None = None, subject_id: int | None = None, run_uid: str | None = None,
           before: str | None = None, after: str | None = None, detail: Mapping[str, Any] | None = None) -> int:
    """When before and after are both given: diff = unified diff (n=1), edit_distance = 1 - SequenceMatcher(None,
    before, after, autojunk=False).ratio(), rounded to 4 places."""
```

Outputs store the `llm_call_id` that produced them (`artifacts.llm_call_id`, `contact_steps.draft_llm_call_id`, `followups.llm_call_id`, `job_questions.llm_call_id`, `cover_letters.llm_call_id`, `answer_bank.llm_call_id`). Outcomes (`kind='outcome'`) attach to the job and the `run_uid` of its latest successful generation.

#### ADR-0033: Pipeline events and daily logs (OBS-5)

```python
# obs/events.py
def emit(repo: Repo, source: EventSource, kind: str, status: EventStatus, *, duration_ms: int | None = None,
         subject_type: str | None = None, subject_id: int | None = None, task_id: int | None = None,
         detail: Mapping[str, Any] | None = None) -> int: ...

@contextmanager
def span(repo: Repo, source: EventSource, kind: str, **ctx) -> Iterator[SpanHandle]:
    """Emits status='started' on entry and 'ok'/'failed' on exit with duration_ms; on exception records
    {"error": type(e).__name__, "message": redact(str(e))[:500]} and re-raises. SpanHandle.detail is a dict the
    body may fill; SpanHandle.status may be set to 'partial'."""
```

`EventSource` = `worker | bridge | scan | board_health | twin | housekeeping | api | import`. Every `emit` also writes one JSONL log line (`event` = `f"{source}.{kind}"`).

#### ADR-0034: Privacy, redaction, retention

```python
# obs/redact.py
SECRET_KEY = re.compile(r"(key|token|secret|password|authorization|cookie)", re.I)
SECRET_VAL = [re.compile(r"sk-ant-[A-Za-z0-9_\-]{10,}"), re.compile(r"sk-[A-Za-z0-9_\-]{16,}"),
              re.compile(r"Bearer\s+[A-Za-z0-9._\-]{8,}")]

def redact(value: Any) -> Any:
    """Recursively: dict keys matching SECRET_KEY → "[redacted]"; strings: each SECRET_VAL match → "[redacted]",
    and the literal service token (set by configure()) → "[redacted]"."""
```

- Applied to log records, event details, bridge stderr, trace payload envelopes and error strings stored in `llm_calls.error`.
- Retention settings (§3.6): payload files `obs.payloadRetentionDays` (90); log files `obs.logRetentionDays` (30); `pipeline_events` rows `obs.eventsRetentionDays` (180); total `data/traces` + `data/logs` capped at `obs.maxDiskMb` (500), oldest files deleted first. `llm_calls`, `decision_log` and `feedback_events` rows are kept forever; purged payloads set `llm_calls.payload_path = NULL`.
- **Coding agents and the repository (PL-D22).** Sessions that build twin never reveal secrets (presence checks only), never copy private data (real Twin, `profile/`, `data/`, `eval/`, real emails, real people) into code, fixtures, docs, commits or reports, run real-data checks only on copies and report counts, never write to the real Twin or `data/`, and never upload or push. Enforced by `.githooks/pre-commit` (forbidden paths and secret patterns), `service/tests/test_repo_hygiene.py` (tracked files; fixture identity check when `profile/settings.json` exists), redaction tests, and the Opus wave review. Rules: `implementation_plan_v2.md` §5.0.9 and §8.1.
- Test: `tests/obs/test_no_secrets.py` sets `ANTHROPIC_API_KEY=sk-ant-TESTKEY000000000000` and `OPENAI_API_KEY=sk-TESTKEY0000000000000000`, runs one fake-provider generation, one bridge run with a fake node script, and one failing request, then greps every file under the test's `data/logs` and `data/traces` (decompressed) for those values and the service token.

#### ADR-0035: Developer view and eval replay (OBS-6, OBS-7)

- `api/dev.py`, read-only except "mark golden"; every endpoint returns `403 {"detail": "Developer view is off. Turn it on in Settings.", "code": "dev_disabled"}` unless `settings["dev.enabled"] == "true"`. Endpoints in §4.19.
- Eval cases: `eval/cases/<prompt_id>/<case_id>.json` (git-ignored: personal content) + `eval_cases` row.

```json
{
  "caseId": "resume-2026-11-20-0007",
  "promptId": "resume", "promptVersion": "12", "sourceLlmCallId": 512,
  "inputs": { "system": "…", "user": "…", "schema": "ResumeOut" },
  "approvedOutput": { "…": "the output after Priya's edits" },
  "notes": "golden: Cohere Health"
}
```

- `scripts/eval_replay.py --prompt resume [--version 13] [--model claude-opus-5-5] [--limit N] [--yes]`: loads cases → estimates cost (each case's original input/output tokens × the target model's price) → prints the estimate and waits for `y` (unless `--yes`) → refuses when the estimate exceeds the remaining monthly cap → replays through `Llm` with `Subject("eval")` and one `run_uid` → prints a table of metric deltas (schema-valid %, Stage 0 pass %, mean score where applicable, mean edit distance to the approved output, mean cost, p50 latency).

#### ADR-0036: Contracts-first scaffolding; fake provider

- The first wave of every phase has one **contracts** work package that merges before feature branches. It creates that phase's migrations, every new router file with stub endpoints returning `501 {"detail": "not implemented yet", "code": "not_implemented"}` already mounted in `app.py`, the Pydantic contract models, the shared TypeScript types, the route table entries and nav items, and placeholder pages. Feature branches only fill in files they own; none edits `app.py`, `api/__init__.py`, `shared/routes.ts`, `web/src/nav.ts`, `shared/types/index.ts` or `db/migrations/`.
- `llm/providers/fake_provider.py`: selected by `provider = "fake"`, allowed only when the environment has `CAREER_OS_ALLOW_FAKE=1` (validation rejects it otherwise). It returns schema-valid canned outputs from `service/tests/fixtures/fake_llm/<schema>.json`, reports fixed token counts (input 1000, output 200), and is priced in `rules/pricing.json` as `"fake": {"input": 0, "output": 0, "cacheRead": 0, "cacheWrite5m": 0}`. Playwright and the observability smoke run use it.

### 2.7 Key flows

#### 2.7.1 Scheduled scan → Discover

```mermaid
sequenceDiagram
  participant S as schedule.py
  participant T as worker lane: tasks
  participant W as bridge.writers
  participant R as bridge.runner
  participant N as node scan.mjs
  participant I as bridge.ingest
  participant D as domain.triage
  participant O as obs
  S->>T: queue worker_tasks(kind=scan)
  T->>O: span(scan, run) started
  T->>W: write portals.yml + profile.yml from companies/settings
  T->>R: run("scan.mjs", ["--since","3","--verify","--json"], 900 s)
  R->>N: spawn (allowlisted env, cwd=root)
  N-->>R: stdout = one JSON receipt, exit 0/2/1
  R-->>T: BridgeResult
  T->>I: parse receipt + new scan-history rows + portal-health
  I->>D: triage(title, location, settings, lanes, gates)
  D-->>I: group + Decision
  I->>O: decisions.record(triage) per row
  I->>I: insert scan_results, update companies.health, scan_runs row
  T->>O: span ok / partial (exit 2) / failed (exit 1)
```

#### 2.7.2 Tailored resume build with tracing

```mermaid
sequenceDiagram
  participant API as POST /jobs/{id}/tier {A}
  participant G as worker.generate
  participant L as Llm._invoke
  participant P as provider
  participant DB as llm_calls / traces
  participant F as obs.feedback
  API->>G: job → awaiting_generation (Decision tier_suggest override recorded if needed)
  G->>G: start_run → pipeline_runs.run_uid = new uuid
  loop research, kit, resume, audit, fit, score
    G->>L: structured(group, PROMPT, Subject(job), run_uid, twin_hashes)
    L->>P: call (≤2 retries)
    P-->>L: parsed + usage
    L->>DB: payload .json.gz + llm_calls row (prompt id/version/hash, latency, status)
    L-->>G: Traced(value, llm_call_id)
  end
  G->>G: compute resume_lines (traced / reworded / no_source)
  G->>F: record(truth_fail, lines) if any no_source; record(resume_score)
```

#### 2.7.3 Contest a gap (PRE-3)

```mermaid
sequenceDiagram
  participant UI as Prepare › contest panel
  participant API as POST /jobs/{id}/contests
  participant C as domain.contest (pure)
  participant L as Llm (outreach group)
  participant TW as twin_write
  UI->>API: whatYouDid, where, proofUrl
  API->>C: numbers check (story-provenance port) + verbatim search in Master Resume
  alt verbatim or near-verbatim line found
    C-->>API: match(line)
  else
    API->>L: contest_match prompt → candidate line ids
    L-->>API: candidates; code verifies each quote exists verbatim
  end
  API-->>UI: ContestOut(match | new_fact | rejected)
  UI->>API: POST /contests/{id}/confirm
  alt new_fact
    API->>TW: write Master_Resume.md (+ "added by you YYYY-MM-DD") and git commit
  end
  API->>API: rewrite resume line from source (contest_rewrite prompt), Stage 0 check, recompile
  API-->>UI: Provenance (line now traced, download unlocked if no red lines)
```

#### 2.7.4 Override capture (Tier suggestion)

```mermaid
sequenceDiagram
  participant UI as Decide
  participant API as GET /jobs/{id}/tier-suggestion
  participant R as domain.routing.suggest_tier
  participant O as obs.decisions
  UI->>API: open Decide
  API->>R: fit range, posted age, warm count, settings tier rule
  R-->>API: TierSuggestion + Decision(kind=tier_suggest, result_key="B")
  API->>O: record (dedup 24 h)
  UI->>API: POST /jobs/{id}/tier {tier:"A"}
  API->>O: user_chose(tier_suggest, job, "A") → overridden_to="A"
```

---

## 3. Data model and migrations

### 3.1 Conventions

| Rule | Detail |
|---|---|
| Time | `TEXT` ISO-8601 UTC with offset, `datetime.now(UTC).isoformat()`, as today. Local calendar days: `TEXT 'YYYY-MM-DD'`. Week starts Monday (local). |
| JSON | `TEXT` columns; validated by Pydantic on read and write. |
| Enums | **No SQL `CHECK` on new enum-like columns.** Allowed values are `Literal` types in `domain/types.py` (§3.7). Existing CHECKs on `jobs` and `contacts` change once each, by rebuild. |
| Foreign keys | Children `ON DELETE CASCADE`; links to `llm_calls`, `decision_log`, `companies`, `scan_results` `ON DELETE SET NULL`. |
| SQL location | Only `db/` (layering rule 3). New SQL lives in **area repos**: `db/repos/<area>.py`, each a small class `<Area>Repo(db_path)` built on demand from `repo.db_path` (no aggregator object, no edits to the 1,204-line `db/repo.py` by parallel branches). Details in `implementation_plan_v2.md` §5.0.4. |
| Migration files | `service/src/career_os/db/migrations/NNN_name.sql`. Never edit an applied migration. No triggers. No `;` inside strings or comments (the runner splits on `;`). |
| Ownership | Each migration is written only by its phase's contracts work package. |

### 3.2 Migration runner changes (`db/migrate.py`, Phase A contracts)

```python
FK_OFF = "-- migrate: foreign_keys=off"
KEEP_BACKUPS = 10


def migrate(db_path: Path) -> None:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    scripts = sorted(p for p in files("career_os.db.migrations").iterdir() if p.name.endswith(".sql"))
    with connect(db_path) as conn:
        conn.execute(
            "CREATE TABLE IF NOT EXISTS schema_migrations"
            " (id INTEGER PRIMARY KEY, name TEXT NOT NULL, applied_at TEXT NOT NULL)"
        )
        done = {r["name"] for r in conn.execute("SELECT name FROM schema_migrations")}
        pending = [s for s in scripts if s.name not in done]
        if pending and done:  # an existing database: back it up once before changing it
            _backup(conn, db_path, pending[0].name)
        for script in pending:
            sql = script.read_text(encoding="utf-8").replace(
                "CREATE TABLE schema_migrations", "CREATE TABLE IF NOT EXISTS schema_migrations"
            )
            fk_off = sql.lstrip().startswith(FK_OFF)
            if fk_off:
                conn.execute("PRAGMA foreign_keys = OFF")  # only effective outside a transaction
            try:
                with transaction(conn):
                    for stmt in filter(str.strip, sql.split(";")):
                        conn.execute(stmt)
                    if fk_off:
                        bad = conn.execute("PRAGMA foreign_key_check").fetchall()
                        if bad:
                            raise RuntimeError(f"{script.name}: foreign key check failed for {len(bad)} rows")
                    conn.execute(
                        "INSERT INTO schema_migrations (name, applied_at) VALUES (?, ?)",
                        (script.name, datetime.now(UTC).isoformat()),
                    )
            finally:
                if fk_off:
                    conn.execute("PRAGMA foreign_keys = ON")


def _backup(conn: sqlite3.Connection, db_path: Path, first_pending: str) -> None:
    folder = db_path.parent / "backups"
    folder.mkdir(exist_ok=True)
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    target = folder / f"{db_path.stem}-{stamp}-before-{first_pending.removesuffix('.sql')}.sqlite"
    with sqlite3.connect(target) as dst:
        conn.backup(dst)
    for old in sorted(folder.glob(f"{db_path.stem}-*.sqlite"))[:-KEEP_BACKUPS]:
        old.unlink()
```

Tests (`service/tests/db/test_migrations.py`, Phase A):
- `test_fresh_database_matches_snapshot`: migrate an empty file; dump `SELECT sql FROM sqlite_master WHERE sql IS NOT NULL ORDER BY type, name`; compare with `service/tests/db/schema.snapshot.sql` (regenerate with `uv run python -m career_os.db.dump_schema > tests/db/schema.snapshot.sql`).
- `test_upgrade_from_004_keeps_rows`: build a database with only 001–004 applied (copy those four files into a temp package dir or apply them by hand), insert 3 jobs (one per column incl. `removed` and a closed one), 2 stage events, 1 contact per old status, 1 llm_call, the 11 default settings; run `migrate`; assert row counts, every job column value, mapped contact statuses and moved settings.
- `test_backup_written_once`: upgrading an existing database writes exactly one file to `data/backups/`.
- `test_fk_off_migration_rolls_back_on_violation`: a synthetic `999_bad.sql` with the FK_OFF header that leaves a dangling reference must raise and leave `schema_migrations` unchanged.

### 3.3 Entity overview

```mermaid
erDiagram
  companies ||--o{ jobs : "company_id"
  companies ||--o{ scan_results : "company_id"
  companies ||--o{ contacts : "company_id"
  scan_runs ||--o{ scan_results : has
  scan_results |o--o| jobs : "evaluated into"
  jobs ||--o{ stage_events : has
  jobs ||--o{ pipeline_runs : has
  jobs ||--o{ artifacts : has
  artifacts ||--o{ resume_lines : "provenance of"
  jobs ||--o{ gap_contests : has
  jobs ||--o{ job_contacts : has
  contacts ||--o{ job_contacts : has
  contacts ||--o{ campaign_members : in
  campaigns ||--o{ campaign_members : has
  contacts ||--o{ contact_steps : has
  contacts ||--o{ triggers : has
  contacts ||--o{ contact_events : timeline
  contacts ||--o{ contact_tags : tagged
  jobs ||--o{ followups : has
  replies }o--o| jobs : "matched to"
  jobs ||--o{ todo_items : has
  jobs ||--o{ job_questions : has
  answer_bank ||--o{ job_questions : reused
  jobs ||--o{ cover_letters : has
  jobs ||--o{ apply_fills : has
  jobs ||--o| interview_processes : has
  interview_processes ||--o{ interview_rounds : has
  pipeline_runs ||--o{ llm_calls : "run_id (legacy)"
  llm_calls ||--o{ feedback_events : "feedback on"
  decision_log ||--o{ feedback_events : "feedback on"
  llm_calls }o--|| prompt_versions : "prompt_id+version"
```

**Stage mapping** (no renames in the database; labels come from `GET /meta`):

| Brief / UI stage | `jobs.column_key` | Board view column | Jobs tab |
|---|---|---|---|
| In progress | `queue`, `to_apply` | In progress | In progress |
| Applied | `applied` | Applied | Applied |
| Screen | `screening` | Screen | Applied |
| Interview | `interview` | Interview | Applied |
| Offer | `offer` (new) | Offer | Applied |
| Rejected | `rejected` | Rejected | (Archive) |
| Skipped / Removed | `removed` | Skipped | (Discover › Skip for scan rows) |
| Discover | not a job: `scan_results` | — | Discover |

New transitions (`domain/board.py`, Phase A):

```python
MANUAL_TRANSITIONS = {
    "queue": ("removed",),
    "to_apply": ("applied", "removed", "queue"),
    "applied": ("screening", "interview", "offer", "rejected", "to_apply"),
    "screening": ("interview", "offer", "rejected", "applied"),
    "interview": ("offer", "rejected", "screening"),
    "offer": ("interview", "rejected"),            # reopen or rescinded
    "rejected": ("applied", "screening", "interview"),
    "removed": ("queue", "to_apply"),
}
CLOSABLE_FROM = ("applied", "screening", "interview", "offer")
```

`derive_rejection_outcome("offer")` returns `rejected_after_interview`.

### 3.4 Phase A migrations

#### 005_obs_core.sql

```sql
ALTER TABLE llm_calls ADD COLUMN call_uid TEXT;
ALTER TABLE llm_calls ADD COLUMN prompt_id TEXT;
ALTER TABLE llm_calls ADD COLUMN prompt_version TEXT;
ALTER TABLE llm_calls ADD COLUMN prompt_hash TEXT;
ALTER TABLE llm_calls ADD COLUMN run_uid TEXT;
ALTER TABLE llm_calls ADD COLUMN settings_group TEXT;
ALTER TABLE llm_calls ADD COLUMN effort TEXT;
ALTER TABLE llm_calls ADD COLUMN latency_ms INTEGER;
ALTER TABLE llm_calls ADD COLUMN status TEXT NOT NULL DEFAULT 'ok';
ALTER TABLE llm_calls ADD COLUMN error TEXT;
ALTER TABLE llm_calls ADD COLUMN retries INTEGER NOT NULL DEFAULT 0;
ALTER TABLE llm_calls ADD COLUMN subject_type TEXT;
ALTER TABLE llm_calls ADD COLUMN subject_id INTEGER;
ALTER TABLE llm_calls ADD COLUMN twin_hashes TEXT;
ALTER TABLE llm_calls ADD COLUMN payload_path TEXT;
UPDATE llm_calls SET prompt_id = purpose, prompt_version = 'legacy' WHERE prompt_id IS NULL;
UPDATE llm_calls SET subject_type = 'job', subject_id = (SELECT job_id FROM pipeline_runs pr WHERE pr.id = llm_calls.run_id) WHERE run_id IS NOT NULL;
CREATE INDEX llm_calls_prompt ON llm_calls(prompt_id, prompt_version);
CREATE INDEX llm_calls_run_uid ON llm_calls(run_uid);
CREATE INDEX llm_calls_subject ON llm_calls(subject_type, subject_id);
CREATE INDEX llm_calls_status ON llm_calls(status, at);
CREATE UNIQUE INDEX llm_calls_call_uid ON llm_calls(call_uid) WHERE call_uid IS NOT NULL;

CREATE TABLE prompt_versions (
  prompt_id     TEXT NOT NULL,
  version       TEXT NOT NULL,
  hash          TEXT NOT NULL,
  first_used_at TEXT NOT NULL,
  PRIMARY KEY (prompt_id, version)
);

CREATE TABLE decision_log (
  id             INTEGER PRIMARY KEY,
  kind           TEXT NOT NULL,
  subject_type   TEXT,
  subject_id     INTEGER,
  inputs         TEXT NOT NULL,
  inputs_hash    TEXT NOT NULL,
  rule_ref       TEXT NOT NULL,
  result         TEXT NOT NULL,
  result_key     TEXT NOT NULL,
  overridden_to  TEXT,
  overridden_at  TEXT,
  at             TEXT NOT NULL
);
CREATE INDEX decision_log_subject ON decision_log(kind, subject_type, subject_id, at);
CREATE INDEX decision_log_dedup ON decision_log(kind, inputs_hash, at);
CREATE INDEX decision_log_overrides ON decision_log(kind, rule_ref) WHERE overridden_to IS NOT NULL;

CREATE TABLE feedback_events (
  id             INTEGER PRIMARY KEY,
  kind           TEXT NOT NULL,
  llm_call_id    INTEGER REFERENCES llm_calls(id) ON DELETE SET NULL,
  decision_id    INTEGER REFERENCES decision_log(id) ON DELETE SET NULL,
  subject_type   TEXT,
  subject_id     INTEGER,
  run_uid        TEXT,
  detail         TEXT,
  diff           TEXT,
  edit_distance  REAL,
  at             TEXT NOT NULL
);
CREATE INDEX feedback_llm_call ON feedback_events(llm_call_id);
CREATE INDEX feedback_decision ON feedback_events(decision_id);
CREATE INDEX feedback_subject ON feedback_events(subject_type, subject_id);
CREATE INDEX feedback_kind ON feedback_events(kind, at);

CREATE TABLE pipeline_events (
  id            INTEGER PRIMARY KEY,
  source        TEXT NOT NULL,
  kind          TEXT NOT NULL,
  status        TEXT NOT NULL,
  duration_ms   INTEGER,
  subject_type  TEXT,
  subject_id    INTEGER,
  task_id       INTEGER,
  detail        TEXT,
  at            TEXT NOT NULL
);
CREATE INDEX pipeline_events_kind ON pipeline_events(source, kind, at);
CREATE INDEX pipeline_events_status ON pipeline_events(status, at);

ALTER TABLE pipeline_runs ADD COLUMN run_uid TEXT;
ALTER TABLE artifacts ADD COLUMN llm_call_id INTEGER REFERENCES llm_calls(id) ON DELETE SET NULL
```

#### 006_settings_groups.sql

```sql
INSERT OR IGNORE INTO settings (key, value) SELECT replace(key, '.generation', '.research'), value FROM settings WHERE key IN ('provider.generation', 'model.generation', 'effort.generation');
INSERT OR IGNORE INTO settings (key, value) SELECT replace(key, '.generation', '.kit'), value FROM settings WHERE key IN ('provider.generation', 'model.generation', 'effort.generation');
INSERT OR IGNORE INTO settings (key, value) SELECT replace(key, '.generation', '.resume'), value FROM settings WHERE key IN ('provider.generation', 'model.generation', 'effort.generation');
INSERT OR IGNORE INTO settings (key, value) SELECT replace(key, '.generation', '.audit'), value FROM settings WHERE key IN ('provider.generation', 'model.generation', 'effort.generation');
INSERT OR IGNORE INTO settings (key, value) SELECT replace(key, '.screening', '.outreach'), value FROM settings WHERE key IN ('provider.screening', 'model.screening', 'effort.screening');
DELETE FROM settings WHERE key IN ('provider.generation', 'model.generation', 'effort.generation')
```

The same work package changes `domain/settings.STEPS` to `GROUPS = ("screening", "research", "kit", "resume", "audit", "outreach")`, every `llm.structured(step=…)` call site to `group=…` (mapping in ADR-0023), and `ensure_default_settings` (§3.6).

#### 007_jobs_offer.sql (rebuild)

```sql
-- migrate: foreign_keys=off
CREATE TABLE jobs_new (
  id                  INTEGER PRIMARY KEY,
  title               TEXT NOT NULL,
  company             TEXT NOT NULL,
  location            TEXT NOT NULL DEFAULT '',
  work_mode           TEXT NOT NULL DEFAULT 'unknown' CHECK (work_mode IN ('remote','hybrid','onsite','unknown')),
  url                 TEXT NOT NULL DEFAULT '',
  url_norm            TEXT NOT NULL DEFAULT '',
  dup_key             TEXT NOT NULL,
  source              TEXT NOT NULL,
  employment_type     TEXT NOT NULL DEFAULT '',
  signals             TEXT NOT NULL DEFAULT '',
  jd_text             TEXT NOT NULL DEFAULT '',
  salary_min          INTEGER,
  salary_max          INTEGER,
  salary_currency     TEXT,
  posted_at           TEXT,
  posted_at_date_only INTEGER NOT NULL DEFAULT 0,
  captured_at         TEXT NOT NULL,
  company_type        TEXT CHECK (company_type IN ('seed_series_a','growth','big_tech','other') OR company_type IS NULL),
  first_move          TEXT,
  referral_first      INTEGER NOT NULL DEFAULT 0,
  column_key          TEXT NOT NULL DEFAULT 'queue'
                      CHECK (column_key IN ('queue','to_apply','applied','screening','interview','offer','rejected','removed')),
  processing_status   TEXT NOT NULL DEFAULT 'awaiting_screening',
  status_detail       TEXT,
  lane_primary        TEXT,
  lane_secondary      TEXT,
  gate_results        TEXT,
  soft_flags          TEXT,
  fit_total           INTEGER,
  fit_breakdown       TEXT,
  likelihood_total    INTEGER,
  likelihood_band     TEXT,
  likelihood_json     TEXT,
  verdict             TEXT,
  keyword_coverage    INTEGER,
  resume_score        INTEGER,
  truthfulness        TEXT CHECK (truthfulness IN ('PASS','FAIL') OR truthfulness IS NULL),
  rejection_outcome   TEXT CHECK (rejection_outcome IN ('rejected_direct','rejected_after_screen','rejected_after_interview') OR rejection_outcome IS NULL),
  rejected_from       TEXT,
  closed_outcome      TEXT CHECK (closed_outcome IN ('accepted','withdrew','closed_business_needs') OR closed_outcome IS NULL),
  closed_at           TEXT,
  removal_reason      TEXT,
  removal_detail      TEXT,
  review_reasons      TEXT,
  gate_override       INTEGER NOT NULL DEFAULT 0,
  stem                TEXT UNIQUE,
  notes               TEXT NOT NULL DEFAULT '',
  updated_at          TEXT NOT NULL,
  fit_high            INTEGER,
  title_review_approved INTEGER NOT NULL DEFAULT 0,
  regenerate_request  TEXT,
  offer_outcome       TEXT,
  offer_decided_at    TEXT,
  import_key          TEXT,
  import_status       TEXT
);
INSERT INTO jobs_new (
  id, title, company, location, work_mode, url, url_norm, dup_key, source, employment_type, signals, jd_text,
  salary_min, salary_max, salary_currency, posted_at, posted_at_date_only, captured_at, company_type, first_move,
  referral_first, column_key, processing_status, status_detail, lane_primary, lane_secondary, gate_results,
  soft_flags, fit_total, fit_breakdown, likelihood_total, likelihood_band, likelihood_json, verdict,
  keyword_coverage, resume_score, truthfulness, rejection_outcome, rejected_from, closed_outcome, closed_at,
  removal_reason, removal_detail, review_reasons, gate_override, stem, notes, updated_at, fit_high,
  title_review_approved, regenerate_request
) SELECT
  id, title, company, location, work_mode, url, url_norm, dup_key, source, employment_type, signals, jd_text,
  salary_min, salary_max, salary_currency, posted_at, posted_at_date_only, captured_at, company_type, first_move,
  referral_first, column_key, processing_status, status_detail, lane_primary, lane_secondary, gate_results,
  soft_flags, fit_total, fit_breakdown, likelihood_total, likelihood_band, likelihood_json, verdict,
  keyword_coverage, resume_score, truthfulness, rejection_outcome, rejected_from, closed_outcome, closed_at,
  removal_reason, removal_detail, review_reasons, gate_override, stem, notes, updated_at, fit_high,
  title_review_approved, regenerate_request
FROM jobs;
DROP TABLE jobs;
ALTER TABLE jobs_new RENAME TO jobs;
CREATE INDEX jobs_column ON jobs(column_key);
CREATE INDEX jobs_status ON jobs(processing_status);
CREATE INDEX jobs_url_norm ON jobs(url_norm);
CREATE INDEX jobs_dup_key ON jobs(dup_key);
CREATE UNIQUE INDEX jobs_import_key ON jobs(import_key) WHERE import_key IS NOT NULL
```

Offer semantics: moving to `offer` sets `offer_outcome='pending'`. `POST /jobs/{id}/offer {outcome:"accepted"}` sets `offer_outcome='accepted'`, `offer_decided_at`, **and** closes the job with `closed_outcome='accepted'` (Archive keeps working). `declined` sets `offer_outcome='declined'` and leaves the job open in Offer.

Imported past applications: `source='twin_import'`, `import_key` = the folder name (e.g. `20261103_Verizon_Engineer_Full_Stack`), `import_status='unknown'` until a status is set, `column_key='applied'`, `processing_status='none'`, `captured_at` = folder date at 12:00 local. Funnel and Insights exclude `import_status IS NOT NULL`.

#### 008_truth_and_twin.sql

```sql
CREATE TABLE resume_lines (
  id           INTEGER PRIMARY KEY,
  artifact_id  INTEGER NOT NULL REFERENCES artifacts(id) ON DELETE CASCADE,
  line_no      INTEGER NOT NULL,
  section      TEXT NOT NULL,
  text         TEXT NOT NULL,
  class        TEXT NOT NULL,
  source_path  TEXT,
  source_text  TEXT,
  diff         TEXT,
  numbers_ok   INTEGER NOT NULL DEFAULT 1,
  resolution   TEXT,
  created_at   TEXT NOT NULL,
  UNIQUE (artifact_id, line_no)
);

CREATE TABLE twin_changes (
  id          INTEGER PRIMARY KEY,
  path        TEXT NOT NULL,
  source      TEXT NOT NULL,
  section     TEXT,
  summary     TEXT NOT NULL,
  before_sha  TEXT,
  after_sha   TEXT NOT NULL,
  diff        TEXT NOT NULL,
  job_id      INTEGER REFERENCES jobs(id) ON DELETE SET NULL,
  git_commit  TEXT,
  git_status  TEXT NOT NULL,
  created_at  TEXT NOT NULL
);
CREATE INDEX twin_changes_path ON twin_changes(path, created_at);

CREATE TABLE gap_contests (
  id               INTEGER PRIMARY KEY,
  job_id           INTEGER NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
  resume_line_id   INTEGER REFERENCES resume_lines(id) ON DELETE SET NULL,
  gap_key          TEXT,
  gap_text         TEXT NOT NULL,
  what_you_did     TEXT NOT NULL,
  where_ref        TEXT NOT NULL,
  proof_url        TEXT,
  result           TEXT NOT NULL,
  matched_path     TEXT,
  matched_text     TEXT,
  proposed_text    TEXT,
  reason           TEXT,
  run_uid          TEXT NOT NULL,
  twin_change_id   INTEGER REFERENCES twin_changes(id) ON DELETE SET NULL,
  created_at       TEXT NOT NULL,
  resolved_at      TEXT
);
CREATE INDEX gap_contests_job ON gap_contests(job_id, created_at)
```

`resume_lines.class` ∈ `traced | reworded | no_source`. `resolution` ∈ `removed | replaced | contested`. `diff` = JSON `DiffToken[]` (§4.4). `gap_contests.result` ∈ `match | new_fact | rejected`; `where_ref` = `master:<heading slug>` or `new`.

### 3.5 Phases B–F migrations

#### 009_discover.sql (Phase B)

```sql
CREATE TABLE companies (
  id               INTEGER PRIMARY KEY,
  name             TEXT NOT NULL,
  name_norm        TEXT NOT NULL UNIQUE,
  tier             TEXT NOT NULL DEFAULT 'B',
  careers_url      TEXT NOT NULL DEFAULT '',
  api_url          TEXT,
  provider         TEXT,
  enabled          INTEGER NOT NULL DEFAULT 1,
  health           TEXT NOT NULL DEFAULT 'unknown',
  health_reason    TEXT,
  failing_since    TEXT,
  last_checked_at  TEXT,
  source           TEXT NOT NULL DEFAULT 'manual',
  notes            TEXT NOT NULL DEFAULT '',
  created_at       TEXT NOT NULL,
  updated_at       TEXT NOT NULL
);

CREATE TABLE company_suggestions (
  id             INTEGER PRIMARY KEY,
  name           TEXT NOT NULL,
  name_norm      TEXT NOT NULL,
  kind           TEXT NOT NULL,
  detail         TEXT NOT NULL,
  status         TEXT NOT NULL DEFAULT 'new',
  first_seen_at  TEXT NOT NULL,
  updated_at     TEXT NOT NULL,
  UNIQUE (kind, name_norm)
);

CREATE TABLE worker_tasks (
  id            INTEGER PRIMARY KEY,
  kind          TEXT NOT NULL,
  args          TEXT NOT NULL DEFAULT '{}',
  status        TEXT NOT NULL DEFAULT 'queued',
  attempts      INTEGER NOT NULL DEFAULT 0,
  error         TEXT,
  result        TEXT,
  requested_by  TEXT NOT NULL DEFAULT 'user',
  requested_at  TEXT NOT NULL,
  started_at    TEXT,
  finished_at   TEXT
);
CREATE INDEX worker_tasks_status ON worker_tasks(status, requested_at);
CREATE INDEX worker_tasks_kind ON worker_tasks(kind, requested_at);

CREATE TABLE scan_runs (
  id              INTEGER PRIMARY KEY,
  task_id         INTEGER REFERENCES worker_tasks(id) ON DELETE SET NULL,
  trigger         TEXT NOT NULL,
  status          TEXT NOT NULL,
  exit_code       INTEGER,
  receipt         TEXT,
  scanned         INTEGER NOT NULL DEFAULT 0,
  found           INTEGER NOT NULL DEFAULT 0,
  filtered        INTEGER NOT NULL DEFAULT 0,
  duplicates      INTEGER NOT NULL DEFAULT 0,
  added           INTEGER NOT NULL DEFAULT 0,
  closed_dropped  INTEGER NOT NULL DEFAULT 0,
  board_errors    INTEGER NOT NULL DEFAULT 0,
  stderr_tail     TEXT,
  duration_ms     INTEGER,
  started_at      TEXT NOT NULL,
  finished_at     TEXT
);
CREATE INDEX scan_runs_started ON scan_runs(started_at);

CREATE TABLE scan_results (
  id                  INTEGER PRIMARY KEY,
  scan_run_id         INTEGER REFERENCES scan_runs(id) ON DELETE SET NULL,
  url                 TEXT NOT NULL,
  url_norm            TEXT NOT NULL UNIQUE,
  listing_key         TEXT,
  fingerprint         TEXT,
  title               TEXT NOT NULL,
  company             TEXT NOT NULL,
  company_id          INTEGER REFERENCES companies(id) ON DELETE SET NULL,
  location            TEXT NOT NULL DEFAULT '',
  portal              TEXT NOT NULL DEFAULT '',
  posted_at           TEXT,
  first_seen          TEXT NOT NULL,
  trust_score         REAL,
  trust_flags         TEXT,
  co_status           TEXT NOT NULL,
  triage_group        TEXT NOT NULL,
  triage_decision_id  INTEGER REFERENCES decision_log(id) ON DELETE SET NULL,
  signals             TEXT NOT NULL DEFAULT '{}',
  job_id              INTEGER REFERENCES jobs(id) ON DELETE SET NULL,
  dismissed_at        TEXT,
  restored_at         TEXT,
  created_at          TEXT NOT NULL
);
CREATE INDEX scan_results_run ON scan_results(scan_run_id);
CREATE INDEX scan_results_group ON scan_results(triage_group, created_at);
CREATE INDEX scan_results_company ON scan_results(company_id);

ALTER TABLE jobs ADD COLUMN company_id INTEGER REFERENCES companies(id) ON DELETE SET NULL;
ALTER TABLE jobs ADD COLUMN scan_result_id INTEGER REFERENCES scan_results(id) ON DELETE SET NULL
```

Value sets: `companies.tier` A|B|C; `health` ok|failing|unknown; `source` manual|jobradar|discover_ats|suggested|funded. `company_suggestions.kind` seen|funded; `status` new|added|dismissed. `worker_tasks.status` queued|running|succeeded|failed|cancelled. `scan_runs.trigger` schedule|manual|retry; `status` running|ok|partial|failed. `scan_results.triage_group` worth|maybe|skip|filtered; `co_status` = career-ops status string. `signals` JSON = `{"warmCount":0,"repostCount":0,"aboveBand":false,"triggerContactIds":[]}`.

#### 010_campaigns_contacts.sql (Phase C, rebuild)

```sql
-- migrate: foreign_keys=off
CREATE TABLE campaigns (
  id          INTEGER PRIMARY KEY,
  name        TEXT NOT NULL,
  goal        TEXT NOT NULL DEFAULT '',
  sequence    TEXT NOT NULL,
  daily_cap   INTEGER,
  status      TEXT NOT NULL DEFAULT 'active',
  created_at  TEXT NOT NULL,
  updated_at  TEXT NOT NULL
);
CREATE TABLE contacts_new (
  id                 INTEGER PRIMARY KEY,
  name               TEXT NOT NULL,
  title              TEXT NOT NULL DEFAULT '',
  company            TEXT NOT NULL DEFAULT '',
  profile_url        TEXT NOT NULL DEFAULT '',
  notes              TEXT NOT NULL DEFAULT '',
  status             TEXT NOT NULL DEFAULT 'later'
                     CHECK (status IN ('later','ready','note_sent','connected','replied','warm','referral_asked','referred')),
  created_at         TEXT NOT NULL,
  updated_at         TEXT NOT NULL,
  linkedin_url_norm  TEXT,
  company_id         INTEGER REFERENCES companies(id) ON DELETE SET NULL,
  source             TEXT NOT NULL DEFAULT 'manual',
  why_them           TEXT NOT NULL DEFAULT '',
  email              TEXT NOT NULL DEFAULT '',
  last_contacted_at  TEXT,
  in_connections     INTEGER NOT NULL DEFAULT 0,
  connected_on       TEXT,
  woke_reason        TEXT,
  woke_at            TEXT,
  seq_campaign_id    INTEGER REFERENCES campaigns(id) ON DELETE SET NULL,
  seq_job_id         INTEGER REFERENCES jobs(id) ON DELETE SET NULL,
  CHECK (seq_campaign_id IS NULL OR seq_job_id IS NULL)
);
INSERT INTO contacts_new (id, name, title, company, profile_url, notes, status, created_at, updated_at, source)
SELECT id, name, title, company, profile_url, notes,
  CASE status WHEN 'not_contacted' THEN 'ready' WHEN 'messaged' THEN 'note_sent'
              WHEN 'replied' THEN 'replied' WHEN 'referral_committed' THEN 'referred' ELSE 'ready' END,
  created_at, updated_at, 'manual'
FROM contacts;
DROP TABLE contacts;
ALTER TABLE contacts_new RENAME TO contacts;
CREATE UNIQUE INDEX contacts_linkedin ON contacts(linkedin_url_norm) WHERE linkedin_url_norm IS NOT NULL;
CREATE INDEX contacts_company ON contacts(company_id);
CREATE INDEX contacts_status ON contacts(status)
```

`contacts.source` ∈ extension|csv|connections|pasted_link|manual|reply. `campaigns.status` ∈ active|paused|archived. `campaigns.sequence` = JSON `SequenceStep[]` (§4.10).

#### 011_people.sql (Phase C)

```sql
CREATE TABLE contact_tags (
  contact_id  INTEGER NOT NULL REFERENCES contacts(id) ON DELETE CASCADE,
  tag         TEXT NOT NULL,
  PRIMARY KEY (contact_id, tag)
);
CREATE TABLE campaign_members (
  campaign_id  INTEGER NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
  contact_id   INTEGER NOT NULL REFERENCES contacts(id) ON DELETE CASCADE,
  source       TEXT NOT NULL DEFAULT 'manual',
  added_at     TEXT NOT NULL,
  PRIMARY KEY (campaign_id, contact_id)
);
CREATE TABLE contact_steps (
  id                 INTEGER PRIMARY KEY,
  contact_id         INTEGER NOT NULL REFERENCES contacts(id) ON DELETE CASCADE,
  job_id             INTEGER REFERENCES jobs(id) ON DELETE CASCADE,
  campaign_id        INTEGER REFERENCES campaigns(id) ON DELETE CASCADE,
  kind               TEXT NOT NULL,
  seq_no             INTEGER NOT NULL DEFAULT 0,
  due_at             TEXT,
  status             TEXT NOT NULL DEFAULT 'scheduled',
  draft_text         TEXT,
  draft_llm_call_id  INTEGER REFERENCES llm_calls(id) ON DELETE SET NULL,
  sent_text          TEXT,
  sent_at            TEXT,
  char_limit         INTEGER,
  created_at         TEXT NOT NULL,
  updated_at         TEXT NOT NULL
);
CREATE INDEX contact_steps_due ON contact_steps(status, due_at);
CREATE INDEX contact_steps_contact ON contact_steps(contact_id, seq_no);
CREATE TABLE triggers (
  id            INTEGER PRIMARY KEY,
  contact_id    INTEGER NOT NULL REFERENCES contacts(id) ON DELETE CASCADE,
  type          TEXT NOT NULL,
  params        TEXT NOT NULL DEFAULT '{}',
  status        TEXT NOT NULL DEFAULT 'armed',
  fired_at      TEXT,
  fired_ref     TEXT,
  decision_id   INTEGER REFERENCES decision_log(id) ON DELETE SET NULL,
  created_at    TEXT NOT NULL
);
CREATE INDEX triggers_armed ON triggers(status, type);
CREATE TABLE contact_events (
  id          INTEGER PRIMARY KEY,
  contact_id  INTEGER NOT NULL REFERENCES contacts(id) ON DELETE CASCADE,
  kind        TEXT NOT NULL,
  detail      TEXT NOT NULL DEFAULT '{}',
  ref_type    TEXT,
  ref_id      INTEGER,
  at          TEXT NOT NULL
);
CREATE INDEX contact_events_contact ON contact_events(contact_id, at);
CREATE TABLE connections_imports (
  id             INTEGER PRIMARY KEY,
  file_sha       TEXT NOT NULL,
  read_count     INTEGER NOT NULL,
  matched_count  INTEGER NOT NULL,
  imported_at    TEXT NOT NULL
);
ALTER TABLE job_contacts ADD COLUMN role TEXT NOT NULL DEFAULT 'other';
ALTER TABLE job_contacts ADD COLUMN why TEXT NOT NULL DEFAULT '';
ALTER TABLE job_contacts ADD COLUMN added_at TEXT
```

Value sets: `contact_steps.kind` connection_note|question|stay_in_touch|referral_ask|nudge|reply; `status` scheduled|drafted|sent|skipped|cancelled. `triggers.type` date|job_opens|funded|ready; `status` armed|fired|cancelled; `params` = `{"date":"YYYY-MM-DD"}` or `{"companyId":12}`; `fired_ref` = `{"type":"scan_result","id":881}` etc. `contact_events.kind` saved|status_changed|step_sent|step_drafted|woken|tagged|campaign_added|campaign_removed|job_linked|reply_saved|imported. `job_contacts.role` hiring_manager|engineer|recruiter|alumni|other.

#### 012_followups_replies.sql (Phase D)

```sql
CREATE TABLE followups (
  id              INTEGER PRIMARY KEY,
  job_id          INTEGER NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
  n               INTEGER NOT NULL,
  due_at          TEXT NOT NULL,
  status          TEXT NOT NULL DEFAULT 'scheduled',
  to_contact_id   INTEGER REFERENCES contacts(id) ON DELETE SET NULL,
  draft_text      TEXT,
  llm_call_id     INTEGER REFERENCES llm_calls(id) ON DELETE SET NULL,
  sent_text       TEXT,
  sent_at         TEXT,
  stopped_reason  TEXT,
  decision_id     INTEGER REFERENCES decision_log(id) ON DELETE SET NULL,
  created_at      TEXT NOT NULL,
  updated_at      TEXT NOT NULL,
  UNIQUE (job_id, n)
);
CREATE INDEX followups_due ON followups(status, due_at);
CREATE TABLE replies (
  id                INTEGER PRIMARY KEY,
  raw_text          TEXT NOT NULL,
  raw_sha           TEXT NOT NULL UNIQUE,
  from_addr         TEXT,
  subject           TEXT,
  received_at       TEXT,
  matched_job_id    INTEGER REFERENCES jobs(id) ON DELETE SET NULL,
  match_score       REAL,
  match_reason      TEXT,
  class             TEXT NOT NULL,
  deciding_phrase   TEXT,
  ics               TEXT,
  suggested         TEXT NOT NULL DEFAULT '[]',
  status            TEXT NOT NULL DEFAULT 'pending',
  saved_contact_id  INTEGER REFERENCES contacts(id) ON DELETE SET NULL,
  decision_id       INTEGER REFERENCES decision_log(id) ON DELETE SET NULL,
  created_at        TEXT NOT NULL,
  confirmed_at      TEXT
);
CREATE TABLE todo_items (
  id               INTEGER PRIMARY KEY,
  job_id           INTEGER REFERENCES jobs(id) ON DELETE CASCADE,
  title            TEXT NOT NULL,
  due_at           TEXT,
  source_reply_id  INTEGER REFERENCES replies(id) ON DELETE SET NULL,
  done_at          TEXT,
  created_at       TEXT NOT NULL
);
CREATE TABLE prep_logs (
  id          INTEGER PRIMARY KEY,
  day         TEXT NOT NULL,
  minutes     INTEGER NOT NULL,
  note        TEXT NOT NULL DEFAULT '',
  created_at  TEXT NOT NULL
)
```

Value sets: `followups.status` scheduled|drafted|sent|stopped; `n` 1|2. `replies.class` interview|responded|needs_action|rejected|offer|auto_confirmation|noise; `status` pending|confirmed|discarded.

#### 013_apply_answers_tier.sql (Phase E)

```sql
ALTER TABLE jobs ADD COLUMN tier TEXT;
ALTER TABLE jobs ADD COLUMN tier_suggested TEXT;
ALTER TABLE jobs ADD COLUMN tier_decision_id INTEGER REFERENCES decision_log(id) ON DELETE SET NULL;
ALTER TABLE jobs ADD COLUMN base_resume_path TEXT;
ALTER TABLE jobs ADD COLUMN base_resume_sha TEXT;
CREATE TABLE answer_bank (
  id             INTEGER PRIMARY KEY,
  question       TEXT NOT NULL,
  question_norm  TEXT NOT NULL,
  tags           TEXT NOT NULL DEFAULT '[]',
  answer         TEXT NOT NULL,
  word_limit     INTEGER,
  source_job_id  INTEGER REFERENCES jobs(id) ON DELETE SET NULL,
  llm_call_id    INTEGER REFERENCES llm_calls(id) ON DELETE SET NULL,
  approved_at    TEXT NOT NULL,
  used_count     INTEGER NOT NULL DEFAULT 0,
  updated_at     TEXT NOT NULL
);
CREATE INDEX answer_bank_q ON answer_bank(question_norm);
CREATE TABLE job_questions (
  id              INTEGER PRIMARY KEY,
  job_id          INTEGER NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
  position        INTEGER NOT NULL,
  question        TEXT NOT NULL,
  word_limit      INTEGER,
  answer_text     TEXT,
  answer_bank_id  INTEGER REFERENCES answer_bank(id) ON DELETE SET NULL,
  llm_call_id     INTEGER REFERENCES llm_calls(id) ON DELETE SET NULL,
  status          TEXT NOT NULL DEFAULT 'new',
  updated_at      TEXT NOT NULL
);
CREATE INDEX job_questions_job ON job_questions(job_id, position);
CREATE TABLE cover_letters (
  id           INTEGER PRIMARY KEY,
  job_id       INTEGER NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
  version      INTEGER NOT NULL,
  text         TEXT NOT NULL,
  word_count   INTEGER NOT NULL,
  llm_call_id  INTEGER REFERENCES llm_calls(id) ON DELETE SET NULL,
  created_at   TEXT NOT NULL,
  UNIQUE (job_id, version)
);
CREATE TABLE apply_fills (
  id                   INTEGER PRIMARY KEY,
  job_id               INTEGER NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
  ats                  TEXT NOT NULL,
  url                  TEXT NOT NULL,
  knockout             TEXT NOT NULL DEFAULT '{}',
  fields               TEXT NOT NULL DEFAULT '[]',
  status               TEXT NOT NULL DEFAULT 'running',
  error                TEXT,
  started_at           TEXT NOT NULL,
  finished_at          TEXT,
  submitted_marked_at  TEXT
);
CREATE INDEX apply_fills_job ON apply_fills(job_id, started_at)
```

Value sets: `jobs.tier`/`tier_suggested` A|B. `job_questions.status` new|drafted|approved. `apply_fills.ats` greenhouse|lever|ashby|workable|other; `status` running|done|failed|blocked.

#### 014_eval.sql (Phase F)

```sql
CREATE TABLE eval_cases (
  id                  INTEGER PRIMARY KEY,
  case_id             TEXT NOT NULL UNIQUE,
  prompt_id           TEXT NOT NULL,
  prompt_version      TEXT NOT NULL,
  case_path           TEXT NOT NULL,
  source_llm_call_id  INTEGER REFERENCES llm_calls(id) ON DELETE SET NULL,
  inputs_sha          TEXT NOT NULL,
  note                TEXT NOT NULL DEFAULT '',
  added_at            TEXT NOT NULL
);
CREATE INDEX eval_cases_prompt ON eval_cases(prompt_id)
```

#### Interview tables (moved into 012, PL-D14)

A confirmed interview invite (FUP-2, Phase D) creates the interview process and round 1, so these tables ship in `012_followups_replies.sql` (appended after `prep_logs`). The Interviews screen (INT-*) still lands in Phase F.

```sql
CREATE TABLE interview_processes (
  id            INTEGER PRIMARY KEY,
  job_id        INTEGER NOT NULL UNIQUE REFERENCES jobs(id) ON DELETE CASCADE,
  stage         TEXT NOT NULL DEFAULT 'applied',
  status        TEXT NOT NULL DEFAULT 'active',
  outcome       TEXT,
  created_from  TEXT NOT NULL DEFAULT 'manual',
  reply_id      INTEGER REFERENCES replies(id) ON DELETE SET NULL,
  created_at    TEXT NOT NULL,
  ended_at      TEXT
);
CREATE TABLE interview_rounds (
  id             INTEGER PRIMARY KEY,
  process_id     INTEGER NOT NULL REFERENCES interview_processes(id) ON DELETE CASCADE,
  seq            INTEGER NOT NULL,
  stage          TEXT NOT NULL,
  scheduled_at   TEXT,
  tz             TEXT,
  format         TEXT NOT NULL DEFAULT '',
  link_or_place  TEXT NOT NULL DEFAULT '',
  interviewers   TEXT NOT NULL DEFAULT '',
  status         TEXT NOT NULL DEFAULT 'to_schedule',
  asked          TEXT,
  insights       TEXT,
  felt           TEXT,
  next_step      TEXT,
  recorded_at    TEXT,
  created_at     TEXT NOT NULL
);
CREATE INDEX interview_rounds_process ON interview_rounds(process_id, seq)
```

Value sets: `interview_processes.stage` applied|recruiter_screen|technical|onsite|offer; `status` active|ended; `outcome` offer|rejected|withdrew|null; `created_from` reply|manual. `interview_rounds.stage` recruiter_screen|online_assessment|take_home|technical|hiring_manager|onsite|other; `status` to_schedule|scheduled|recorded; `felt` well|mixed|badly.

### 3.6 Settings catalogue (`settings` table)

Defaults are inserted with `INSERT OR IGNORE` by `Repo.ensure_default_settings()` at start-up; existing values are never overwritten. All values are strings. "Editable" keys are accepted by `PATCH /settings` after validation.

| Key | Default (fresh install) | Validation | Phase |
|---|---|---|---|
| `fit.passCutoff` | from `rules/scoring.json` | int; floor < cutoff ≤ 100 | existing |
| `fit.reviewBandFloor` | from rules | int 0–100 | existing |
| `resume.sendThreshold` | from rules (85) | int 0–100 | existing |
| `verdict.freshPostingHours` | from rules | int > 0 | existing |
| `spend.monthlyCapUsd` | `15` | float ≥ 0 | existing (default changes from 40 to 15 for fresh installs only) |
| `provider.<g>` / `model.<g>` / `effort.<g>` for g ∈ screening, research, kit, resume, audit, outreach | anthropic; `claude-haiku-5-5` (screening, research, kit, outreach) / `claude-opus-5-5` (resume, audit); effort `low` (screening, outreach), `medium` (research, kit), `high` (resume, audit) | provider ∈ anthropic, openai (+ `fake` only with `CAREER_OS_ALLOW_FAKE=1`); model priced and matches provider; effort ∈ low…max | A |
| `twin.root` | `TWIN_ROOT` env value, else empty | absolute path that exists and contains `02_Resume_System/Master_Resume.md` | A |
| `twin.gitCommit` | `true` | `true`/`false` | A |
| `ui.underTheHood` | `false` | bool | A |
| `dev.enabled` | `false` | bool | A (used F) |
| `obs.payloadRetentionDays` | `90` | int 1–3650 | A |
| `obs.logRetentionDays` | `30` | int 1–3650 | A |
| `obs.eventsRetentionDays` | `180` | int 1–3650 | A |
| `obs.logMaxMb` | `20` | int 1–1000 | A |
| `obs.maxDiskMb` | `500` | int 50–100000 | A |
| `insights.minGroupSize` | `20` | int 1–1000 | A |
| `scan.times` | `07:00,13:00` | comma list of `HH:MM`, 0–6 entries | B |
| `scan.sinceDays` | `3` | int 1–30 | B |
| `scan.verify` | `true` | bool | B |
| `scan.titlesInclude` | `[]` (JSON list; empty = use lane titles) | JSON list of strings | B |
| `scan.titlesExclude` | `["Senior","Sr","Staff","Principal","Lead","Manager","Director"]` | JSON list | B |
| `scan.locations` | `["United States","US remote"]` | JSON list | B |
| `scan.yearsOfExperience` | empty | empty or int 0–40 | B |
| `scan.aboveBand` | `label` | `label` \| `hide` | B |
| `targets.applicationsPerWeek` | `12` | int 0–200 | D |
| `targets.messagesPerWeek` | `30` | int 0–500 | D |
| `targets.referralAsksPerWeek` | `4` | int 0–100 | D |
| `targets.newPeoplePerWeek` | `8` | int 0–200 | D |
| `targets.prepHoursPerWeek` | `20` | int 0–100 | D |
| `caps.newNotesPerDay` | `5` | int 0–50 | C |
| `followup.firstAfterDays` | `7` | int 1–60 | D |
| `followup.secondAfterDays` | `14` | int > first, ≤ 90 | D |
| `tier.rule` | `fit70_fresh72_or_warm` | `fit70_fresh72_or_warm` \| `always_ask` | E |
| `tier.fitMin` | `70` | int 0–100 | E |
| `tier.freshHours` | `72` | int 1–720 | E |
| `tier.baseResumeByLane` | `{}` (no preselection until Priya sets it in Settings; real file names never appear in code, PL-D22) | JSON object lane-key or `*` → Twin-relative path of an existing `.pdf` | E |

### 3.7 Enum catalogue (`domain/types.py` additions)

```python
Column = Literal["queue", "to_apply", "applied", "screening", "interview", "offer", "rejected", "removed"]
OfferOutcome = Literal["pending", "accepted", "declined"]
Source = Literal["linkedin", "greenhouse", "lever", "ashby", "workday", "jsonld", "manual", "jobradar",
                 "scan", "linkedin_alert", "twin_import"]
Group = Literal["screening", "research", "kit", "resume", "audit", "outreach"]
SubjectType = Literal["job", "contact", "campaign", "scan_result", "followup", "reply", "today_item", "eval", "none"]
DecisionKind = Literal["today_rank", "triage", "tier_suggest", "routing", "followup_timing", "trigger_fire",
                       "contact_queue_rank", "reply_match", "reply_class"]
FeedbackKind = Literal["accepted", "edited", "regenerated", "change_requested", "gap_contested", "truth_fail",
                       "resume_score", "copied", "outcome"]
EventSource = Literal["worker", "bridge", "scan", "board_health", "twin", "housekeeping", "api", "import"]
EventStatus = Literal["started", "ok", "partial", "failed"]
LlmStatus = Literal["ok", "error", "refused", "schema_error", "cap_blocked"]
LineClass = Literal["traced", "reworded", "no_source"]
ContestResult = Literal["match", "new_fact", "rejected"]
TaskKind = Literal["scan", "retry_board", "retry_all", "discover_ats", "discover_new", "company_funded",
                   "linkedin_join", "evaluate_batch", "liveness", "housekeeping"]
TaskStatus = Literal["queued", "running", "succeeded", "failed", "cancelled"]
TriageGroup = Literal["worth", "maybe", "skip", "filtered"]
CompanyTier = Literal["A", "B", "C"]
BoardHealth = Literal["ok", "failing", "unknown"]
ContactStatus = Literal["later", "ready", "note_sent", "connected", "replied", "warm", "referral_asked", "referred"]
ContactSource = Literal["extension", "csv", "connections", "pasted_link", "manual", "reply"]
StepKind = Literal["connection_note", "question", "stay_in_touch", "referral_ask", "nudge", "reply"]
StepStatus = Literal["scheduled", "drafted", "sent", "skipped", "cancelled"]
TriggerType = Literal["date", "job_opens", "funded", "ready"]
ReplyClass = Literal["interview", "responded", "needs_action", "rejected", "offer", "auto_confirmation", "noise"]
Tier = Literal["A", "B"]
RoundStage = Literal["recruiter_screen", "online_assessment", "take_home", "technical", "hiring_manager",
                     "onsite", "other"]
ProcessStage = Literal["applied", "recruiter_screen", "technical", "onsite", "offer"]
ImportedStatus = Literal["Not applied", "Applied", "Screen", "Interview", "Offer", "Accepted",
                         "Rejected - no response", "Rejected after screen", "Rejected after interview",
                         "Closed - business needs", "Withdrew", "Skipped"]
```

`ContactStatus` replaces the old 4-value literal in Phase C (migration 010), not before.

`ProcessingStatus` (existing literal, no SQL CHECK) gains `"awaiting_tier"` in Phase E (PL-D15): a job that passes screening waits for the user's Tier A / Tier B choice instead of starting the paid build automatically. Until Phase E, passing jobs go straight to `awaiting_generation` as today.

---

## 4. Contracts

> Everything in this section is exact. Branches implement it as written. A branch that needs a change stops and reports; the change lands in the next contracts work package.

### 4.0 Conventions

#### 4.0.1 Transport and auth
- Base URL `http://127.0.0.1:<SERVICE_PORT>` (default 4317). JSON over HTTP. Auth per ADR-0019: `Authorization: Bearer <token>` (extension) or the `twin_session` cookie + `X-Twin: 1` on non-GET (web).
- Routers: one file per area in `service/src/career_os/api/`. Paths below are absolute. Existing routers keep their prefixes; new routers use `APIRouter(tags=[…])` with **no prefix** and full paths, so two files can serve `/jobs/{id}/…` sub-paths without touching `api/jobs.py`.

#### 4.0.2 JSON style
- Field names camelCase. Times: ISO-8601 strings with offset (`ISODate`). Local days: `"YYYY-MM-DD"` (`LocalDay`). Money: USD `number`, 4 decimals max. IDs: integers.
- **Nullable vs optional:** in responses every field is always present; "no value" is `null`. In request bodies an optional field may be omitted. Pydantic ↔ TypeScript mapping:

| Pydantic | TypeScript |
|---|---|
| `x: T` | `x: T` |
| `x: T \| None` (response, required) | `x: T \| null` |
| `x: T \| None = None` (request) | `x?: T \| null` |
| `x: list[T] = []` (request) | `x?: T[]` |
| `Literal["a","b"]` | `"a" \| "b"` |
| `dict[str, T]` | `Record<string, T>` |

#### 4.0.3 Status codes

| Code | Meaning |
|---|---|
| 200 | OK with body |
| 201 | Created; body is the created object |
| 202 | Background work queued; body is `TaskOut` |
| 204 | OK, no body |
| 401 | No or wrong token/cookie |
| 403 | Forbidden: cookie request without `X-Twin`, non-local host on `/app`, or developer view off (`code: dev_disabled`) |
| 404 | No such object (`detail: "<thing> not found"`) |
| 409 | Conflict: changed since read (`stale`), duplicate (`duplicate`), already running (`busy`), spend cap (`spend_cap`), download blocked (`truth_blocked`), daily note cap (`cap_daily_notes`) |
| 422 | Invalid input or move not allowed (`not_allowed`); FastAPI validation errors keep FastAPI's list format |
| 501 | Stub from a contracts WP (`not_implemented`) |
| 503 | A dependency is missing: Node, career-ops `node_modules`, pdflatex, API key, Twin folder (`dependency_missing`) |

#### 4.0.4 Error body

```ts
export type ErrorCode =
  | "spend_cap" | "stale" | "duplicate" | "busy" | "truth_blocked" | "cap_daily_notes"
  | "not_allowed" | "dev_disabled" | "dependency_missing" | "not_implemented";
export interface ErrorOut { detail: string; code: ErrorCode | null }
```

Server side (`service/src/career_os/api/errors.py`, Phase A contracts):

```python
class ApiError(Exception):
    def __init__(self, status: int, detail: str, code: ErrorCode | None = None, **extra: Any):
        self.status, self.detail, self.code, self.extra = status, detail, code, extra


def install(app: FastAPI) -> None:
    @app.exception_handler(ApiError)
    async def _h(_: Request, e: ApiError) -> JSONResponse:
        return JSONResponse(status_code=e.status, content={"detail": e.detail, "code": e.code, **e.extra})
```

Existing `HTTPException` responses stay valid (`code` absent → the client treats it as `null`). `shared/http.ts errorText()` keeps reading `detail`.

#### 4.0.5 Synchronous vs background work
- **Model calls that take seconds** (draft a note, a follow-up, an answer, a cover letter, contest check/rewrite) run synchronously in the request (thread pool), with the provider timeout 90 s. The UI shows a progress bar.
- **Long work** (screening, resume build) uses the existing job `processing_status` states.
- **Bridge runs and imports** return `202 TaskOut`; the UI polls `GET /tasks/{id}` every 2 s.

#### 4.0.6 Spending endpoints
Every endpoint that can spend money: (1) has a matching `GET /estimate?action=…` the UI calls first to label the button ("est. $0.02"); (2) raises `409 spend_cap` before calling a provider when the cap is reached; (3) returns the `llmCallId`(s) it produced.

#### 4.0.7 Where contract code lives

| Side | Location | Rule |
|---|---|---|
| Pydantic | `service/src/career_os/domain/contracts/<area>.py` | Pure (imports only `domain.types`, `pydantic`). One file per area below. Names identical to the TS names. |
| TypeScript | `shared/types/<area>.ts`, re-exported by `shared/types/index.ts` | Hand-written mirror. |
| Existing models | `domain/models.py` | Stay; `shared/types/core.ts` holds today's `extension/src/types.ts` content (moved verbatim, then extended where §4 says). |

#### 4.0.8 Contract tests
- `service/tests/api/test_openapi_contract.py` (existing) snapshots `/openapi.json`. Regenerate the snapshot only in contracts WPs.
- New `service/tests/api/test_ts_contract.py` (Phase A contracts): for every schema in `components.schemas` whose name appears as `export interface <Name>` in `shared/types/*.ts`, compare field names and optionality.

```python
IFACE = re.compile(r"export interface (\w+)(?: extends ([\w, ]+))? \{(.*?)\n\}", re.S)
FIELD = re.compile(r"^\s*(\w+)(\?)?:\s*(.+?);\s*(?://.*)?$", re.M)


def ts_interfaces() -> dict[str, dict[str, bool]]:
    out: dict[str, dict[str, bool]] = {}
    for f in sorted((REPO / "shared" / "types").glob("*.ts")):
        for name, _ext, body in IFACE.findall(f.read_text(encoding="utf-8")):
            out[name] = {m.group(1): bool(m.group(2)) for m in FIELD.finditer(body)}
    return out


def test_ts_matches_openapi(client):
    schemas = client.get("/openapi.json").json()["components"]["schemas"]
    ts = ts_interfaces()
    problems = []
    for name, fields in ts.items():
        if name not in schemas or "properties" not in schemas[name]:
            continue
        props = schemas[name]["properties"]
        required = set(schemas[name].get("required", []))
        for f in fields.keys() - props.keys():
            problems.append(f"{name}.{f}: in TypeScript, not in the API")
        for f in props.keys() - fields.keys():
            problems.append(f"{name}.{f}: in the API, not in TypeScript")
    assert problems == []
```

  (`extends` fields are checked on the parent interface; response models are `required` on every field, so optionality is checked only for request models listed in `REQUEST_MODELS`.)
- A Vitest test per area renders its page with fixture JSON typed by these interfaces (`satisfies`), so a type change breaks the build.

#### 4.0.9 Instrumentation column
Each endpoint table has a **Records** column naming the observability calls the implementation must make: `D:<kind>` = `obs.decisions.record`, `O:<kind>` = `obs.decisions.user_chose`, `F:<kind>` = `obs.feedback.record`, `E:<source>.<kind>` = `obs.events.emit/span`, `L` = model calls through `Llm` (always traced). "—" means nothing beyond the access log.

### 4.1 `shared/types` layout

```
shared/types/
  index.ts        export * from each file below
  core.ts         existing types moved from extension/src/types.ts (Column gains "offer"; Source gains "scan" | "linkedin_alert" | "twin_import")
  common.ts       ISODate, LocalDay, ErrorCode, ErrorOut, TaskKind, TaskStatus, TaskOut, SubjectType, SubjectRef, Money
  platform.ts     §4.2
  jobs.ts         §4.3
  truth.ts        §4.4
  discover.ts     §4.5
  companies.ts    §4.6
  capture.ts      §4.7
  people.ts       §4.8, §4.9
  campaigns.ts    §4.10
  today.ts        §4.11
  replies.ts      §4.12
  decide.ts       §4.13
  answers.ts      §4.14
  apply.ts        §4.15
  interviews.ts   §4.16
  insights.ts     §4.17
  memory.ts       §4.18
  dev.ts          §4.19
```

```ts
// common.ts
export type ISODate = string;
export type LocalDay = string;
export type TaskKind =
  | "scan" | "retry_board" | "retry_all" | "discover_ats" | "discover_new" | "company_funded"
  | "linkedin_join" | "evaluate_batch" | "liveness" | "housekeeping";
export type TaskStatus = "queued" | "running" | "succeeded" | "failed" | "cancelled";
export interface TaskOut {
  id: number;
  kind: TaskKind;
  status: TaskStatus;
  requestedAt: ISODate;
  startedAt: ISODate | null;
  finishedAt: ISODate | null;
  error: string | null;
  result: Record<string, unknown> | null;   // shape per kind, documented where the task is started
}
export type SubjectType =
  | "job" | "contact" | "campaign" | "scan_result" | "followup" | "reply" | "today_item" | "eval" | "none";
export interface SubjectRef { type: SubjectType; id: number | null }
```

### 4.2 Platform (Phase A unless noted)

| Method | Path | Request | Response | Errors | Records |
|---|---|---|---|---|---|
| GET | `/health` | — | `Health` (extended) | — | — |
| GET | `/meta` | — | `Meta` (extended) | — | — |
| GET | `/status` | — | `StatusOut` | — | — |
| GET | `/settings` | — | `SettingsOut` (existing) | — | — |
| PATCH | `/settings` | `Record<string,string>` (existing body) | `SettingsOut` | 422 | — |
| GET | `/spend` | — | `Spend` (existing) | — | — |
| GET | `/estimate` | query `action: EstimateAction`, `count?: int=1`, `jobId?: int` | `EstimateOut` | 422 | — |
| GET | `/tasks/{id}` | — | `TaskOut` | 404 | — |
| GET | `/tasks` | query `kind?`, `status?`, `limit?: int=20` | `TaskList` | — | — |
| POST | `/signals/copy` | `CopySignal` | 204 | 404 | `F:copied` |
| GET | `/app`, `/app/{path}` | — | HTML / asset; sets cookie | 403 | — |

```ts
// platform.ts
export interface Health {                // existing fields kept, new ones added
  ok: boolean;
  profile: string;
  latex: string;
  apiKey: boolean;
  openaiKey: boolean;
  rules: string;
  twin: { ok: boolean; root: string; gitRepo: boolean; detail: string };
  node: { ok: boolean; version: string | null };                         // Phase B fills; Phase A returns ok=false, version=null
  careerOps: { ok: boolean; commit: string | null; nodeModules: boolean; playwright: boolean };   // Phase B
  web: { built: boolean };
}

export type StageKey = "in_progress" | "applied" | "screen" | "interview" | "offer" | "rejected" | "skipped";
export interface Meta {                  // existing fields kept
  columns: Column[];
  labels: Record<Column, string>;
  transitions: Record<Column, Column[]>;
  closableFrom: Column[];
  closedOutcomes: Record<ClosedOutcome, string>;
  rejectionOutcomes: Record<RejectionOutcome, string>;
  rejectionFrom: Partial<Record<Column, RejectionOutcome>>;
  thresholds: Record<string, number>;
  stageOf: Record<Column, StageKey>;               // queue,to_apply→in_progress; removed→skipped; …
  stageLabels: Record<StageKey, string>;           // "In progress", "Applied", "Screen", "Interview", "Offer", "Rejected", "Skipped"
  boardColumns: StageKey[];                        // order of Board view columns
  offerOutcomes: Record<OfferOutcome, string>;     // pending → "Pending", accepted → "Accepted", declined → "Declined"
}
export type OfferOutcome = "pending" | "accepted" | "declined";

export type AgentState = "idle" | "screening" | "building" | "scanning" | "working";
export interface StatusOut {
  agent: { state: AgentState; detail: string | null };   // "Building resume · Cohere Health"
  spend: { monthUsd: number; capUsd: number };
  scan: { lastAt: ISODate | null; nextAt: ISODate | null; running: boolean };   // Phase A: all null/false
  nothingSent: true;
}

export type EstimateAction =
  | "screen" | "tailor" | "cover_letter" | "answer" | "note" | "followup" | "contest" | "resume_edit" | "eval_replay";
export interface EstimateOut {
  action: EstimateAction;
  count: number;
  usd: number;           // total for count items
  perItemUsd: number;
  model: string;
  basis: "history" | "typical";   // history = mean cost of the last 20 ok calls of that prompt; typical = rules/pricing.json typicalTokens
}

export interface TaskList { tasks: TaskOut[] }

export type CopyTarget = "contact_step" | "followup" | "job_question" | "cover_letter";
export interface CopySignal { targetType: CopyTarget; targetId: number; text: string }
```

`StatusOut.agent.state` rules (first match): any task `running` with kind `scan` → `scanning`; any job `generating` → `building` (detail "Building resume · <company>"); any job `screening` → `screening`; any task running → `working`; else `idle`.

`EstimateAction` → prompt ids for history: screen→`screening`; tailor→sum of `research,kit,resume,audit,fit_edit,scoring` means; cover_letter→`cover_letter`; answer→`answer`; note→`outreach_note`; followup→`followup_email`; contest→`contest_match`+`contest_rewrite`; resume_edit→`audit`+`score` (a manual edit, Remove line or Replace line re-audits and re-scores); eval_replay→ computed by the CLI. `rules/pricing.json` gains:

```json
"typicalTokens": {
  "screening": {"input": 9000, "output": 1500},
  "research": {"input": 3000, "output": 2500, "webSearches": 3},
  "kit": {"input": 14000, "output": 3500},
  "resume": {"input": 16000, "output": 4000},
  "audit": {"input": 18000, "output": 2500},
  "fit_edit": {"input": 6000, "output": 1500},
  "scoring": {"input": 8000, "output": 1500},
  "cover_letter": {"input": 12000, "output": 600},
  "answer": {"input": 12000, "output": 500},
  "outreach_note": {"input": 9000, "output": 300},
  "followup_email": {"input": 6000, "output": 300},
  "contest_match": {"input": 9000, "output": 400},
  "contest_rewrite": {"input": 4000, "output": 300}
}
```

`/signals/copy` looks up the draft text of the target and records `F:copied` with `before` = draft, `after` = `text`, linked to the target's `llm_call_id`.

Route patterns (`shared/routes.ts parse`), exact:

| Pattern | Route |
|---|---|
| `/app/` or `/app/today` | `{name:"today"}` |
| `/app/jobs` | `{name:"jobs", tab:"discover"}` |
| `/app/jobs/(discover\|in-progress\|applied\|board\|companies)` | `{name:"jobs", tab}` |
| `/app/jobs/:id(\d+)` | `{name:"job", id, step:"decide"}` (the page then redirects to the job's current step) |
| `/app/jobs/:id/(decide\|prepare\|reach\|apply\|followup)` | `{name:"job", id, step}` |
| `/app/people` | `{name:"people"}` |
| `/app/people/everyone` | `{name:"people-everyone"}` |
| `/app/people/:id(\d+)` | `{name:"person", id}` |
| `/app/people/campaigns` | `{name:"campaigns"}` |
| `/app/people/campaigns/:id(\d+)` | `{name:"campaign", id}` |
| `/app/interviews` | `{name:"interviews"}` |
| `/app/insights` | `{name:"insights"}` |
| `/app/memory` | `{name:"memory", path:null}` |
| `/app/memory/<rest>` | `{name:"memory", path: decodeURIComponent(rest)}` |
| `/app/settings` | `{name:"settings"}` |
| `/app/settings/developer` | `{name:"settings-developer"}` |
| anything else | `{name:"not-found"}` |

### 4.3 Jobs and board (Phase A)

| Method | Path | Request | Response | Errors | Records |
|---|---|---|---|---|---|
| GET | `/jobs` | query `view?: "in_progress"\|"applied"\|"board"\|"all"` (default `all`), `column?`, `q?`, `importStatus?: "unknown"` | `JobList` (JobSummary extended) | — | — |
| GET | `/jobs/{id}` | — | `JobDetail` (extended) | 404 | — |
| POST | `/jobs/{id}/move` | `MoveBody` (extended) | `JobOut` | 404, 409 stale, 422 not_allowed | `F:outcome` on moves to screening/interview/offer/rejected |
| POST | `/jobs/{id}/offer` | `OfferBody` | `JobOut` | 404, 422 | `F:outcome` (`offer:<outcome>`) |
| PATCH | `/jobs/{id}/import-status` | `ImportStatusBody` | `JobOut` | 404, 422 | `F:outcome` |
| existing | `POST /jobs`, `PATCH /jobs/{id}`, `/approve`, `/remove`, `/override`, `/retry`, `/rescreen`, `PUT /jobs/{id}/resume`, `POST /jobs/{id}/regenerate`, `GET /jobs/{id}/artifacts/{kind}`, `GET /funnel`, `/contacts*` | unchanged | unchanged | + `GET …/artifacts/pdf` returns `409 truth_blocked` while any current `resume_lines` row is `no_source` without a resolution | — |

```ts
// core.ts changes
export type Column = "queue" | "to_apply" | "applied" | "screening" | "interview" | "offer" | "rejected" | "removed";
export type Source = "linkedin" | "greenhouse" | "lever" | "ashby" | "workday" | "jsonld" | "manual" | "jobradar"
  | "scan" | "linkedin_alert" | "twin_import";

// JobSummary gains (all always present):
//   offerOutcome: OfferOutcome | null;
//   importStatus: "unknown" | null;
//   appliedAt: ISODate | null;            // first stage event into "applied"
//   steps: JobSteps;
//   nextStep: JobStep;
//   tier: "A" | "B" | null;               // Phase E fills; null before

// jobs.ts
export type StepState = "done" | "now" | "todo";
export interface JobSteps { decide: StepState; prepare: StepState; reach: StepState; apply: StepState; followup: StepState }

export interface MoveBody {                 // existing fields kept
  to?: Column;
  closedOutcome?: ClosedOutcome;
  note?: string;
  rejectionOutcome?: RejectionOutcome | null;   // overrides the derived outcome ("Rejected from?")
  offerOutcome?: OfferOutcome | null;           // used when to = "offer"; default "pending"
}
export interface OfferBody { outcome: OfferOutcome; note?: string | null }
export type ImportedStatus =
  | "Not applied" | "Applied" | "Screen" | "Interview" | "Offer" | "Accepted"
  | "Rejected - no response" | "Rejected after screen" | "Rejected after interview"
  | "Closed - business needs" | "Withdrew" | "Skipped";
export interface ImportStatusBody { status: ImportedStatus }
```

Step state rules (`domain/steps.py`, pure, Phase A; later phases only add facts):

| Step | `done` when | `now` when |
|---|---|---|
| decide | `column_key` ≠ `queue`, or `processing_status` ∈ {awaiting_generation, generating, ready, needs_attention} | not done |
| prepare | `processing_status = ready` and resume score ≥ threshold, or `tier = 'B'` with `base_resume_path` | decide done and not done |
| reach | at least one `contact_steps` row for this job with status `sent`, or `job_contacts` has a contact with status ≥ `note_sent` (Phase C); before Phase C: never done | prepare done and not done |
| apply | `column_key` ∈ {applied, screening, interview, offer, rejected} with a stage event into `applied` | prepare done and not done (reach is skippable) |
| followup | a follow-up `sent` or `stopped`, or `column_key` ∈ {screening, interview, offer, rejected} | apply done and not done |

`nextStep` = the first step whose state is `now`, else `followup`.

`ImportedStatus` → database (PATCH `/jobs/{id}/import-status`): Not applied → `removed` (reason `manual`); Applied → `applied`; Screen → `screening`; Interview → `interview`; Offer → `offer` (pending); Accepted → `offer` + closed `accepted`; Rejected - no response → `rejected` (`rejected_direct`); Rejected after screen → `rejected` (`rejected_after_screen`); Rejected after interview → `rejected` (`rejected_after_interview`); Closed - business needs → closed `closed_business_needs`; Withdrew → closed `withdrew`; Skipped → `removed` (`manual`). Each writes the stage events with `actor='user'`, `reason='import_status'` and clears `import_status`.

### 4.4 Resume truth and contests (Phase A)

| Method | Path | Request | Response | Errors | Records |
|---|---|---|---|---|---|
| GET | `/jobs/{id}/resume/provenance` | query `version?` | `Provenance` | 404 (no tex yet) | — |
| POST | `/jobs/{id}/resume/lines/{lineNo}/remove` | `{ baseVersion: number }` | `Provenance` | 404, 409 stale | `F:edited` (before=line, after="") |
| GET | `/jobs/{id}/resume/lines/{lineNo}/candidates` | — | `LineCandidates` | 404 | — |
| POST | `/jobs/{id}/resume/lines/{lineNo}/replace` | `ReplaceLineBody` | `Provenance` | 404, 409 stale, 422 | `F:edited` |
| GET | `/jobs/{id}/gaps` | — | `GapList` | 404 | — |
| GET | `/master-resume/sections` | — | `MasterSections` | 503 (Twin missing) | — |
| POST | `/jobs/{id}/contests` | `ContestIn` | `ContestOut` | 404, 409 spend_cap, 422 | `L` (`contest_match` when needed), `F:gap_contested` |
| POST | `/contests/{id}/confirm` | `ContestConfirm` | `ContestConfirmOut` | 404, 409 stale/spend_cap, 422 | `L` (`contest_rewrite`), `E:twin.write`, `F:gap_contested` (detail.result) |

```ts
// truth.ts
export type LineClass = "traced" | "reworded" | "no_source";
export interface DiffToken { op: "eq" | "del" | "ins"; text: string }
export interface ResumeLine {
  lineNo: number;                      // 0-based index among bullet/line items of the tex body
  section: string;                     // EDUCATION | EXPERIENCE | PROJECTS | PUBLICATION | SKILLS | HEADER
  text: string;                        // plain text (LaTeX stripped)
  class: LineClass;
  sourcePath: string | null;           // Twin-relative, e.g. "02_Resume_System/Master_Resume.md"
  sourceText: string | null;
  diff: DiffToken[] | null;            // only for "reworded": word diff source → line
  numbersOk: boolean;
  keywordsAdded: string[];             // JD keywords present in the line but not in the source
  resolution: "removed" | "replaced" | "contested" | null;
}
export interface Provenance {
  jobId: number;
  artifactId: number;
  version: number;
  lines: ResumeLine[];
  counts: { traced: number; reworded: number; noSource: number };
  downloadBlocked: boolean;            // any no_source line without a resolution
  score: number | null;
  threshold: number;
  pageFillPct: number | null;
  keywordPct: number | null;
}
export interface LineCandidate { text: string; sourcePath: string; score: number }
export interface LineCandidates { lineNo: number; candidates: LineCandidate[] }   // up to 5, best first
export interface ReplaceLineBody { baseVersion: number; sourcePath: string; sourceText: string }

export interface Gap {
  key: string;                         // stable: "req:<sha8 of requirement>" or "line:<lineNo>"
  requirement: string;
  suggestion: string;
  status: "open" | "contested" | "closed";
  contestId: number | null;
}
export interface GapList { gaps: Gap[] }

export interface MasterSection { key: string; heading: string; kind: "role" | "project" | "coursework" | "other" }
export interface MasterSections { sections: MasterSection[] }   // key = "master:<slug>"

export interface ContestIn {
  lineNo?: number | null;              // from a red line
  gapKey?: string | null;              // from Honest gaps (exactly one of lineNo / gapKey)
  whatYouDid: string;                  // 10–1000 chars
  where: string;                       // a MasterSection.key or "new"
  proofUrl?: string | null;
}
export type ContestResult = "match" | "new_fact" | "rejected";
export interface ContestOut {
  id: number;
  result: ContestResult;
  matchedPath: string | null;
  matchedText: string | null;          // the Master Resume / lane line that supports it (verbatim)
  proposedAddition: { section: string; text: string; dated: LocalDay } | null;   // for new_fact
  reason: string | null;               // for rejected: e.g. "the number 40% is not in what you wrote"
  numberProblems: string[];
  llmCallIds: number[];
}
export interface ContestConfirm { editedText?: string | null }   // edited wording for a new fact
export interface TwinChangeOut {
  id: number; path: string; source: "contest" | "edit" | "answer_bank" | "interview";
  section: string | null; summary: string; gitStatus: "committed" | "not_committed_local_edits" | "not_a_repo" | "failed";
  gitCommit: string | null; createdAt: ISODate;
}
export interface ContestConfirmOut { provenance: Provenance; twinChange: TwinChangeOut | null }
```

Contest algorithm (`domain/contest.py` pure + `api/contests.py`):
1. `numbers_in(whatYouDid)` (port of `story-provenance-check.mjs` numeric-claim rule): every number in the text must also be in the text of the chosen section (`where` ≠ `new`) or is accepted as part of a new fact (`where` = `new`). A number that the user typed into a `match` path but is absent from the matched source line → `rejected` with `numberProblems`.
2. `where` = a section: search that section's lines with `verify.normalise` + token-run match (`truth._contains_run`) for a line sharing ≥ 60% of the user's content tokens. Found → `match` (no model call). Not found → `contest_match` prompt (group `outreach`) returns up to 3 candidate line quotes; code keeps only quotes that `verify_quote` finds verbatim in the Master Resume. One kept → `match`; none → `new_fact` proposal.
3. `where` = `new` → `new_fact` with `proposedAddition.text` = the user's text trimmed to one sentence (no model call), `section` = "Additional experience" unless the user picked a heading later.
4. Confirm: `new_fact` → `twin_write` appends under the section heading a bullet `- <text> _(added by you YYYY-MM-DD)_` (+ ` [proof](<url>)` when given) → the cache refreshes. Both paths → `contest_rewrite` prompt rewrites the resume line from the source line (allowed: user's wording; numbers only from the source); Stage 0 code check (`code_stage0`) must pass, else `422 not_allowed` with the reason → recompile → recompute `resume_lines` → mark the old line `resolution='contested'`.

### 4.5 Discover and scans (Phase B)

| Method | Path | Request | Response | Errors | Records |
|---|---|---|---|---|---|
| GET | `/discover` | query `days?: int=7` | `DiscoverOut` | — | — |
| POST | `/scans` | `{ trigger?: "manual" }` | 202 `TaskOut` | 409 busy (body = the running task) | `E:scan.requested` |
| GET | `/scans/latest` | — | `ScanStatus` | — | — |
| GET | `/discover/filtered` | query `runId?` (default latest) | `FilteredOut` | — | — |
| POST | `/discover/{id}/evaluate` | — | 201 `JobOut` | 404, 409 duplicate (job exists → body `{detail, code, jobId}`), 503 | `E:bridge.fetch_jd`, `O:triage` (chosen "evaluate") |
| POST | `/discover/evaluate-all` | `{ ids: number[] }` (≤ 50) | 202 `TaskOut` (`result` = `{created: number[], duplicates: number[], failed: {id,reason}[]}`) | 422 | per item as above |
| POST | `/discover/{id}/skip` | `{ reason?: string \| null }` | `ScanResultRow` | 404 | `O:triage` (chosen "skip") |
| POST | `/discover/{id}/restore` | — | `ScanResultRow` | 404 | `O:triage` (chosen "restore") |
| POST | `/discover/linkedin-alert` | `{ text: string }` (≤ 200 KB) | `AlertImportOut` | 422, 503 | `E:bridge.linkedin_import`, `D:triage` per new row |

```ts
// discover.ts
export type TriageGroup = "worth" | "maybe" | "skip" | "filtered";
export interface ScanRunOut {
  id: number; trigger: "schedule" | "manual" | "retry"; status: "running" | "ok" | "partial" | "failed";
  startedAt: ISODate; finishedAt: ISODate | null;
  scanned: number; found: number; filtered: number; duplicates: number; added: number;
  closedDropped: number; boardErrors: number; costUsd: 0;
}
export interface ScanStatus {
  lastRun: ScanRunOut | null;
  nextAt: ISODate | null;
  running: boolean;
  taskId: number | null;
  companies: number;          // enabled tracked companies
  boards: number;             // distinct providers among them
}
export interface ResultSignals { warmCount: number; repostCount: number; aboveBand: boolean; triggerContactIds: number[] }
export interface ScanResultRow {
  id: number;
  title: string;
  company: string;
  companyId: number | null;
  companyTier: "A" | "B" | "C" | null;
  location: string;
  portal: string;             // provider id from career-ops, e.g. "greenhouse"
  sourceLabel: string;        // "Company board", "LinkedIn alert", "HN Who's hiring", "Built In"
  url: string;
  postedAt: ISODate | null;
  firstSeen: LocalDay;
  fresh: boolean;             // posted < 24 h ago
  group: TriageGroup;
  groupReason: string;        // one line, e.g. "title matches Agentic AI Engineer · US remote"
  signals: ResultSignals;
  jobId: number | null;
}
export interface DiscoverOut {
  scan: ScanStatus;
  groups: { worth: ScanResultRow[]; maybe: ScanResultRow[]; skip: ScanResultRow[] };
  filteredCount: number;
  evaluateAll: { count: number; estimateUsd: number };
}
export interface FilteredReason { status: string; label: string; count: number }   // status = career-ops co_status
export interface FilteredOut { runId: number | null; reasons: FilteredReason[]; rows: ScanResultRow[] }
export interface AlertImportOut { added: number; already: number; found: number; message: string }
```

`sourceLabel` map from `portal`: `hackernews`/`hn*` → "HN Who's hiring"; `builtin*` → "Built In"; `linkedin` (alert) → "LinkedIn alert"; otherwise "Company board". `FilteredReason.label` map: `skipped_title` "Senior / off-target title", `skipped_location` "Outside your locations", `skipped_age` "Older than the scan window", `skipped_experience` "Asks more years than your band", `skipped_expired` "Closed posting", `skipped_content` "Content filter", `skipped_visa` "Visa filter", `skipped_country_eligibility` "Country eligibility", `skipped_no_apply_control` "No apply button found", `skipped_invalid_url` "Invalid link", `skipped_blocked_host` "Blocked host". "Show filtered" rows can be restored: restore moves the row to `maybe` and the next scan's filter is unchanged (filters live in Settings).

Triage (`domain/triage.py`, pure; port of career-ops `modes/triage.md` + `docs/AUTOMATION.md` §2 as code):

```python
def triage(title: str, location: str, posted_at: datetime | None, now: datetime, s: TriageSettings,
           lanes: LanesRules, gates: GatesRules, rule_ref: str) -> tuple[TriageGroup, str, Decision]:
    """worth: a lane title rule scores ≥ 3 points and location passes and not above band.
       maybe: lane score 1–2, or location unclear ("Remote" with no country), or above band with scan.aboveBand=label.
       skip:  no lane points, or a gate-level title failure (Senior/Staff/Principal… whole word, ADR 0013 list).
       Returns (group, one-line reason, Decision(kind="triage", subject_type="scan_result", …))."""
```

### 4.6 Companies and board health (Phase B)

| Method | Path | Request | Response | Errors | Records |
|---|---|---|---|---|---|
| GET | `/companies` | — | `CompanyList` | — | — |
| POST | `/companies` | `CompanyIn` | 201 `CompanyRow` | 409 duplicate | — |
| PATCH | `/companies/{id}` | `CompanyPatch` | `CompanyRow` | 404, 409 duplicate | — |
| DELETE | `/companies/{id}` | — | 204 | 404 | — |
| POST | `/companies/discover` | `{ names: string[] }` (1–100) | 202 `TaskOut` (`result` = `DiscoverBoardsResult`) | 422, 503 | `E:bridge.discover_ats` |
| POST | `/companies/bulk` | `{ entries: CompanyIn[] }` | `BulkCompaniesOut` | 422 | — |
| GET | `/boards/health` | — | `BoardHealthOut` | — | — |
| POST | `/boards/{companyId}/retry` | — | 202 `TaskOut` | 404, 409 busy | `E:board_health.retry` |
| POST | `/boards/retry-all` | — | 202 `TaskOut` | 409 busy | `E:board_health.retry_all` |
| GET | `/company-suggestions` | — | `SuggestionsOut` | — | — |
| POST | `/company-suggestions/refresh` | — | 202 `TaskOut` | 409 busy | `E:bridge.discover_new`, `E:bridge.company_funded` |
| POST | `/company-suggestions/{id}/add` | `{ tier?: "A"\|"B"\|"C" }` | `CompanyRow` | 404 | Phase C: fires funded triggers (`D:trigger_fire`) |
| POST | `/company-suggestions/{id}/dismiss` | — | 204 | 404 | — |

```ts
// companies.ts
export type CompanyTier = "A" | "B" | "C";
export type BoardHealth = "ok" | "failing" | "unknown";
export interface CompanyRow {
  id: number; name: string; tier: CompanyTier; careersUrl: string; apiUrl: string | null;
  provider: string | null; enabled: boolean; health: BoardHealth; healthReason: string | null;
  failingSince: ISODate | null; openRoles: number; peopleCount: number; source: string;
}
export interface CompanyList { companies: CompanyRow[] }
export interface CompanyIn { name: string; careersUrl?: string | null; apiUrl?: string | null; provider?: string | null; tier?: CompanyTier | null }
export interface CompanyPatch { name?: string | null; tier?: CompanyTier | null; careersUrl?: string | null; apiUrl?: string | null; provider?: string | null; enabled?: boolean | null }
export interface ResolvedBoard { name: string; provider: string; careersUrl: string; apiUrl: string | null; openRoles: number | null }
export interface DiscoverBoardsResult { resolved: ResolvedBoard[]; unresolved: { name: string; reason: string }[] }
export interface BulkCompaniesOut { added: CompanyRow[]; skipped: { name: string; reason: string }[] }
export type BoardStatus = "not_responding" | "retrying" | "moved" | "working";
export interface BoardHealthRow {
  companyId: number; name: string; reason: string; since: ISODate | null; status: BoardStatus; taskId: number | null;
}
export interface BoardHealthOut { failing: BoardHealthRow[]; working: number }
export interface SuggestionRow { id: number; name: string; kind: "seen" | "funded"; detail: Record<string, unknown>; firstSeenAt: ISODate }
export interface SuggestionsOut { seen: SuggestionRow[]; funded: SuggestionRow[] }
```

"Update board link" = `PATCH /companies/{id} {careersUrl, apiUrl?, provider?}` then `POST /boards/{id}/retry`. `status = "moved"` when the last retry failed with HTTP 404 on a board that previously worked (from `portal-health.tsv` / receipt error text containing `404`).

### 4.7 Capture: extension popup (Phase C)

| Method | Path | Request | Response | Errors | Records |
|---|---|---|---|---|---|
| POST | `/jobs/check` | `{ draft: JobDraft }` | `InstantCheck` | 422 | — (zero tokens, code gates only) |
| POST | `/jobs` | existing `JobCreate` | existing | existing | — |
| POST | `/contacts` | `ContactCreate` (§4.8) | 201 `ContactOut` | 409 duplicate | `E:import.contact_saved` |

```ts
// capture.ts
export interface InstantGate { gate: GateName; outcome: "pass" | "fail" | "unclear"; note: string }
export interface InstantCheck {
  gates: InstantGate[];
  capabilityHint: string | null;     // e.g. "Lane: Agentic AI Engineer" from lane title rules
  peopleCount: number;               // contacts at this company (normalised)
  duplicates: JobSummary[];
}
```

### 4.8 People and contacts (Phase C)

| Method | Path | Request | Response | Errors | Records |
|---|---|---|---|---|---|
| GET | `/people/queue` | — | `PeopleQueue` | — | `D:contact_queue_rank` (deduped) |
| GET | `/contacts` | query `q?`, `companyId?`, `campaignId?`, `status?`, `tag?` | `ContactList2` | — | — |
| POST | `/contacts` | `ContactCreate` | 201 `ContactOut` | 409 duplicate (`existing: ContactSummary`) | — |
| GET | `/contacts/{id}` | — | `ContactDetail` | 404 | — |
| PATCH | `/contacts/{id}` | `ContactPatch2` | `ContactOut` | 404 | — |
| DELETE | `/contacts/{id}` | — | 204 | 404 | — |
| POST | `/contacts/{id}/status` | `{ status: ContactStatus; note?: string \| null }` | `ContactOut` | 404, 422 | `F:outcome` (`reply` when → replied) |
| PUT | `/contacts/{id}/tags` | `{ tags: string[] }` | `ContactOut` | 404 | — |
| POST | `/contact-steps/{id}/draft` | `{ instructions?: string \| null }` | `ContactStep` | 404, 409 spend_cap, 409 cap_daily_notes (connection notes only) | `L` (`outreach_note`), `F:regenerated` when a draft existed |
| POST | `/contact-steps/{id}/sent` | `{ sentText: string }` | `ContactDetail` | 404, 422 | `F:accepted` or `F:edited` (draft vs sent), `D:followup_timing` for the next step |
| POST | `/contact-steps/{id}/skip` | — | `ContactStep` | 404 | — |
| PATCH | `/contact-steps/{id}` | `{ dueAt: ISODate }` | `ContactStep` | 404 | `O:followup_timing` |
| POST | `/contacts/import/connections` | multipart `file` (Connections.csv ≤ 20 MB) | 202 `TaskOut` (`result` = `ConnectionsImportResult`) | 422, 503 | `E:bridge.linkedin_join`, `E:import.connections` |
| POST | `/contacts/import/csv/preview` | multipart `file` | `CsvPreview` | 422 | — |
| POST | `/contacts/import/csv/commit` | `CsvCommit` | `CsvCommitOut` | 404 (token), 422 | `E:import.csv` |
| POST | `/contacts/import/links` | `{ urls: string[]; campaignId?: number \| null }` | `LinksImportOut` | 422 | — |

```ts
// people.ts
export type ContactStatus =
  | "later" | "ready" | "note_sent" | "connected" | "replied" | "warm" | "referral_asked" | "referred";
export type ContactSource = "extension" | "csv" | "connections" | "pasted_link" | "manual" | "reply";
export interface ContactSummary {
  id: number; name: string; title: string; company: string; companyId: number | null;
  status: ContactStatus; inConnections: boolean; lastContactedAt: ISODate | null; tags: string[];
  wokeReason: string | null;
}
export interface ContactOut extends ContactSummary {
  linkedinUrl: string; email: string; notes: string; whyThem: string; source: ContactSource;
  connectedOn: LocalDay | null; seqCampaignId: number | null; seqJobId: number | null;
  createdAt: ISODate; updatedAt: ISODate;
}
export interface ContactList2 { contacts: ContactSummary[] }
export type AddTo = { type: "job"; id: number } | { type: "campaign"; id: number } | { type: "later" };
export type ContactWhen =
  | { type: "now" } | { type: "job_opens" } | { type: "date"; date: LocalDay } | { type: "ready" };
export interface ContactCreate {
  name: string; title?: string; company?: string; linkedinUrl?: string | null; email?: string | null;
  notes?: string; whyThem?: string; source: ContactSource; tags?: string[];
  addTo?: AddTo | null;                 // default later
  contactWhen?: ContactWhen | null;     // default now when addTo is a job, else ready
  role?: "hiring_manager" | "engineer" | "recruiter" | "alumni" | "other" | null;   // for addTo job
}
export interface ContactPatch2 {
  name?: string | null; title?: string | null; company?: string | null; linkedinUrl?: string | null;
  email?: string | null; notes?: string | null; whyThem?: string | null;
}
export type StepKind = "connection_note" | "question" | "stay_in_touch" | "referral_ask" | "nudge" | "reply";
export type StepStatus = "scheduled" | "drafted" | "sent" | "skipped" | "cancelled";
export interface ContactStep {
  id: number; contactId: number; jobId: number | null; campaignId: number | null;
  kind: StepKind; seqNo: number; dueAt: ISODate | null; status: StepStatus;
  draftText: string | null; draftLlmCallId: number | null; sentText: string | null; sentAt: ISODate | null;
  charLimit: number | null; charCount: number | null;
}
export interface ContactEvent { id: number; kind: string; detail: Record<string, unknown>; at: ISODate }
export interface TriggerOut {
  id: number; type: "date" | "job_opens" | "funded" | "ready"; params: Record<string, unknown>;
  status: "armed" | "fired" | "cancelled"; firedAt: ISODate | null; label: string;
}
export interface ContactDetail {
  contact: ContactOut;
  campaigns: { id: number; name: string }[];
  jobs: { id: number; title: string; company: string; role: string }[];
  steps: ContactStep[];
  nextStep: ContactStep | null;
  triggers: TriggerOut[];
  timeline: ContactEvent[];
}
export interface QueueRow {
  key: string;                        // "step:<id>" | "trigger:<id>" | "reply:<contactId>" | "job:<jobId>"
  contactId: number | null;
  name: string;                       // person, or a role ("Hiring manager") for job rows without a contact
  company: string;
  for: { type: "job" | "campaign"; id: number; label: string };
  due: string;                        // "Referral ask" | "Reply waiting" | "Connection note" | "Nudge" …
  dueAt: ISODate | null;
  lastContactedAt: ISODate | null;
  action: "find_and_draft" | "open";
  rank: number;
}
export interface PeopleQueue { rows: QueueRow[]; capToday: { used: number; cap: number } }
export interface ConnectionsImportResult { read: number; matched: number; warmPathsAdded: number; contacts: ContactSummary[] }
export interface CsvPreview {
  fileToken: string;                  // server keeps the upload 1 h under data/tmp/
  columns: string[]; sample: string[][];
  suggestedMapping: Partial<Record<"name" | "title" | "company" | "linkedinUrl" | "email" | "notes" | "tags", string>>;
}
export interface CsvCommit {
  fileToken: string;
  mapping: Partial<Record<"name" | "title" | "company" | "linkedinUrl" | "email" | "notes" | "tags", string>>;
  campaignId?: number | null; tags?: string[];
}
export interface CsvCommitOut { imported: number; duplicates: number; errors: { row: number; reason: string }[] }
export interface LinksImportOut { created: ContactSummary[]; invalid: string[]; duplicates: ContactSummary[] }
```

Status machine (`domain/contacts.py`, pure): `later → ready` (trigger fired or "mark ready"), `ready → note_sent` (step `connection_note` sent), `note_sent → connected` (user marks), `connected/note_sent → replied` (user marks or confirmed reply), `replied → warm` (user marks), any of `connected/replied/warm → referral_asked` (step `referral_ask` sent), `referral_asked → referred` (user marks). `in_connections` is a flag, not a status. Any other transition → 422.

Queue rank (`domain/contact_queue.py`, pure): referral ask where the person's company has an open job in progress (100) › reply waiting (`replied` and no step sent since) (80) › job-linked steps due (60) › campaign steps due (40) › nudges (20); ties by `dueAt` ascending. New connection notes beyond `caps.newNotesPerDay` (counted from today's `sent` steps of kind `connection_note`) still appear but with `action: "open"` and due "Tomorrow (daily cap)".

### 4.9 Reach (Phase C)

| Method | Path | Request | Response | Errors | Records |
|---|---|---|---|---|---|
| GET | `/jobs/{id}/reach` | — | `ReachOut` | 404 | — |
| POST | `/jobs/{id}/reach/people` | `ReachAdd` | `ReachOut` | 404, 409 duplicate | — |
| POST | `/jobs/{id}/reach/draft` | `{ contactId: number; kind?: StepKind \| null }` | `ContactStep` | 404, 409 spend_cap / cap_daily_notes | `L` (`outreach_note`) |

```ts
export interface ReachPerson {
  contactId: number; name: string; title: string; why: string;    // "In your connections" | "Saved person" | "Alumni" | "ex-Deloitte"
  warm: boolean; status: ContactStatus; step: ContactStep | null;
}
export interface RoleToFind { role: string; why: string; searchString: string; searchUrl: string }
export interface ReachOut {
  jobId: number;
  firstMove: { companyType: string; companyTypeLabel: string; move: string; frame: string };
  suggested: ReachPerson[];           // warm first (in_connections, saved, tagged alumni/ex-Deloitte), then others at the company
  rolesToFind: RoleToFind[];          // from rules/networking.json targetOrder
  charLimit: number;                  // 300 for connection notes
}
export type ReachAdd =
  | { contactId: number; role: "hiring_manager" | "engineer" | "recruiter" | "alumni" | "other" }
  | { contact: ContactCreate; role: "hiring_manager" | "engineer" | "recruiter" | "alumni" | "other" };
```

`searchUrl` = `https://www.linkedin.com/search/results/people/?keywords=<urlencoded searchString>` (opened in a new tab by the user; nothing is fetched). `searchString` examples: `"<Company>" "hiring manager" "<lane keyword>"`, `"<Company>" engineer "<team keyword>"`, `"<Company>" recruiter`.

Drafting rule (all outreach prompts): the user message gives only verified facts (lines from the Master Resume/lane files chosen by code) + the frame from `Outreach_Message_Frames.md`; the draft is rejected and retried once if `len(text) > charLimit` or any number in it is not in the supplied facts (`verify.numbers_preserved`); a second failure returns the draft with `charCount` over and a visible warning, never a silent truncation.

### 4.10 Campaigns and triggers (Phase C)

| Method | Path | Request | Response | Errors | Records |
|---|---|---|---|---|---|
| GET | `/campaigns` | — | `CampaignList` | — | — |
| POST | `/campaigns` | `CampaignIn` | 201 `Campaign` | 422 | — |
| GET | `/campaigns/{id}` | query `status?`, `tag?` | `CampaignDetail` | 404 | — |
| PATCH | `/campaigns/{id}` | `CampaignPatch` | `Campaign` | 404, 422 | — |
| POST | `/campaigns/{id}/members` | `{ contactIds: number[]; startSequence?: boolean }` | `CampaignDetail` | 404, 409 (contact already in an active sequence → listed in body `conflicts`) | — |
| DELETE | `/campaigns/{id}/members/{contactId}` | — | 204 | 404 | — |
| POST | `/contacts/{id}/triggers` | `TriggerIn` | `TriggerOut` | 404, 422 | — |
| DELETE | `/triggers/{id}` | — | 204 | 404 | — |
| POST | `/contacts/{id}/ready` | — | `ContactOut` | 404 | `D:trigger_fire` (type ready) |

```ts
// campaigns.ts
export interface SequenceStep {
  seqNo: number; kind: StepKind;
  offsetDays: number;                 // from the previous step's sent_at (step 0: from start)
  after: "start" | "sent" | "connected" | "job_opens";
  charLimit: number | null;
  ask: boolean;                       // false for D0 and D+2 (no ask)
  stopIfNoReply: boolean;
}
export interface Campaign {
  id: number; name: string; goal: string; sequence: SequenceStep[]; dailyCap: number | null;
  status: "active" | "paused" | "archived"; createdAt: ISODate; updatedAt: ISODate;
}
export interface CampaignSummary { id: number; name: string; goal: string; status: Campaign["status"]; members: number; due: number; warm: number }
export interface CampaignList { campaigns: CampaignSummary[] }
export interface CampaignIn { name: string; goal?: string; dailyCap?: number | null; sequence?: SequenceStep[] | null }
export interface CampaignPatch { name?: string | null; goal?: string | null; dailyCap?: number | null; sequence?: SequenceStep[] | null; status?: Campaign["status"] | null }
export interface CampaignMemberRow {
  contact: ContactSummary; whyThem: string; when: string; whenAt: ISODate | null;   // "D+2 question" | "Job opened: AI Engineer"
  source: ContactSource; inSequence: boolean;
}
export interface CampaignDetail { campaign: Campaign; members: CampaignMemberRow[]; tags: string[]; conflicts: ContactSummary[] }
export interface TriggerIn { type: "date" | "job_opens" | "funded" | "ready"; date?: LocalDay | null }
```

Default sequence (`rules/networking.json` → `defaultSequence`, CAM-5):

```json
"defaultSequence": [
  { "seqNo": 0, "kind": "connection_note", "offsetDays": 0,  "after": "start",     "charLimit": 300, "ask": false, "stopIfNoReply": false },
  { "seqNo": 1, "kind": "question",        "offsetDays": 2,  "after": "connected", "charLimit": null, "ask": false, "stopIfNoReply": false },
  { "seqNo": 2, "kind": "stay_in_touch",   "offsetDays": 30, "after": "sent",      "charLimit": null, "ask": false, "stopIfNoReply": false },
  { "seqNo": 3, "kind": "referral_ask",    "offsetDays": 0,  "after": "job_opens", "charLimit": null, "ask": true,  "stopIfNoReply": false },
  { "seqNo": 4, "kind": "nudge",           "offsetDays": 14, "after": "sent",      "charLimit": null, "ask": false, "stopIfNoReply": true }
]
```

Triggers (`domain/triggers.py`, pure): `date` fires when `today ≥ params.date`; `job_opens` fires when a new `scan_results` row or a new job has `company_id` = the contact's `company_id` (or the normalised company names match); `funded` fires when a `company_suggestions` row of kind `funded` for that company is created or added; `ready` fires on `POST /contacts/{id}/ready`. Firing: status `later → ready`, `woke_reason` = "Job opened: <title>" / "Raised <round>" / "Date reached" / "Marked ready", a `referral_ask` (job_opens) or `connection_note` step is created with `due_at = now`, a contact event `woken`, and `D:trigger_fire`.

### 4.11 Today (Phase D)

| Method | Path | Request | Response | Errors | Records |
|---|---|---|---|---|---|
| GET | `/today` | — | `TodayOut` | — | `D:today_rank` per item (deduped 24 h on inputs) |
| POST | `/today/items/{key}/opened` | — | 204 | — | `O:today_rank` when the opened item is not rank 1 (chosen = `"opened_before:<n>"`) |
| POST | `/prep-logs` | `{ minutes: number; note?: string; day?: LocalDay }` | 201 `{ id: number }` | 422 | — |
| POST | `/todo/{id}/done` | — | 204 | 404 | — |

```ts
// today.ts
export type TodayTag =
  | "INTERVIEW" | "INVITE" | "REPLY" | "LATER_NOW" | "APPLY" | "SCAN" | "CAMPAIGN" | "FOLLOW_UP" | "DECIDE" | "NEEDS_ACTION";
export interface TodayItem {
  key: string;                       // "interview:<roundId>" | "invite:<replyId>" | "reply:<contactId>" | "later:<triggerId>"
                                     // | "apply:<jobId>" | "scan:<runId>" | "campaign:<campaignId>" | "followup:<followupId>"
                                     // | "decide:<jobId>" | "todo:<todoId>"
  tag: TodayTag;
  title: string;
  context: string;
  minutes: number;
  action: { label: string; href: string };   // href is a web route, e.g. "/app/jobs/12/prepare"
  rank: number;                      // 1 = top
  score: number;
  subject: SubjectRef;
}
export interface TargetRow {
  key: "applications" | "messages" | "referralAsks" | "newPeople" | "prepHours";
  label: string; done: number; target: number;
}
export interface TodayOut {
  dayNumber: number;                 // days since the first job was captured, +1
  items: TodayItem[];
  totalMinutes: number;
  targets: { weekStart: LocalDay; rows: TargetRow[] };
  insight: string | null;
  nextScanAt: ISODate | null;
}
```

`rules/today.json` (new, loaded by `rules.py` as `TodayRules`):

```json
{
  "typeWeight": { "INTERVIEW": 100, "INVITE": 95, "NEEDS_ACTION": 90, "REPLY": 85, "LATER_NOW": 80, "APPLY": 70,
                  "SCAN": 60, "CAMPAIGN": 50, "FOLLOW_UP": 40, "DECIDE": 30 },
  "minutes": { "INTERVIEW": 5, "INVITE": 3, "NEEDS_ACTION": 10, "REPLY": 5, "LATER_NOW": 5, "APPLY": 20,
               "SCAN": 10, "CAMPAIGN": 3, "FOLLOW_UP": 5, "DECIDE": 3 },
  "boosts": { "freshUnder24h": 15, "freshUnder48h": 8, "tierA": 10, "warm": 8, "dueOverdueDay": 2, "dueOverdueMax": 10 },
  "windows": { "interviewHours": 48, "applyMaxPostedHours": 72, "followupAfterDays": 7 }
}
```

`score = typeWeight[tag] + Σ applicable boosts`; rank by score desc, then due time asc, then key. Campaign items are one row per campaign ("N connection notes due"). Weekly target counts: applications = stage events into `applied` this week (excluding `twin_import`); messages = `contact_steps` + `followups` sent this week; referral asks = steps of kind `referral_ask` sent; new people = contacts created this week; prep hours = Σ `prep_logs.minutes`/60 this week, one decimal. `insight`: at most one sentence from INS-2 when both compared groups have ≥ `insights.minGroupSize` applications (Phase F fills; null before).

### 4.12 Follow-ups, replies, to-dos (Phase D)

| Method | Path | Request | Response | Errors | Records |
|---|---|---|---|---|---|
| GET | `/jobs/{id}/followups` | — | `FollowupList` | 404 | — |
| POST | `/followups/{id}/draft` | `{ instructions?: string \| null }` | `FollowupOut` | 404, 409 spend_cap | `L` (`followup_email`) |
| POST | `/followups/{id}/sent` | `{ sentText: string }` | `FollowupOut` | 404 | `F:accepted`/`F:edited` |
| POST | `/followups/{id}/stop` | `{ reason: string }` | `FollowupOut` | 404 | `O:followup_timing` (chosen "stopped") |
| PATCH | `/followups/{id}` | `{ dueAt: ISODate }` | `FollowupOut` | 404 | `O:followup_timing` (chosen "moved:<days>") |
| POST | `/replies/classify` | `ReplyIn` | `ReplyOut` | 409 duplicate (same raw text → existing reply returned in body `reply`) | `D:reply_match`, `D:reply_class` |
| POST | `/replies/{id}/confirm` | `ReplyConfirm` | `ReplyConfirmOut` | 404, 409 stale, 422 | `O:reply_match` (if job changed), `O:reply_class` (if changes deselected), `F:outcome` |
| POST | `/replies/{id}/discard` | — | 204 | 404 | — |

```ts
// replies.ts
export interface FollowupOut {
  id: number; jobId: number; n: 1 | 2; dueAt: ISODate;
  status: "scheduled" | "drafted" | "sent" | "stopped";
  toContactId: number | null; draftText: string | null; llmCallId: number | null;
  sentText: string | null; sentAt: ISODate | null; stoppedReason: string | null;
}
export interface FollowupList { followups: FollowupOut[] }
export type ReplyClass =
  | "interview" | "responded" | "needs_action" | "rejected" | "offer" | "auto_confirmation" | "noise";
export interface IcsOut { start: ISODate | null; end: ISODate | null; tz: string | null; link: string | null; title: string | null }
export interface SuggestedChange {
  key: string;                         // "move" | "create_process" | "todo" | "stop_followups" | "mark_applied" | "timeline" | "offer"
  text: string;                        // "Move to Rejected (after screen) and stop follow-ups"
  params: Record<string, unknown>;
  defaultOn: boolean;
}
export interface ReplyIn { text: string; icsText?: string | null }   // text ≤ 100 KB
export interface ReplyOut {
  id: number;
  matched: { jobId: number; title: string; company: string; applied: boolean } | null;
  candidates: JobSummary[];            // when matched is null: open jobs at plausible companies, max 10
  class: ReplyClass;
  decidingPhrase: string | null;       // "because it says …"
  suggested: SuggestedChange[];
  contact: { name: string; title: string; email: string; company: string } | null;
  ics: IcsOut | null;
}
export interface ReplyConfirm { jobId: number; apply: string[]; saveContact: boolean }
export interface ReplyConfirmOut {
  landed: "interviews" | "today" | "applied";
  jobId: number; processId: number | null; todoId: number | null; contactId: number | null;
  toast: string;                       // "Moved to Screen. Round 1 added for Tue 10:00."
}
```

Follow-up seeding (`domain/followups.py`, pure port of `followup-cadence.mjs`/`followup-seed.mjs` rules): on any transition into `applied` (manual move, `POST /jobs/{id}/submitted`, import status Applied with a known date) create `n=1` due `applied_at + followup.firstAfterDays` and `n=2` due `applied_at + followup.secondAfterDays`, returning `Decision(kind="followup_timing")`. Any transition into `screening|interview|offer|rejected`, a confirmed reply of class `rejected|interview|offer|responded`, or a closed outcome stops open follow-ups (`stopped_reason` = the cause).

Reply classification (`domain/replies.py`, pure port of `reply-matcher.mjs`, `invite-match.mjs`, `contact-extract.mjs`, `ics-interview.mjs`, `paste-reply.mjs`; **no model call**): match by sender domain ↔ company domain/normalised name, then subject/body company and role tokens against open applied jobs; classify by ordered phrase rules ported from `reply-matcher.mjs`; `decidingPhrase` = the matched phrase in context (≤ 120 chars). Ported test fixtures from `vendor/career-ops-tests/` must pass.

### 4.13 Decide: tier and base resume (Phase E)

| Method | Path | Request | Response | Errors | Records |
|---|---|---|---|---|---|
| GET | `/jobs/{id}/tier-suggestion` | — | `TierSuggestion` | 404, 422 (not screened yet) | `D:tier_suggest` |
| POST | `/jobs/{id}/tier` | `TierBody` | `JobOut` | 404, 409 stale, 422 | `O:tier_suggest`; tier A → job to `awaiting_generation` |
| POST | `/jobs/{id}/skip` | `{ reason: string }` | `JobOut` | 404, 422 | `O:tier_suggest` (chosen "skip"), `O:routing` |
| GET | `/jobs/{id}/base-resume` | — | the PDF (`application/pdf`) | 404 | — |

```ts
// decide.ts
export interface BaseResumeOption { path: string; label: string; lane: string | null; preselected: boolean }
export interface TierSuggestion {
  suggested: "A" | "B";
  reason: string;                      // "Fit 72–80, posted 20 h ago, no contact there."
  ruleText: string;                    // "Fit 70+ and posted under 72 h, or you know someone there"
  ruleMode: "fit70_fresh72_or_warm" | "always_ask";
  decisionId: number;
  baseResumes: BaseResumeOption[];     // PDFs in Twin General_Resume/, preselected per tier.baseResumeByLane
  estimateTailorUsd: number;
}
export interface TierBody { tier: "A" | "B"; baseResumePath?: string | null }   // required when tier = B
```

Rule (`domain/routing.py suggest_tier`, pure): with `tier.rule = fit70_fresh72_or_warm`: A when (`fit_total ≥ tier.fitMin` and posted within `tier.freshHours`) or warm count > 0; else B. With `always_ask`: `suggested` = A when `fit_total ≥ tier.fitMin`, else B, and the UI gives both buttons equal weight. `JobSummary.tier` is set by `POST /tier`.

### 4.14 Answers and cover letter (Phase E)

| Method | Path | Request | Response | Errors | Records |
|---|---|---|---|---|---|
| GET | `/jobs/{id}/questions` | — | `QuestionList` | 404 | — |
| POST | `/jobs/{id}/questions` | `{ questions: { text: string; wordLimit?: number \| null }[] }` | `QuestionList` | 404, 422 | — |
| POST | `/questions/{id}/draft` | — | `JobQuestion` | 404, 409 spend_cap | `L` (`answer`), or bank reuse at $0 |
| POST | `/questions/{id}/change` | `{ request: string }` | `JobQuestion` | 404, 409 spend_cap, 422 (new unverified fact → body `contestHint: true`) | `L` (`answer`), `F:change_requested` |
| POST | `/questions/{id}/approve` | `{ text: string; tags: string[] }` | `JobQuestion` | 404 | `F:accepted`/`F:edited`; bank upsert; `E:twin.write` (Answer_Bank.md) |
| DELETE | `/questions/{id}` | — | 204 | 404 | — |
| GET | `/answers` | query `tag?`, `q?` | `AnswerList` | — | — |
| PATCH | `/answers/{id}` | `{ answer?: string; tags?: string[] }` | `AnswerRow` | 404 | — |
| DELETE | `/answers/{id}` | — | 204 | 404 | — |
| GET | `/jobs/{id}/cover-letter` | — | `CoverLetterOut \| null` (200 with `null`) | 404 | — |
| POST | `/jobs/{id}/cover-letter` | `{ instructions?: string \| null }` | `CoverLetterOut` | 404, 409 spend_cap, 422 (truth check failed twice) | `L` (`cover_letter`) |

```ts
// answers.ts
export interface JobQuestion {
  id: number; jobId: number; position: number; question: string; wordLimit: number | null;
  answerText: string | null; wordCount: number | null; answerBankId: number | null; llmCallId: number | null;
  status: "new" | "drafted" | "approved"; reusedFromBank: boolean; traced: boolean; updatedAt: ISODate;
}
export interface QuestionList { questions: JobQuestion[] }
export interface AnswerRow { id: number; question: string; tags: string[]; answer: string; wordLimit: number | null; usedCount: number; approvedAt: ISODate }
export interface AnswerList { answers: AnswerRow[] }
export interface CoverLetterOut { id: number; version: number; text: string; wordCount: number; llmCallId: number | null; traced: boolean; createdAt: ISODate }
```

Truth rule for answers and cover letters: every sentence with a claim must contain a quote that `verify_quote` finds in the supplied fact files, and `numbers_preserved` must be empty; on failure retry once with the problems listed; a second failure → 422 with the problems. Cover letter ≤ 250 words, enforced in code. Bank reuse: `question_norm` exact match (lower-case, punctuation stripped) with a bank row → copy the answer at $0 (`reusedFromBank: true`).

### 4.15 Apply in the extension (Phase E)

| Method | Path | Request | Response | Errors | Records |
|---|---|---|---|---|---|
| GET | `/jobs/{id}/apply/profile` | — | `ApplyProfile` | 404, 409 truth_blocked (tier A resume not cleared) | — |
| POST | `/jobs/{id}/apply/fills` | `{ ats: string; url: string }` | `ApplyFillOut` | 404 | `E:api.apply_fill_started` |
| PATCH | `/apply-fills/{id}` | `ApplyFillPatch` | `ApplyFillOut` | 404 | `E:api.apply_fill_<status>` on terminal status |
| GET | `/jobs/{id}/apply/fills/latest` | — | `ApplyFillOut \| null` | 404 | — |
| POST | `/jobs/{id}/submitted` | `{ note?: string \| null }` | `JobOut` | 404, 422 | move to `applied`, follow-ups seeded (`D:followup_timing`), `F:outcome` (`applied`) |

```ts
// apply.ts
export interface ApplyProfile {
  jobId: number;
  person: { firstName: string; lastName: string; email: string; phone: string; location: string;
            linkedin: string; github: string; portfolio: string };
  workAuthorization: { needsSponsorshipNow: boolean; needsSponsorshipLater: boolean; notes: string };
  knockouts: { yearsOfExperience: number | null; highestDegree: string | null };
  resume: { fileName: string; downloadPath: string };   // "/jobs/12/artifacts/pdf" or "/jobs/12/base-resume"
  answers: { question: string; answer: string }[];       // approved job_questions
  neverFill: string[];                                    // label patterns left to the user (demographics, EEO, disability, veteran, gender, race)
}
export type FillFieldStatus = "filled" | "needs_you" | "skipped";
export interface FillField { label: string; kind: "text" | "select" | "file" | "checkbox" | "radio" | "textarea"; status: FillFieldStatus; source: string | null }
export interface ApplyFillOut {
  id: number; jobId: number; ats: string; url: string;
  knockout: { passed: boolean; problems: string[] };
  fields: FillField[]; status: "running" | "done" | "failed" | "blocked"; error: string | null;
  startedAt: ISODate; finishedAt: ISODate | null;
}
export interface ApplyFillPatch { fields?: FillField[]; knockout?: ApplyFillOut["knockout"]; status?: ApplyFillOut["status"]; error?: string | null }
```

`profile/settings.json` gains (template updated; values are Priya's, never committed):

```json
"contact": { "firstName": "", "lastName": "", "email": "", "phone": "", "location": "",
             "linkedin": "", "github": "", "portfolio": "" },
"yearsOfExperience": null,
"highestDegree": null
```

### 4.16 Interviews (Phase F)

| Method | Path | Request | Response | Errors | Records |
|---|---|---|---|---|---|
| GET | `/interviews` | — | `InterviewsOut` | — | — |
| POST | `/interviews` | `{ jobId: number }` | 201 `ProcessDetail` | 404, 409 duplicate | — |
| PATCH | `/interviews/{id}` | `{ stage?: ProcessStage; status?: "active"\|"ended"; outcome?: string \| null }` | `ProcessDetail` | 404 | `F:outcome` on stage/outcome change |
| POST | `/interviews/{id}/rounds` | `RoundIn` | `ProcessDetail` | 404, 422 | — |
| PATCH | `/rounds/{id}` | `RoundIn` (partial) | `ProcessDetail` | 404 | — |
| DELETE | `/rounds/{id}` | — | 204 | 404 | — |
| POST | `/rounds/{id}/record` | `RoundRecord` | `ProcessDetail` | 404, 422 | `E:twin.write` (Interview_Records.md) |

```ts
// interviews.ts
export type ProcessStage = "applied" | "recruiter_screen" | "technical" | "onsite" | "offer";
export type RoundStage = "recruiter_screen" | "online_assessment" | "take_home" | "technical" | "hiring_manager" | "onsite" | "other";
export interface RoundOut {
  id: number; seq: number; stage: RoundStage; scheduledAt: ISODate | null; tz: string | null;
  format: string; linkOrPlace: string; interviewers: string; status: "to_schedule" | "scheduled" | "recorded";
  asked: string | null; insights: string | null; felt: "well" | "mixed" | "badly" | null; nextStep: string | null;
  recordedAt: ISODate | null;
}
export interface ProcessDetail {
  id: number; jobId: number; company: string; title: string; stage: ProcessStage;
  status: "active" | "ended"; outcome: string | null; rounds: RoundOut[]; createdAt: ISODate;
}
export interface ProcessSummary { id: number; company: string; title: string; stagesReached: ProcessStage[]; outcome: string | null }
export interface PatternRow { text: string; count: number }
export interface InterviewsOut { active: ProcessDetail[]; past: ProcessSummary[]; patterns: { recurringQuestions: PatternRow[]; roughSpots: PatternRow[] } }
export interface RoundIn { stage: RoundStage; scheduledAt?: ISODate | null; tz?: string | null; format?: string; linkOrPlace?: string; interviewers?: string }
export interface RoundRecord { asked: string; insights: string; felt: "well" | "mixed" | "badly"; nextStep: string }
```

`nextStep` containing (case-insensitive, whole word) `technical|coding|onsite|on-site|final|hiring manager|take-home|take home|assessment` adds a `to_schedule` round with the mapped stage. Patterns: questions split on newlines/`?`, normalised, counted across recorded rounds (count ≥ 2 shown); rough spots = rounds with `felt` ≠ `well`, their `asked` lines counted the same way.

### 4.17 Insights (Phase F; funnel UI moves in Phase A)

| Method | Path | Request | Response | Errors | Records |
|---|---|---|---|---|---|
| GET | `/funnel` | existing | existing (`FunnelColumn` gains `offer`) | existing | — |
| GET | `/insights` | query `from?`, `to?` (`LocalDay`, default last 30 days) | `InsightsOut` | 422 | — |

```ts
// insights.ts
export interface RateRow { key: string; label: string; applied: number; screens: number; rate: number | null }  // rate null when applied < insights.minGroupSize
export interface InsightsOut {
  range: { from: LocalDay; to: LocalDay };
  funnel: { applied: number; screen: number; interview: number; offer: number; accepted: number; declined: number; reading: string };
  byAccess: RateRow[];         // cold | contact_replied | referred
  byLane: RateRow[];
  bySource: RateRow[];         // company_board | linkedin_alert | hn | builtin | extension | manual
  byTier: RateRow[];           // A | B
  byDaysToApply: RateRow[];    // "0-2" | "3-7" | "8+"
  rejectionsByStage: { noScreen: number; afterScreen: number; afterInterview: number };
  patterns: { skipBlockers: PatternRow[]; noScreenCommon: PatternRow[]; roughSpots: PatternRow[] };
  calibration: { bands: RateRow[]; sentence: string };   // capability bands "<55" | "55-69" | "70-84" | "85+"
  minGroupSize: number;
}
```

Counting rules (port of `funnel-stages.mjs` cumulative rule): a job that reached Interview also counts as reaching Screen; `twin_import` jobs with `import_status` set are excluded; access = `referred` if any linked contact is `referred`, `contact_replied` if any is `replied|warm|referral_asked`, else `cold` (as of the applied date).

### 4.18 Memory (Phase F; `twin_write` lands in Phase A)

| Method | Path | Request | Response | Errors | Records |
|---|---|---|---|---|---|
| GET | `/memory/sync` | — | `MemorySync` | 503 | — |
| GET | `/memory/files` | — | `MemoryFiles` | 503 | — |
| GET | `/memory/file` | query `path` (Twin-relative) | `MemoryFile` | 404, 422 (outside the allowlist) | — |
| PUT | `/memory/file` | `{ path: string; text: string; baseSha: string }` | `{ sha: string; change: TwinChangeOut }` | 409 stale, 422 | `E:twin.write` |
| GET | `/memory/history` | query `path`, `limit?: 20` | `MemoryHistory` | 404 | — |
| GET | `/memory/recent` | query `limit?: 20` | `{ changes: TwinChangeOut[] }` | — | — |
| POST | `/memory/drift/review` | `{ path: string }` | `DriftProposal` | 404 | — |

```ts
// memory.ts
export interface DriftRow { path: string; line: string; masterLine: string; problem: string }   // "number differs: 40% vs 45%"
export interface MemorySync { inSync: boolean; lastReadAt: ISODate | null; fileCount: number; drift: DriftRow[] }
export interface MemoryFileRef { path: string; name: string; purpose: string; usedBy: string[] }
export interface MemoryFiles { groups: { key: "facts" | "lanes" | "rules" | "proof" | "networking" | "app"; label: string; files: MemoryFileRef[] }[] }
export interface MemoryFile extends MemoryFileRef { text: string; sha: string; highlights: { startLine: number; endLine: number; changeId: number }[] }
export interface MemoryHistory { changes: TwinChangeOut[]; commits: { sha: string; at: ISODate; message: string; author: string }[] }
export interface DriftProposal { path: string; before: string; after: string; changes: DriftRow[] }   // applying it = PUT /memory/file
```

### 4.19 Developer view and eval (Phase F)

All return `403 dev_disabled` unless `dev.enabled = "true"`.

| Method | Path | Request | Response |
|---|---|---|---|
| GET | `/dev/calls` | query `promptId?`, `promptVersion?`, `model?`, `status?`, `group?`, `subjectType?`, `subjectId?`, `before?: id`, `limit?: ≤200 (50)` | `DevCalls` |
| GET | `/dev/calls/{id}` | — | `DevCallDetail` |
| GET | `/dev/prompts` | query `promptId` | `PromptCompare` |
| GET | `/dev/overrides` | query `days?: 90` | `OverridesOut` |
| GET | `/dev/errors` | query `days?: 7` | `ErrorsOut` |
| GET | `/dev/export` | query `kind: "calls"\|"decisions"\|"feedback"\|"events"`, `format: "jsonl"\|"csv"`, `from?`, `to?` | file download (`content-disposition: attachment`) |
| POST | `/dev/calls/{id}/golden` | `{ note?: string; approvedOutput?: unknown }` | `EvalCaseOut` |

```ts
// dev.ts
export interface DevCallRow {
  id: number; at: ISODate; group: string | null; promptId: string; promptVersion: string; model: string; effort: string | null;
  inputTokens: number; outputTokens: number; cachedTokens: number; costUsd: number; latencyMs: number | null;
  status: "ok" | "error" | "refused" | "schema_error" | "cap_blocked"; retries: number; subject: SubjectRef; runUid: string | null;
  whatYouDid: string | null;   // summary of feedback: "Accepted" | "Edited 2 lines" | "1 line had no source" | "Copied as-is"
}
export interface DevCalls { calls: DevCallRow[]; nextBefore: number | null }
export interface FeedbackRow { id: number; kind: string; detail: Record<string, unknown>; editDistance: number | null; diff: string | null; at: ISODate }
export interface DevCallDetail { call: DevCallRow; prompt: { system: string; user: string } | null; response: unknown | null; error: string | null; twinHashes: Record<string, string> | null; feedback: FeedbackRow[]; payloadPurged: boolean }
export interface PromptVersionStats {
  version: string; hash: string; calls: number; usedAsIsPct: number | null; editRatePct: number | null;
  meanEditDistance: number | null; truthFailPct: number | null; meanCostUsd: number; p50LatencyMs: number | null; firstUsedAt: ISODate;
}
export interface PromptCompare { promptId: string; versions: PromptVersionStats[] }
export interface OverrideGroup { kind: string; ruleRef: string; suggested: string; chosen: string; count: number; examples: SubjectRef[]; hint: string | null }
export interface OverridesOut { groups: OverrideGroup[] }
export interface ErrorRow { at: ISODate; source: string; kind: string; message: string; count: number }
export interface ErrorsOut { errors: ErrorRow[] }
export interface EvalCaseOut { caseId: string; promptId: string; promptVersion: string; path: string }
```

`hint` (OverrideGroup) is code-generated, never a model call: when ≥ 3 overrides share a value of an input field not used by the rule (e.g. `companyTier = "A"`), hint = `"You chose <chosen> when <suggested> was suggested <n>×, all with <field> = <value>. Consider adding <field> to the rule."`.

### 4.20 Bridge contracts (Phase B)

#### 4.20.1 Python interface (`bridge/`)

```python
class BridgeUnavailable(Exception):
    """Node or career-ops is not installed; message is a plain sentence. API → 503 dependency_missing."""


@dataclass(frozen=True)
class ScanReceipt:
    version: str            # must equal "careerops.scan.receipt@1"
    date: str
    scanned: int
    skipped: int
    found: int
    filtered: int
    duplicates: int
    added: int
    added_urls: list[str]
    errors: list[dict[str, str]]     # [{"company": …, "error": …}]
    unverified_zero: Any
    dry_run: bool


@dataclass(frozen=True)
class ScanHistoryRow:          # fields in career-ops' declared order (lib/scan-history-columns.mjs)
    url: str
    first_seen: str
    portal: str
    title: str
    company: str
    status: str
    location: str
    fingerprint: str
    posted_at: str
    trust_score: str
    trust_flags: str
    normalized_company: str
    requisition_id: str
    language: str
    listing_key: str


def run_scan(paths: RootPaths, *, since_days: int, verify: bool, company: str | None = None) -> tuple[BridgeResult, ScanReceipt | None]
def read_scan_history(paths: RootPaths, *, from_line: int = 0) -> tuple[list[ScanHistoryRow], int]   # rows, next line offset
def read_portal_health(paths: RootPaths) -> list[PortalHealthRow]      # (timestamp, company, status)
def fetch_jd(paths: RootPaths, url: str) -> str | None                  # None on exit 1 (a miss)
def discover_ats(paths: RootPaths, names: list[str]) -> DiscoverAtsResult
def discover_new_companies(paths: RootPaths) -> list[dict[str, Any]]
def company_funded(paths: RootPaths) -> list[dict[str, Any]]
def linkedin_join(paths: RootPaths, csv_path: Path) -> LinkedinJoinResult
def linkedin_import(paths: RootPaths, alert_text: str) -> LinkedinImportResult
def check_liveness(paths: RootPaths, urls: list[str]) -> list[LivenessLine]   # always --no-record
```

The ingestion cursor for `scan-history.tsv` is a settings key `bridge.scanHistoryOffset` (line count already ingested), written in the same transaction as the inserted `scan_results`.

#### 4.20.2 Script registry (`bridge/scripts.py`)

| Key | Script | Arguments built | stdin | Timeout | Parsed output |
|---|---|---|---|---|---|
| `scan` | `scan.mjs` | `--since <scan.sinceDays>` + `--verify` (when `scan.verify`) + `--json` + `--quiet` [+ `--company <name>`] | — | 900 s | one-line `ScanReceipt` JSON on stdout; exit 0/2 parse; exit 1 → failure |
| `fetch_jd` | `fetch-jd.mjs` | `<url>` | — | 30 s | stdout text (header + JD); exit 1 → `None` |
| `discover_ats` | `discover-ats.mjs` | `--in tmp/companies-<uuid>.yml` (JSON-as-YAML `{"companies":[{"name":…}]}`) | — | 300 s | pretty JSON `{metadata, resolved[], unresolved[], blacklisted[], pendingEntries?}` |
| `discover_new` | `discover-new-companies.mjs` | `--since 30 --limit 40` | — | 120 s | YAML on stdout → parsed by a minimal list parser or `--out tmp/new-<uuid>.yml` then read (B1 decides by fixture; output captured as a fixture) |
| `company_funded` | `company-funded.mjs` | `--json --limit 40` | — | 300 s | pretty JSON result (shape captured as a fixture in B1) |
| `linkedin_join` | `linkedin-join.mjs` | `--csv imports/Connections-<sha12>.csv --portals-only` | — | 120 s | pretty JSON `{targets[], totals{connections, connectionsConsidered, targets, matchedCompanies, matchedConnections}, quality, filters}` |
| `linkedin_import` | `linkedin-import.mjs` | `--json` | alert text | 60 s | one-line JSON `{added, already, found, message, error?, historyError?}`; new rows then read from `scan-history.tsv` |
| `liveness` | `check-liveness.mjs` | `--no-record --file tmp/urls-<uuid>.txt` | — | 600 s | text lines parsed with `^\S*\s*(active\|expired\|uncertain)\s+(\(api\)\s+)?(\S+)` + the following indented reason line |
| `validate` | `validate-portals.mjs` | `--file portals.yml` (tests only) | — | 60 s | exit code |

Any script not in this table cannot be run (`KeyError` → programming error).

#### 4.20.3 Files the bridge writes

`portals.yml` (JSON text with a comment header; valid YAML):

```yaml
# Generated by career-OS from the companies table and Settings › Scan. Do not edit: changes are overwritten.
{
  "title_filter": {
    "positive": ["AI Engineer", "Machine Learning Engineer", "Software Engineer", "Research Engineer", "…lane titles or scan.titlesInclude"],
    "negative": ["Senior", "Sr", "Staff", "Principal", "Lead", "Manager", "Director"]
  },
  "location_filter": { "…": "keys exactly as templates/portals.example.yml documents them; B1 copies the commented example and fills scan.locations" },
  "experience_filter": { "action": "label" },
  "tracked_companies": [
    { "name": "Anthropic", "careers_url": "https://job-boards.greenhouse.io/anthropic",
      "api": "https://boards-api.greenhouse.io/v1/boards/anthropic/jobs", "enabled": true },
    { "name": "Acme", "careers_url": "https://jobs.lever.co/acme", "provider": "lever", "enabled": true }
  ]
}
```

- Only companies with `enabled = 1` and a non-empty `careers_url` are written. `api` only when `companies.api_url` is set; `provider` only when `companies.provider` is set. `scan_method: websearch` entries are never written.
- `experience_filter.action` = `drop` when `scan.aboveBand = hide`.
- Exact `location_filter` keys are copied from `templates/portals.example.yml` (lines 196–230 at `35b7c53`) by WP B1 and fixed in a golden test `tests/bridge/test_writers.py::test_portals_golden`.

`config/profile.yml` (JSON-as-YAML):

```yaml
# Generated by career-OS. Do not edit.
{ "candidate": { "full_name": "<profile contact name>", "location": "<first target metro>", "years_of_experience": <scan.yearsOfExperience or omitted> },
  "target_roles": { "primary": ["<lane labels in rules/lanes.json order>"] },
  "location": { "country": "United States" } }
```

`data/applications.md` (career-ops legacy tracker layout, read-only export for `linkedin-join` and `linkedin-import`):

```markdown
# Applications

| # | Date | Company | Role | Score | Status | PDF | Report | Notes |
|---|---|---|---|---|---|---|---|---|
| 1 | 2026-11-03 | Verizon | Engineer Full Stack | 92 | Applied | — | — | career-OS job 12 |
```

Status mapping: `queue|to_apply` → `Evaluated`; `applied` → `Applied`; `screening|interview` → `Interview`; `offer` → `Offer`; `rejected` → `Rejected`; `removed` → `Discarded`. Rows are numbered by `jobs.id` order.

#### 4.20.4 Files the bridge reads

| File | Format | Reader rule |
|---|---|---|
| stdout of `scan.mjs --json` | exactly one JSON line | `json.loads(stdout.strip().splitlines()[-1])`; reject `version != "careerops.scan.receipt@1"` → scan run `failed` with "career-ops receipt version changed" |
| `data/scan-history.tsv` | TSV, positional, header optional and possibly shorter, cells formula-escaped | skip line 0 only if it starts with `url\t`; split on `\t`; map by the declared 15-column order; missing trailing cells = `""`; un-escape each cell: if it starts with `'` and the rest matches `^'*[=+\-@]`, drop one leading `'` |
| `data/portal-health.tsv` | TSV `timestamp\tcompany\tstatus` with header | latest row per company wins |
| `data/pipeline.md` | Markdown; `## Pending` section of `- [ ] <url> \| <company> \| <title>` items | used only to cross-check `added_urls`; not a source of rows |
| `data/scan-runs.tsv` | career-ops run ledger | read for diagnostics only (shown in Developer › Errors) |

Status values carried into `scan_results.co_status`: `added` → triage normally; every `skipped_*` → `triage_group = "filtered"`.

### 4.21 Extension messages (Phases C and E)

```ts
// extension/src/messages.ts additions
export type PopupTab = "job" | "person";
export interface PageDetect { type: "detect" }                                   // popup → content script
export type DetectReply =
  | { kind: "job"; ats: string; draft: JobDraft }
  | { kind: "person"; person: { name: string; title: string; company: string; linkedinUrl: string } }
  | { kind: "none" };
export interface ApplyStart { type: "apply_start"; jobId: number; fillId: number; profile: ApplyProfile }  // background → apply content script
export interface ApplyProgress { type: "apply_progress"; fillId: number; fields: FillField[]; knockout: ApplyFillOut["knockout"]; status: ApplyFillOut["status"]; error: string | null }  // content → background → PATCH /apply-fills/{id}
```

`linkedin-profile.ts` reads only: `h1` text (name), the headline element under it (title), the first current-position company in the visible Experience section, and `location.href` normalised by the port of `lib/linkedin-url.mjs`. It never scrolls, clicks or fetches.

### 4.22 Instrumentation matrix (summary)

| Signal | Where it is recorded | Phase |
|---|---|---|
| Every model call | `Llm._invoke` | A |
| `prompt_versions` | `Llm._invoke` | A |
| `F:truth_fail`, `F:resume_score` | `worker/generate.py` finalize, `worker/resume_edit.py` | A |
| `F:edited` (resume) | `PUT /jobs/{id}/resume`, line remove/replace | A |
| `F:regenerated` | `POST /jobs/{id}/regenerate`, re-draft endpoints | A, C, D, E |
| `F:gap_contested` | contests endpoints | A |
| `F:outcome` | moves, offer, import status, reply confirm, contact status, interview stage | A, C, D, F |
| `F:copied` | `POST /signals/copy` | A (used C–E) |
| `F:accepted` / `F:edited` (messages, answers) | `…/sent`, `/questions/{id}/approve` | C, D, E |
| `F:change_requested` | `/questions/{id}/change` | E |
| `D:triage` / `O:triage` | scan ingest, alert import / skip, restore, evaluate | B |
| `D:tier_suggest` / `O:tier_suggest` | tier-suggestion / tier, skip | E |
| `D:routing` | `worker/screen.py` after routing | A |
| `D:followup_timing` / `O:followup_timing` | follow-up seeding, step scheduling / PATCH due, stop | C, D |
| `D:trigger_fire` | `domain/triggers.py` callers | C |
| `D:contact_queue_rank` | `GET /people/queue` | C |
| `D:today_rank` / `O:today_rank` | `GET /today` / `…/opened` | D |
| `D:reply_match`, `D:reply_class` / overrides | `/replies/classify` / `/replies/{id}/confirm` | D |
| `E:worker.*` | screening and generation runs (start, ok, failed, paused) | A |
| `E:scan.*`, `E:bridge.*`, `E:board_health.*` | tasks lane, bridge runner | B |
| `E:twin.write` | `twin_write.write` callers | A |
| `E:housekeeping.*` | retention purge, liveness | A, B |
| `E:import.*` | past applications import, Connections, CSV | A, C |

---

## Appendix P: planning decisions

| ID | Date | Decision | Source |
|---|---|---|---|
| PL-D1 | 2026-11-05 | Fast-forward local `main` to `origin/main`, then commit the v2 docs (brief, UI spec, demo, roadmap) to `main` in one docs commit before any worktree. `_to_delete/` stays untracked. | Section 1 Q1 |
| PL-D2 | 2026-11-05 | Stay provider-neutral; keep live values (OpenAI models, $40 cap); brief defaults (Anthropic Haiku/Opus, $15) only on a fresh install. | Section 1 Q2 |
| PL-D3 | 2026-11-05 | Import past applications in Phase A. | Section 1 Q3 |
| PL-D4 | 2026-11-05 | Laptop only for now; responsive layout verified at 400 px; phone access later via Tailscale Serve. | Section 2 Q1 |
| PL-D5 | 2026-11-05 | The app commits each Twin write-back to Twin's git (`twin(app): …`), skipping files with local uncommitted edits. | Section 2 Q2 |
| PL-D6 | 2026-11-05 | career-ops vendored as a pruned committed copy (~11 MB) with a manifest test; tests fetched on demand. | Section 2 Q3 |
| PL-D7 | 2026-11-05 | Past applications imported with `import_status='unknown'`, excluded from Insights until set; a fast "Set status" list in Jobs › Applied. | Section 3 Q1 |
| PL-D8 | 2026-11-05 | Offer is a column plus `offer_outcome`; accepting also sets `closed_outcome='accepted'`. | Section 3 Q2 |
| PL-D9 | 2026-11-05 | Full prompts and responses stored as gzip files under `data/traces/`, path in `llm_calls`. | Section 3 Q3 |
| PL-D11 | 2026-11-05 | Discover → Evaluate fetches the JD by running career-ops `fetch-jd.mjs` from the service; a miss creates the job as needs review ("paste the job description"). | Section 4 Q1 |
| PL-D12 | 2026-11-05 | "Check against Master Resume" shows its estimate ("Check · est. $0.01", `GET /estimate?action=contest`), because it may call the cheap model. | Section 4 Q2 |
| PL-D13 | 2026-11-05 | Files the app creates in Twin live in `Twin/10_twin_app/` (`Answer_Bank.md`, `Interview_Records.md`). | Section 4 Q3 |
| PL-D14 | 2026-11-05 | `interview_processes` and `interview_rounds` move from migration 014 to 012, because a confirmed invite (Phase D) creates them. 014 holds only `eval_cases`. | Found while planning Section 5 |
| PL-D15 | 2026-11-05 | From Phase E, screening no longer starts the tailored build by itself: a passing job becomes `awaiting_tier` and the build starts only on "Tailor resume (Tier A)" (DEC-2, principle 6). | Found while planning Section 5; confirmed Section 5 Q1 |
| PL-D16 | 2026-11-05 | Repost detection (DIS-4) is computed in Python from the `scan-history.tsv` rows (`normalized_company` + `fingerprint`/`listing_key` seen ≥ 2 times within 90 days with different URLs), the rule `detect-reposts.mjs` applies, instead of running that script on every scan. | Found while planning Section 5 |
| PL-D17 | 2026-11-05 | The JobRadar company list is exported by Priya to a CSV (`name[,careers_url[,tier]]`) and loaded with `scripts/seed_companies.py --csv … --resolve`; the app never reads JobRadar's database. | Section 5 Q2 |
| PL-D18 | 2026-11-05 | WP B1 (vendor career-ops) runs in wave A-5 beside A13 and A14; it shares no files with Phase A. | Section 5 Q3 |
| PL-D19 | 2026-11-05 | Playwright e2e and the smoke run are local only; GitHub CI runs unit, contract and build checks. | Sections 6–7 Q1 |
| PL-D20 | 2026-11-05 | Opus reviews the merged result after every wave. | Sections 6–7 Q2 |
| PL-D21 | 2026-11-05 | Branches merge locally with `git merge --no-ff` in the stated order; `main` is pushed once at the end of each green wave. | Sections 6–7 Q3 |
| PL-D22 | 2026-11-05 | Prompts and coding agents must never reveal secrets or let private data out: presence-only key checks, synthetic fixtures, real-data checks on copies reported as counts, no writes to real data, no uploads or pushes by sessions; enforced by a stricter pre-commit hook, a repo hygiene test (WP A1), redaction tests and the wave review. Code defaults never contain Priya's real file names. | Priya, after setup |
| PL-D10 | 2026-11-05 | Plan split into `product_technical_plan.md` (what/why, contracts) and `implementation_plan_v2.md` (how: WPs, code, tests, waves, prompts). | Priya, Section 3 reply |


