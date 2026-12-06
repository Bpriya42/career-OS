# twin: Implementation Plan v2

> **Status:** Sections 5–7 confirmed 2026-11-05. Section 8 (prompts) and Section 9 (runbook) final.
> **Companion:** `docs/plans/product_technical_plan.md` (called **TP** below). TP §2 (ADRs), §3 (schema) and §4 (contracts) are binding. When this file and TP disagree, TP wins and the coding agent stops and reports.
> **Builders:** Claude Sonnet 5.5, medium effort, one work package (WP) per session, 2–3 sessions in parallel, each in its own git worktree.

## Contents

- [5. Work packages](#5-work-packages)
  - [5.0 Rules for every work package](#50-rules-for-every-work-package)
  - [5.1 WP index](#51-wp-index)
  - [5.2 Phase A: foundation, observability, new UI for v1 features, truth view](#52-phase-a)
  - [5.3 Phase B: career-ops bridge, Discover, Companies](#53-phase-b)
  - [5.4 Phase C: people, campaigns, reach, Person tab](#54-phase-c)
  - [5.5 Phase D: Today, follow-ups, replies](#55-phase-d)
  - [5.6 Phase E: tiers, answers, cover letter, apply in the extension](#56-phase-e)
  - [5.7 Phase F: interviews, insights, memory, developer view, eval](#57-phase-f)
- [6. Test and verification strategy](#6-test-and-verification-strategy)
- [7. Parallel execution plan](#7-parallel-execution-plan)
- [8. Prompts](#8-prompts)
- [9. Runbook](#9-runbook)

---

## 5. Work packages

### 5.0 Rules for every work package

#### 5.0.1 Branches, worktrees, commits

| Item | Rule |
|---|---|
| Branch | `wp/<id>-<slug>`, lower case, e.g. `wp/a1-db-foundation`. Base: `main` at the start of the WP's wave. |
| Worktree | `../career-OS-wp-<id>` (e.g. `../career-OS-wp-a1`). One Sonnet session per worktree. |
| Commits | Small, each green. Subject `<area>: <imperative summary>`; body ends with `WP: <ID>`. Areas: `db`, `obs`, `llm`, `api`, `worker`, `bridge`, `domain`, `web`, `ext`, `docs`, `tests`, `scripts`. |
| Merge | Only by Priya, `git merge --no-ff`, in the order given in Section 7. |
| Empty `__init__.py` | Two WPs in one wave may both add the same **empty** `__init__.py` (e.g. `service/tests/bridge/__init__.py`); identical additions merge cleanly. Any non-empty shared file follows the ownership rules. |
| Generated files | `service/tests/db/schema.snapshot.sql`, `service/tests/api/openapi.snapshot.json`, `service/src/career_os/prompts/registry.lock.json`: a WP regenerates them only if its file list says so. When two WPs of one wave regenerate the same file, the **later merge** runs `git merge main` into its branch and regenerates before merging (named in Section 7). |

#### 5.0.2 Coding rules

- Python 3.12 syntax, `ruff` (line 110, rules E F I B UP SIM), `ruff format`. Pydantic v2. No new Python dependency (TP §2.6 assumptions).
- TypeScript strict, React 19 function components, no class components, no new npm dependency beyond those named in TP ADR-0017/0021 and this file.
- Layering (TP §2.3) is enforced by `service/tests/test_layering.py`. Never weaken a layering test.
- JSON is camelCase. User-facing errors are plain sentences (`"Monthly cap $40.00 reached"`), never stack traces or model output.
- Every model call goes through `Llm` with a `PromptSpec`, a `Subject` and a `run_uid` (TP ADR-0029). Every deterministic decision returns a `Decision` the caller records (ADR-0031). Every user action on a model output records feedback (ADR-0032). Every background unit runs inside `obs.events.span` (ADR-0033).
- Nothing is sent or submitted for the user. No code may click a submit control, send email, post to LinkedIn or call a LinkedIn URL.
- Never log or store API keys or the service token. Use `obs.redact.redact()` on anything that could hold them.
- Personal data stays out of git: nothing under `profile/`, `data/`, `eval/`; test fixtures use the synthetic person "Alex Example".
- Secrets and private data: the rules in §5.0.9 are binding for every session, every commit and every report.

#### 5.0.3 Commands

Run from the worktree root. A WP is **green** when all of these pass (Section 6 adds the post-merge smoke run):

```powershell
cd service; uv sync; uv run ruff check .; uv run ruff format --check .; uv run pytest -q; cd ..
cd extension; npm ci; npm run typecheck; npm test; npm run build; cd ..
cd web; npm ci; npm run typecheck; npm test; npm run build; cd ..        # from WP A3 on
```

During development run only the affected tests (`uv run pytest -q tests/obs`), then the full suite before the last commit.

#### 5.0.4 Area repos (new SQL)

New SQL never goes into `db/repo.py` unless the WP's file list says so. It goes into an area repo:

```python
# service/src/career_os/db/repos/base.py   (created by WP A1)
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Protocol

from career_os.db.connection import connect, transaction


class HasDbPath(Protocol):
    db_path: Path


class AreaRepo:
    """Base for area repos. Construct with a path or anything that has `.db_path` (Repo, Config)."""

    def __init__(self, src: Path | HasDbPath):
        self.db_path = src if isinstance(src, Path) else src.db_path

    @contextmanager
    def tx(self) -> Iterator:
        with connect(self.db_path) as conn, transaction(conn):
            yield conn

    @contextmanager
    def ro(self) -> Iterator:
        with connect(self.db_path) as conn:
            yield conn
```

Usage: `ObsRepo(request.app.state.repo).insert_event(...)`. Area repos are cheap to construct; do not cache them on `app.state`.

#### 5.0.5 Routers

- A new router file is created **with all its endpoints** by the WP that owns it (or as `501` stubs by a contracts WP). Mounting in `app.py` is done by the WP that owns `app.py` in that wave (named in each WP). Pattern:

```python
router = APIRouter(tags=["truth"])          # no prefix; full paths in decorators


@router.get("/jobs/{job_id}/resume/provenance", response_model=Provenance)
def provenance(job_id: int, request: Request, version: int | None = None) -> Provenance: ...
```

- Request/response models live in `domain/contracts/<area>.py` (TP §4.0.7) with exactly the TP names.

#### 5.0.6 Web conventions (from WP A3 on)

```
web/src/
  main.tsx            fonts + theme + <App/>
  App.tsx             shell + route switch
  lib/                api.ts, useApi.ts, router.ts, toast.tsx, format re-exports
  shell/              Header, Nav, StatusStrip, ThemeSwitch, TabBar (phone)
  ui/                 Panel, Button, Chip, Tag, Stepper, QueueRow, DraftBox, InlineConfirm, Progress, Empty
  today/ jobs/ people/ interviews/ insights/ memory/ settings/   one folder per section
  test/               fixtures/*.json typed with `satisfies`, render helpers
e2e/                  Playwright specs (run against the fake service, Section 6)
```

- Styling only through classes in `shared/theme.css` and per-section CSS files under the section folder. No colour literals outside `theme.css`.
- Every interactive element has an accessible name; every element a test touches has `data-testid="<section>-<thing>"`.
- Copy is taken verbatim from the demo (`docs/design/career-os-demo.html`) and UI spec §8 where they define it.
- Each page handles four states: loading (skeleton rows), empty (the UI spec's empty text), error (`errorText` + Retry), data.

#### 5.0.7 Stop and report, never guess

A WP session stops, commits what is green, and writes `STOP: <reason>` as the last line of its report when:
1. A TP contract (table, column, endpoint, type, field, settings key, file path) seems wrong or is missing something the WP needs.
2. A file outside the WP's **Owns** list needs a change (including generated files not named).
3. career-ops behaviour differs from TP §4.20 (script flags, output shape, exit codes, file formats).
4. A test that existed before the WP fails and the fix is not obviously inside the WP's files.
5. The WP would exceed ~800 changed lines (excluding generated files and fixtures).
6. A non-negotiable (brief §4) would be at risk.

#### 5.0.8 WP template

Each WP below has: **Wave** · **Features** · **Depends on** · **Size** (estimated changed lines, excluding generated files) · **Owns** (create/edit) · **Reads** (must not edit) · **Contracts** · **Instrumentation** · **Steps** · **Tests** · **Acceptance** (checkable by Priya in ≤ 5 minutes).

#### 5.0.9 Secrets and private data (PL-D22)

What counts as **secret**: API keys (`ANTHROPIC_API_KEY`, `OPENAI_API_KEY`), the service token (`SERVICE_TOKEN`, `data/token.txt`), GitHub or other credentials, anything in `.env`.
What counts as **private data**: everything in the real Twin folder (`C:\Users\bpriy\OneDrive\Documents\Twin`), `profile/`, the real database and every file under `data/` (applications, logs, traces, career-ops root, uploaded Connections.csv), `eval/`, real employer emails, and any real person's name, email, phone or profile URL other than the synthetic fixtures.

| Rule | Detail |
|---|---|
| Never reveal secrets | Coding sessions never print, echo, read into the conversation, copy or paste a secret. To check a key exists, test presence only (`[bool]$env:OPENAI_API_KEY`, `os.environ.get(k) is not None`). Never run `env`, `printenv`, `set`, `Get-ChildItem env:`, `Get-Content .env`, `cat .env`, or open `data/token.txt`. |
| Never copy private data out | Never copy a line of the real Twin, the real database, real logs/traces or real emails into code, tests, fixtures, seeds, docs, commit messages or reports. Fixtures use only "Alex Example", `example.com` addresses, "Globex Labs"-style employers and fake keys that contain `TESTKEY` or `SMOKETEST`. |
| Real data only on copies, reported as counts | Acceptance checks against real data run on copies (`CAREER_OS_DATA_DIR` pointing at a temp copy; `tests/fixtures/twin` copied to a temp folder). Reports state counts and pass/fail only: no names, companies, resume lines, email text or contact details. Priya looks at real output herself. |
| No writes to real data | Tests and sessions never write to the real Twin folder or the real `data/`. Only the running app writes there, for Priya. |
| Network | Allowed: package registries (PyPI via uv, npm), read-only GitHub for career-ops sources when a WP says so (`gh api …?ref=35b7c53`, codeload), public ATS endpoints through the bridge in acceptance checks, the configured model provider only through `Llm` in the product, and the Remote Rocketship jobs API through `career_os.remote_rocketship` (key sent only in the `Authorization` header, never logged or returned). Never upload, paste or post anything (no gists, issues, PR comments, pastebins, web forms, file-sharing). Sessions never `git push`. |
| No secrets in transit or at rest | No secrets or personal data in URLs, query strings, log messages, exception text, error responses, payload envelopes, snapshots or test names. All logging goes through `obs.redact`. |
| Guards stay on | Never weaken or bypass `.githooks/pre-commit`, `service/tests/test_repo_hygiene.py` or `obs.redact`; never use `git commit --no-verify`. |
| Report without quoting | If a session finds a secret or real personal data where it shouldn't be, it stops and reports the file and line, never the value. |

**Enforcement** (added by WP A1):
- `.githooks/pre-commit` blocks staged files under `profile/` (except `README.md`), `data/`, `eval/`, `vendor/career-ops-tests/`, any `.env*` except `.env.example`, `*.sqlite*`, `token.txt`, `*.jsonl`, `*.json.gz`, and any added line matching a secret pattern (fake keys containing `TESTKEY`, `SMOKETEST` or `EXAMPLE` are allowed).
- `service/tests/test_repo_hygiene.py` runs in every pytest run (and so in CI): no tracked file at a forbidden path, no tracked text file with a real-looking secret, and (locally, when `profile/settings.json` exists) no fixture, seed or test file containing the real candidate name, email or phone from it. The test prints file names only, never the matched text.
- `obs.redact` (WP A2) and `tests/obs/test_no_secrets.py` (WP A5) keep secrets out of logs and traces.
- The Opus wave review (§8.2) scans each wave's diff and the sessions' reports with the same rules.

### 5.1 WP index

| Wave | WP | Title | Features | Size |
|---|---|---|---|---|
| A-1 | A1 | DB foundation: runner, migrations 006–008, offer stage plumbing | JOB-2, OBS | ~600 |
| A-1 | A2 | Observability core: `obs/`, migration 005, prompt registry | OBS-1…5 | ~700 |
| A-1 | A3 | Web scaffold, `shared/`, theme, router, Phase A types | UI shell | ~700 |
| A-2 | A4 | API platform: errors, `/app` + cookie, status, estimate, signals, logging wiring | TOD-4, OBS-3/5 | ~550 |
| A-2 | A5 | LLM tracing, six model groups, fake provider, layering 5–7 | OBS-1/2, SET-1 | ~700 |
| A-2 | A6 | Twin direct read and write-back, housekeeping lane, Twin fixture | MEM (base), PRE-3 (base), OBS retention | ~600 |
| A-3 | A7 | App shell, Settings page, Playwright harness, fake service runner | SET-1, SET-3 (part), TOD-4 | ~700 |
| A-3 | A8 | Jobs backend: offer, move outcomes, steps, list views, past-applications import | JOB-1, JOB-2, PL-D7 | ~650 |
| A-3 | A9 | Provenance backend: `resume_lines`, truth endpoints, download block | PRE-2, PRE-4 | ~650 |
| A-4 | A10 | Jobs lists, Board view, Set status, Funnel page | JOB-2, INS-1 (v1) | ~700 |
| A-4 | A11 | Job page: stepper, Decide (screening detail), Prepare (score, editor, regenerate, download) | JOB-1, DEC-1, PRE-1, PRE-4 | ~750 |
| A-4 | A12 | Contest backend | PRE-3 | ~600 |
| A-5 | A13 | Truth view, contest panel, honest gaps UI | PRE-2, PRE-3 | ~600 |
| A-5 | A14 | Close-out: ADR files, README, retire extension board, popup link | — | ~400 (mostly docs) |
| A-5 | B1 | Vendor career-ops, NOTICE, manifest test (runs in wave A-5, PL-D18) | §5 licence | ~300 + vendored files |
| B-1 | B2 | Phase B contracts: migration 009, stubs, task handler registry, types | DIS, CMP | ~600 |
| B-1 | B3 | Bridge core: runner, env, paths, scripts, readers, writers | DIS-1/6 base | ~650 |
| B-2 | B4 | Tasks lane, scan scheduling, scan ingest, triage | DIS-1, DIS-3, DIS-5 | ~700 |
| B-2 | B5 | Companies, board health, suggestions backend, JobRadar seed | CMP-1…3, DIS-6 | ~650 |
| B-2 | B6 | Discover backend: list, evaluate (fetch-jd), skip/restore, alerts | DIS-4, DIS-7, DIS-8 | ~600 |
| B-3 | B7 | Discover UI (incl. board health, why didn't I see) | DIS-1…8 | ~700 |
| B-3 | B8 | Companies UI | CMP-1…3 | ~500 |
| C-1 | C1 | Phase C contracts: migrations 010–011, stubs, types | PPL, CAM, CAP-2 | ~650 |
| C-1 | C2 | People domain (pure): contact state machine, queue rank, triggers, sequences | PPL-1/3, CAM-4/5 | ~550 |
| C-1 | C3 | Outreach drafting service and prompts | RCH-2, CAM-5 | ~550 |
| C-2 | C4 | Contacts API: CRUD, status, tags, timeline, queue | PPL-1…3 | ~650 |
| C-2 | C5 | Steps, campaigns, triggers API; trigger firing hooks | CAM-1…6 | ~650 |
| C-2 | C6 | Imports (Connections, CSV, links) and Reach API | PPL-4, CAM-2, RCH-1 | ~650 |
| C-3 | C7 | People UI: To contact, person page, Everyone | PPL-1…4 | ~700 |
| C-3 | C8 | Campaign UI and Reach step UI | CAM-*, RCH-* | ~700 |
| C-3 | C9 | Extension popup v2: Person tab, LinkedIn profile, instant check, theme | CAP-1…3 | ~650 |
| D-1 | D1 | Phase D contracts: migration 012, stubs, types, `rules/today.json` | TOD, FUP | ~500 |
| D-1 | D2 | Reply domain ports (matcher, invite, ICS, contact extract) | FUP-2 | ~700 |
| D-1 | D3 | Follow-up and Today domain (pure) | FUP-1, TOD-1/2 | ~500 |
| D-2 | D4 | Today API, targets, prep logs, to-dos | TOD-1…4 | ~550 |
| D-2 | D5 | Follow-ups API, seeding hooks, follow-up email prompt | FUP-1 | ~600 |
| D-2 | D6 | Replies API: classify, confirm (moves, process, to-do, contact) | FUP-2, INT-1 base | ~600 |
| D-3 | D7 | Today UI | TOD-1…4 | ~600 |
| D-3 | D8 | Paste a reply UI, Follow up step UI | FUP-1/2 | ~600 |
| E-1 | E1 | Phase E contracts: migration 013, stubs, types | DEC-2, PRE-5/6, APP-1 | ~450 |
| E-1 | E2 | Apply library ports (TS, pure) | APP-1 | ~750 |
| E-1 | E3 | Tier domain, base resumes, answer bank domain (pure) | DEC-2, PRE-5 | ~450 |
| E-2 | E4 | Decide API: tier suggestion, tier, skip, base resume | DEC-2 | ~450 |
| E-2 | E5 | Answers and cover letter backend | PRE-5, PRE-6 | ~700 |
| E-2 | E6 | Apply backend and extension apply content script | APP-1 | ~700 |
| E-3 | E7 | Decide and Prepare UI additions (tier, Tier B, questions, cover letter) | DEC-2, PRE-5/6 | ~700 |
| E-3 | E8 | Apply step UI and popup "Fill this application" | APP-1 | ~450 |
| F-1 | F1 | Phase F contracts: migration 014, stubs, types | INT, INS, MEM, OBS-6/7 | ~450 |
| F-1 | F2 | Insights domain ports (pure) | INS-1…4, INT-4 | ~650 |
| F-2 | F3 | Interviews API | INT-1…4 | ~500 |
| F-2 | F4 | Insights API and Memory API | INS, MEM-1…3 | ~650 |
| F-2 | F5 | Developer API, export, golden cases, eval replay CLI | OBS-6, OBS-7 | ~700 |
| F-3 | F6 | Interviews UI | INT-1…4 | ~600 |
| F-3 | F7 | Insights UI and Today insight nudge | INS-1…4, TOD-3 | ~600 |
| F-3 | F8 | Memory UI | MEM-1…3 | ~550 |
| F-4 | F9 | Developer UI | OBS-6 | ~600 |

---

<a id="52-phase-a"></a>
### 5.2 Phase A

Phase A ends with: the web UI at `http://127.0.0.1:4317/app/` replacing the extension board for daily use (Jobs lists, Board view with Offer, job page, resume review and editing, truth view with contest, funnel, settings), the Twin read directly, and every model call, decision, feedback signal and pipeline event recorded.

---

#### WP A1: DB foundation

| | |
|---|---|
| Wave | A-1 |
| Features | JOB-2 (Offer stage plumbing), OBS (runner safety) |
| Depends on | `main` with v2 docs committed (runbook setup step) |
| Size | ~600 |

**Owns**
- `service/src/career_os/db/migrate.py`
- `service/src/career_os/db/migrations/006_settings_groups.sql`, `007_jobs_offer.sql`, `008_truth_and_twin.sql`
- `service/src/career_os/db/dump_schema.py` (new)
- `service/src/career_os/db/repos/__init__.py` (new, empty docstring only), `service/src/career_os/db/repos/base.py` (new)
- `service/src/career_os/domain/types.py`, `service/src/career_os/domain/board.py`
- `service/src/career_os/api/meta.py`
- `service/src/career_os/config.py`, `service/src/career_os/profile.py` (signature only, see step 7)
- `service/src/career_os/worker/generate.py`, `worker/screen.py`, `worker/resume_edit.py` (**only** the `load_profile(...)` lines, step 7)
- `service/tests/db/test_migrations.py` (new), `service/tests/db/schema.snapshot.sql` (new, generated), `service/tests/factories.py` (new), `service/tests/domain/test_board.py`, `service/tests/api/test_meta.py` (new), `service/tests/api/openapi.snapshot.json` (regenerate: Meta changed)
- `.githooks/pre-commit`, `service/tests/test_precommit_guard.py`, `service/tests/test_repo_hygiene.py` (new) (§5.0.9 enforcement, steps 12–13)

**Reads**: TP §3.1–3.4, §3.7, §4.2 (`Meta`), `db/repo.py`, existing tests.

**Contracts**: TP §3.2 runner, §3.4 migrations 006–008 (exact SQL), §3.3 transitions, §3.7 `Column`, `OfferOutcome`, `Source` additions, TP §4.2 `Meta` extension.

**Instrumentation**: none (runner backup emits no events; A4 wires logging later).

**Steps**
1. Replace `db/migrate.py` with TP §3.2 code (backup, FK_OFF mode, foreign-key check). Keep the function name `migrate(db_path)`.
2. Add migrations 006, 007, 008 exactly as TP §3.4. **Do not** add 005 (owned by A2). Number gaps are fine: the runner sorts names.
3. `domain/types.py`: change `Column` and `COLUMNS` (insert `"offer"` after `"interview"`), add `COLUMN_LABEL["offer"] = "Offer"`, add `OfferOutcome`, extend `Source` per TP §3.7. Leave `ContactStatus` unchanged (Phase C).
4. `domain/board.py`: replace `MANUAL_TRANSITIONS` and `CLOSABLE_FROM` with TP §3.3; extend `derive_rejection_outcome`:

```python
def derive_rejection_outcome(src: Column) -> RejectionOutcome:
    match src:
        case "applied":
            return "rejected_direct"
        case "screening":
            return "rejected_after_screen"
        case "interview" | "offer":
            return "rejected_after_interview"
        case _:
            raise ValueError(f"cannot reject from {src}")
```

5. `api/meta.py`: add `stageOf`, `stageLabels`, `boardColumns`, `offerOutcomes` (TP §4.2):

```python
STAGE_OF: dict[Column, StageKey] = {
    "queue": "in_progress", "to_apply": "in_progress", "applied": "applied", "screening": "screen",
    "interview": "interview", "offer": "offer", "rejected": "rejected", "removed": "skipped",
}
STAGE_LABELS: dict[StageKey, str] = {
    "in_progress": "In progress", "applied": "Applied", "screen": "Screen", "interview": "Interview",
    "offer": "Offer", "rejected": "Rejected", "skipped": "Skipped",
}
BOARD_COLUMNS: list[StageKey] = ["in_progress", "applied", "screen", "interview", "offer", "rejected", "skipped"]
OFFER_LABELS: dict[OfferOutcome, str] = {"pending": "Pending", "accepted": "Accepted", "declined": "Declined"}
```

   `StageKey` is a `Literal` defined in `domain/types.py`.
6. `db/repos/base.py` as §5.0.4. `db/dump_schema.py`:

```python
"""Print the schema of a freshly migrated database (for tests/db/schema.snapshot.sql)."""
import sqlite3
import sys
import tempfile
from pathlib import Path

from career_os.db.migrate import migrate


def dump(db: Path) -> str:
    with sqlite3.connect(db) as c:
        rows = c.execute(
            "SELECT type, name, sql FROM sqlite_master WHERE sql IS NOT NULL"
            " AND name NOT LIKE 'sqlite_%' ORDER BY type, name"
        ).fetchall()
    return "".join(f"-- {t} {n}\n{s.strip()};\n\n" for t, n, s in rows)


def main() -> None:
    with tempfile.TemporaryDirectory() as d:
        db = Path(d) / "s.sqlite"
        migrate(db)
        sys.stdout.write(dump(db))


if __name__ == "__main__":
    main()
```

7. `config.py`: add two fields with defaults so existing `Config(...)` calls keep working:

```python
twin_root: Path | None = None     # set by load_config from TWIN_ROOT; A6 adds the settings override
```

   and in `load_config()`: `data = Path(os.environ["CAREER_OS_DATA_DIR"]) if os.environ.get("CAREER_OS_DATA_DIR") else REPO / "data"` and `twin_root=Path(t) if (t := os.environ.get("TWIN_ROOT", "").strip()) else None`.
   `profile.py`: change the signature only: `def load_profile(root: Path, lanes: LanesRules, *, twin_root: Path | None = None) -> Profile:` (body unchanged; `twin_root` unused until A6).
   Call sites (one line each): `worker/generate.py::_setup`, `worker/screen.py`, `worker/resume_edit.py::apply_manual_edit`: `load_profile(cfg.profile_dir, rules.lanes, twin_root=cfg.twin_root)`. Touch no other line in these three files.
8. `tests/factories.py` (shared test helpers; later WPs **add** functions at the end of the file only in their own phase's contracts WP):

```python
"""Row factories for tests. Each returns the new id. Times default to a fixed UTC instant."""
from datetime import UTC, datetime

from career_os.db.connection import connect, transaction

NOW = datetime(2026, 11, 6, 15, 0, tzinfo=UTC).isoformat()


def job(db_path, *, title="AI Engineer", company="Globex Labs", column="queue", status="awaiting_screening",
        source="manual", posted_at=None, **extra) -> int:
    cols = {"title": title, "company": company, "location": "Dallas, TX", "url": "", "url_norm": "",
            "dup_key": f"{company}|{title}".lower(), "source": source, "captured_at": NOW, "column_key": column,
            "processing_status": status, "updated_at": NOW, "posted_at": posted_at, **extra}
    with connect(db_path) as c, transaction(c):
        keys = ", ".join(cols)
        marks = ", ".join("?" for _ in cols)
        return c.execute(f"INSERT INTO jobs ({keys}) VALUES ({marks})", tuple(cols.values())).lastrowid


def stage_event(db_path, job_id, frm, to, *, at=NOW, actor="user", **extra) -> int: ...
def llm_call(db_path, *, purpose="screening", cost=0.01, at=NOW, **extra) -> int: ...
def artifact(db_path, job_id, kind="tex", version=1, path="applications/x/x.tex", origin="generated") -> int: ...
```

   (Write the three `...` bodies in the same style.)
9. `tests/db/test_migrations.py`: the four tests in TP §3.2, plus `test_offer_column_allowed` (insert a job with `column_key='offer'` succeeds after migrating; fails on a 004-only database) and `test_settings_groups_moved` (004 db with `model.generation=gpt-6.1-sol` → `model.resume == "gpt-6.1-sol"`, `model.outreach == <model.screening>`, no `*.generation` keys left).
   To build a 004-only database, apply the four original files by hand:

```python
OLD = ["001_init.sql", "002_scoring_v2.sql", "003_title_review.sql", "004_regenerate_request.sql"]


def make_v4(db: Path) -> None:
    pkg = files("career_os.db.migrations")
    with connect(db) as c:
        for name in OLD:
            for stmt in filter(str.strip, pkg.joinpath(name).read_text(encoding="utf-8").split(";")):
                c.execute(stmt)
            c.execute("INSERT INTO schema_migrations (name, applied_at) VALUES (?, ?)", (name, NOW))
```

10. Generate `tests/db/schema.snapshot.sql` with `uv run python -m career_os.db.dump_schema > tests/db/schema.snapshot.sql` and add `test_fresh_database_matches_snapshot`. Regenerate `openapi.snapshot.json` the way the existing test documents (read `tests/api/test_openapi_contract.py` for the command).
11. Update `tests/domain/test_board.py` for the new transitions and `derive_rejection_outcome("offer")`. Add `tests/api/test_meta.py` asserting the four new keys.
12. `.githooks/pre-commit` (§5.0.9): keep today's `profile/` rule and add the path and secret checks. It must run under Git for Windows' `sh`:

```sh
#!/bin/sh
# Block personal data and secrets from commits (implementation_plan_v2.md §5.0.9).
# Enable once per clone and per worktree:  git config core.hooksPath .githooks
staged=$(git diff --cached --name-only --diff-filter=ACMRT)
[ -z "$staged" ] && exit 0

bad_paths=$(printf '%s\n' "$staged" \
  | grep -E '^(profile/|data/|eval/|vendor/career-ops-tests/)|(^|/)\.env($|\.)|\.sqlite($|-)|(^|/)token\.txt$|\.jsonl$|\.json\.gz$' \
  | grep -vxE 'profile/README\.md|\.env\.example')
if [ -n "$bad_paths" ]; then
  echo "pre-commit: refusing to commit personal data or secrets files:" >&2
  printf '%s\n' "$bad_paths" | sed 's/^/  /' >&2
  echo "Unstage them with: git restore --staged <path>" >&2
  exit 1
fi

SECRET='sk-ant-[A-Za-z0-9_-]{20,}|sk-[A-Za-z0-9_-]{32,}|gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,}|AKIA[0-9A-Z]{16}|-----BEGIN [A-Z ]*PRIVATE KEY-----|(api[_-]?key|secret|token|password)["'"'"' ]*[:=] *["'"'"'][A-Za-z0-9_\-]{24,}'
hits=$(git diff --cached -U0 --diff-filter=ACMRT | grep -E '^\+\+\+ b/|^\+' \
  | awk '/^\+\+\+ b\//{f=substr($0,7);next} {print f": "$0}' \
  | grep -E "$SECRET" | grep -vE 'TESTKEY|SMOKETEST|EXAMPLE' | cut -d: -f1 | sort -u)
if [ -n "$hits" ]; then
  echo "pre-commit: a staged change looks like it contains a secret (values not shown):" >&2
  printf '%s\n' "$hits" | sed 's/^/  /' >&2
  exit 1
fi
exit 0
```

   Extend `tests/test_precommit_guard.py`: `data/x.sqlite`, `.env`, `eval/cases/a.json`, `data/logs/2026-11-06.jsonl` blocked; `.env.example` and `profile/README.md` allowed; a file adding `sk-ant-` + 30 real-looking characters blocked (build the string in the test from parts so the test file itself holds no key-shaped literal); `sk-ant-TESTKEY000000000000000000` allowed; the hook's error output never contains the secret value.
13. `tests/test_repo_hygiene.py`:

```python
"""Tracked files hold no secrets and no real personal data (implementation_plan_v2.md §5.0.9).
Failures name files only, never the matched text."""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
FORBIDDEN = re.compile(r"^(profile/(?!README\.md$)|data/|eval/|vendor/career-ops-tests/)|(^|/)\.env($|\.(?!example$))"
                       r"|\.sqlite($|-)|(^|/)token\.txt$|\.jsonl$|\.json\.gz$")
SECRET = re.compile(r"sk-ant-[A-Za-z0-9_-]{20,}|sk-[A-Za-z0-9_-]{32,}|gh[pousr]_[A-Za-z0-9]{30,}|github_pat_\w{30,}"
                    r"|AKIA[0-9A-Z]{16}|-----BEGIN [A-Z ]*PRIVATE KEY-----")
FAKE = re.compile(r"TESTKEY|SMOKETEST|EXAMPLE")
FIXTURE_DIRS = ("service/tests/", "web/src/test/", "web/e2e/", "scripts/e2e_seeds/", "extension/src/")

pytestmark = pytest.mark.skipif(shutil.which("git") is None, reason="git not installed")


def tracked() -> list[str]:
    out = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True).stdout
    return [p for p in out.splitlines() if p]


def text(path: str) -> str | None:
    p = ROOT / path
    if p.is_symlink() or not p.is_file() or p.stat().st_size > 5_000_000:
        return None
    data = p.read_bytes()
    return None if b"\0" in data[:4096] else data.decode("utf-8", errors="ignore")


def test_no_forbidden_paths_tracked():
    assert [p for p in tracked() if FORBIDDEN.search(p)] == []


def test_no_secret_shaped_strings_tracked():
    bad = []
    for p in tracked():
        t = text(p)
        if t and any(not FAKE.search(m.group(0)) for m in SECRET.finditer(t)):
            bad.append(p)
    assert bad == [], f"secret-shaped strings in: {bad}"


def test_fixtures_hold_no_real_identity():
    settings = ROOT / "profile" / "settings.json"
    if not settings.exists():
        pytest.skip("no local profile/settings.json (CI)")
    s = json.loads(settings.read_text(encoding="utf-8"))
    contact = s.get("contact") or {}
    needles = [v for v in (s.get("candidateName"), contact.get("email"), contact.get("phone"),
                           contact.get("linkedin")) if isinstance(v, str) and len(v) >= 6]
    bad = []
    for p in tracked():
        if not p.startswith(FIXTURE_DIRS):
            continue
        t = text(p)
        if t and any(n.lower() in t.lower() for n in needles):
            bad.append(p)
    assert bad == [], f"real identity found in fixture/test files: {bad}"
```

   (`vendor/career-ops/**` is excluded from the secret scan only if a vendored file trips it; if so, add an exact path allowlist entry with a comment, never a pattern.)

**Tests** (all new or updated above). Existing 467 tests must still pass.

**Acceptance**
- `uv run pytest -q tests/db tests/domain/test_board.py tests/api/test_meta.py` passes.
- Copy `data/career-os.sqlite` to a temp folder, set `CAREER_OS_DATA_DIR` to it, run `uv run career-os` for 5 s: a file appears in `<temp>/backups/`, `schema_migrations` lists 006–008, `SELECT key, value FROM settings WHERE key LIKE 'model.%'` shows `model.resume = gpt-6.1-sol` and `model.outreach = gpt-6-luna`.
- `GET /meta` shows `"offer"` in `columns` and `boardColumns` of 7 entries.

---

#### WP A2: Observability core

| | |
|---|---|
| Wave | A-1 |
| Features | OBS-1 (storage), OBS-2, OBS-3, OBS-4, OBS-5, retention |
| Depends on | `main` |
| Size | ~700 |

**Owns**
- `service/src/career_os/db/migrations/005_obs_core.sql`
- `service/src/career_os/db/repos/obs.py` (new). **Note:** `db/repos/__init__.py` and `base.py` are created by A1 in the same wave; A2 creates its own copy of `base.py` **only if absent on its branch**, byte-identical to §5.0.4, and the merge keeps A1's (identical) version. If they differ, STOP.
- `service/src/career_os/obs/` (new): `__init__.py`, `redact.py`, `logging.py`, `events.py`, `decisions.py`, `feedback.py`, `trace.py`, `prompts.py`, `retention.py`, `cli.py`
- `service/src/career_os/domain/decision.py` (new)
- `service/src/career_os/rules.py` (add `fileVersions` only)
- `service/src/career_os/prompts/*.py` (add `PROMPT…` constants only; no text changes), `service/src/career_os/prompts/registry.lock.json` (new)
- `service/pyproject.toml` (add the `career-os-prompts` script only)
- `service/tests/obs/` (new), `service/tests/prompts/` (new)

**Reads**: TP ADR-0028…0034, TP §3.4 (005), `llm/client.py`, `db/repo.py` (style), `worker/steps.py`.

**Contracts**: TP §3.4 migration 005 (exact SQL), §3.7 `DecisionKind`, `FeedbackKind`, `EventSource`, `EventStatus`, `LlmStatus`, `SubjectType` (add these Literals to **`domain/decision.py`**, not `types.py`, to avoid colliding with A1; A5 later re-exports them).

**Instrumentation**: this WP builds the helpers; it calls none from feature code.

**Steps**

1. Migration `005_obs_core.sql` exactly as TP §3.4.

2. `domain/decision.py`:

```python
"""Pure decision record returned by deterministic rules (TP ADR-0028)."""
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any, Literal

DecisionKind = Literal["today_rank", "triage", "tier_suggest", "routing", "followup_timing", "trigger_fire",
                       "contact_queue_rank", "reply_match", "reply_class"]
SubjectType = Literal["job", "contact", "campaign", "scan_result", "followup", "reply", "today_item", "eval", "none"]
FeedbackKind = Literal["accepted", "edited", "regenerated", "change_requested", "gap_contested", "truth_fail",
                       "resume_score", "copied", "outcome"]
EventSource = Literal["worker", "bridge", "scan", "board_health", "twin", "housekeeping", "api", "import"]
EventStatus = Literal["started", "ok", "partial", "failed"]
LlmStatus = Literal["ok", "error", "refused", "schema_error", "cap_blocked"]


@dataclass(frozen=True)
class Decision:
    kind: DecisionKind
    subject_type: SubjectType
    subject_id: int | None
    inputs: Mapping[str, Any]
    rule_ref: str
    result: Mapping[str, Any]
    result_key: str
    extra: Mapping[str, Any] = field(default_factory=dict)   # never stored; for callers
```

3. `rules.py`: add `fileVersions: dict[str, str] = {}` to `Rules`; in `load_rules` compute `{p.name: sha256(p.read_bytes()).hexdigest()[:12] for p in sorted(rules_dir.glob("*.json"))}`; add helper `def rule_ref(rules: Rules, file: str) -> str: return f"{file}@{rules.fileVersions[file]}"`.

4. `obs/redact.py` (TP ADR-0034):

```python
import re
from typing import Any

SECRET_KEY = re.compile(r"(key|token|secret|password|authorization|cookie)", re.I)
SECRET_VAL = [
    re.compile(r"sk-ant-[A-Za-z0-9_\-]{10,}"),
    re.compile(r"sk-[A-Za-z0-9_\-]{16,}"),
    re.compile(r"Bearer\s+[A-Za-z0-9._\-]{8,}", re.I),
]
_literals: set[str] = set()
MASK = "[redacted]"


def add_secret(value: str | None) -> None:
    """Register a literal secret (service token, API keys from the environment). Ignores values < 8 chars."""
    if value and len(value) >= 8:
        _literals.add(value)


def redact(value: Any) -> Any:
    if isinstance(value, str):
        for lit in _literals:
            value = value.replace(lit, MASK)
        for rx in SECRET_VAL:
            value = rx.sub(MASK, value)
        return value
    if isinstance(value, dict):
        return {k: (MASK if isinstance(k, str) and SECRET_KEY.search(k) else redact(v)) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return type(value)(redact(v) for v in value)
    return value
```

5. `obs/logging.py`:

```python
"""JSONL file logging (TP ADR-0027). configure() is called once by create_app (wired in WP A4)."""
import json
import logging
import os
from datetime import UTC, datetime
from pathlib import Path

from career_os.obs.redact import add_secret, redact

_configured = False
EXTRA_KEYS = ("event", "run_uid", "job_id", "task_id", "duration_ms", "subject_type", "subject_id", "detail")


class JsonlHandler(logging.Handler):
    def __init__(self, folder: Path, max_mb: int = 20):
        super().__init__()
        self.folder, self.max_bytes = folder, max_mb * 1024 * 1024
        folder.mkdir(parents=True, exist_ok=True)

    def _path(self) -> Path:
        day = datetime.now().astimezone().strftime("%Y-%m-%d")
        p, n = self.folder / f"{day}.jsonl", 0
        while p.exists() and p.stat().st_size >= self.max_bytes:
            n += 1
            p = self.folder / f"{day}.{n}.jsonl"
        return p

    def emit(self, record: logging.LogRecord) -> None:
        try:
            row = {"ts": datetime.fromtimestamp(record.created, UTC).isoformat(), "level": record.levelname,
                   "logger": record.name, "msg": record.getMessage()}
            for k in EXTRA_KEYS:
                if hasattr(record, k):
                    row[k] = getattr(record, k)
            if record.exc_info:
                row["error"] = f"{record.exc_info[0].__name__}: {record.exc_info[1]}"
            line = json.dumps(redact(row), ensure_ascii=False, default=str)
            with self._path().open("a", encoding="utf-8") as f:
                f.write(line + "\n")
        except Exception:  # logging must never break the app
            self.handleError(record)


def configure(data_dir: Path, token: str, max_mb: int = 20) -> None:
    global _configured
    add_secret(token)
    for k in ("ANTHROPIC_API_KEY", "OPENAI_API_KEY", "SERVICE_TOKEN"):
        add_secret(os.environ.get(k))
    if _configured:
        return
    root = logging.getLogger("career_os")
    root.setLevel(logging.INFO)
    root.addHandler(JsonlHandler(data_dir / "logs", max_mb))
    _configured = True
```

   Tests must call a `reset_for_tests()` helper that removes the handler and clears `_configured` (add it).

6. `db/repos/obs.py`: class `ObsRepo(AreaRepo)` with exactly these methods (SQL lives here only):

| Method | SQL / behaviour |
|---|---|
| `insert_llm_call(row: LlmCallRow) -> int` | `INSERT INTO llm_calls (...)` all columns of TP §3.4 including the legacy ones (`run_id`, `provider`, `model`, `purpose` = prompt id, tokens, `cost_usd`, `stop_reason`, `at`) |
| `upsert_prompt_version(prompt_id, version, hash, at) -> str \| None` | `INSERT OR IGNORE`; then `SELECT hash`; returns the stored hash (caller compares) |
| `insert_decision(d: Decision, inputs_json, inputs_hash, result_json, at) -> int` | plain insert |
| `recent_decision(kind, subject_type, subject_id, inputs_hash, since) -> int \| None` | `SELECT id … ORDER BY at DESC LIMIT 1` |
| `latest_decision(kind, subject_type, subject_id) -> sqlite3.Row \| None` | latest by `at` |
| `set_override(decision_id, chosen, at) -> None` | `UPDATE decision_log SET overridden_to=?, overridden_at=? WHERE id=?` |
| `insert_feedback(...) -> int` | plain insert |
| `insert_event(...) -> int` | plain insert |
| `purge_events(before_iso) -> int` | `DELETE FROM pipeline_events WHERE at < ?` |
| `payload_paths_before(before_iso) -> list[tuple[int, str]]` | `SELECT id, payload_path FROM llm_calls WHERE payload_path IS NOT NULL AND at < ?` |
| `clear_payload_path(ids) -> None` | `UPDATE llm_calls SET payload_path = NULL WHERE id IN (...)` |

   `LlmCallRow` is a frozen dataclass in `obs/trace.py` with one field per column.

7. `obs/decisions.py` (TP ADR-0031):

```python
import hashlib
import json
from datetime import UTC, datetime, timedelta

from career_os.db.repos.obs import ObsRepo
from career_os.domain.decision import Decision


def _json(v) -> str:
    return json.dumps(v, sort_keys=True, separators=(",", ":"), default=str)


def record(src, d: Decision, *, dedup_hours: int = 24) -> int:
    repo = ObsRepo(src)
    inputs = _json(d.inputs)
    h = hashlib.sha256(inputs.encode()).hexdigest()
    now = datetime.now(UTC)
    if dedup_hours > 0:
        since = (now - timedelta(hours=dedup_hours)).isoformat()
        hit = repo.recent_decision(d.kind, d.subject_type, d.subject_id, h, since)
        if hit is not None:
            return hit
    return repo.insert_decision(d, inputs, h, _json(d.result), now.isoformat())


def user_chose(src, kind: str, subject_type: str, subject_id: int, chosen: str) -> bool:
    repo = ObsRepo(src)
    row = repo.latest_decision(kind, subject_type, subject_id)
    if row is None or row["result_key"] == chosen or row["overridden_to"] == chosen:
        return False
    repo.set_override(row["id"], chosen, datetime.now(UTC).isoformat())
    return True
```

8. `obs/feedback.py` (TP ADR-0032):

```python
import difflib
import json
from datetime import UTC, datetime

from career_os.db.repos.obs import ObsRepo


def edit_distance(before: str, after: str) -> float:
    return round(1 - difflib.SequenceMatcher(None, before, after, autojunk=False).ratio(), 4)


def record(src, kind, *, llm_call_id=None, decision_id=None, subject_type=None, subject_id=None, run_uid=None,
           before: str | None = None, after: str | None = None, detail=None) -> int:
    diff = dist = None
    if before is not None and after is not None:
        diff = "".join(difflib.unified_diff(before.splitlines(True), after.splitlines(True), n=1))
        dist = edit_distance(before, after)
    return ObsRepo(src).insert_feedback(
        kind=kind, llm_call_id=llm_call_id, decision_id=decision_id, subject_type=subject_type,
        subject_id=subject_id, run_uid=run_uid, detail=json.dumps(detail or {}, default=str), diff=diff,
        edit_distance=dist, at=datetime.now(UTC).isoformat())
```

9. `obs/events.py` (TP ADR-0033):

```python
import json
import logging
import time
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime

from career_os.db.repos.obs import ObsRepo
from career_os.obs.redact import redact

log = logging.getLogger("career_os.events")


def emit(src, source, kind, status, *, duration_ms=None, subject_type=None, subject_id=None, task_id=None,
         detail=None) -> int:
    clean = redact(detail or {})
    row_id = ObsRepo(src).insert_event(source=source, kind=kind, status=status, duration_ms=duration_ms,
                                       subject_type=subject_type, subject_id=subject_id, task_id=task_id,
                                       detail=json.dumps(clean, default=str), at=datetime.now(UTC).isoformat())
    log.info("%s.%s %s", source, kind, status, extra={
        "event": f"{source}.{kind}", "duration_ms": duration_ms, "subject_type": subject_type,
        "subject_id": subject_id, "task_id": task_id, "detail": clean})
    return row_id


@dataclass
class SpanHandle:
    detail: dict = field(default_factory=dict)
    status: str = "ok"


@contextmanager
def span(src, source, kind, *, subject_type=None, subject_id=None, task_id=None):
    h = SpanHandle()
    emit(src, source, kind, "started", subject_type=subject_type, subject_id=subject_id, task_id=task_id)
    t0 = time.monotonic()
    try:
        yield h
    except BaseException as e:
        h.detail.update(error=type(e).__name__, message=str(redact(str(e)))[:500])
        emit(src, source, kind, "failed", duration_ms=int((time.monotonic() - t0) * 1000),
             subject_type=subject_type, subject_id=subject_id, task_id=task_id, detail=h.detail)
        raise
    emit(src, source, kind, h.status, duration_ms=int((time.monotonic() - t0) * 1000),
         subject_type=subject_type, subject_id=subject_id, task_id=task_id, detail=h.detail)
```

10. `obs/trace.py`:

```python
"""Payload files and the llm_calls row shape (TP ADR-0029). The Llm client (WP A5) is the only caller."""
import gzip
import json
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from career_os.obs.redact import redact


def new_run_uid() -> str:
    return uuid.uuid4().hex


def write_payload(data_dir: Path, call_uid: str, payload: dict) -> str:
    """Write data/traces/YYYY/MM/DD/<call_uid>.json.gz; return the path relative to data_dir (forward slashes)."""
    now = datetime.now(UTC)
    rel = Path("traces", f"{now:%Y}", f"{now:%m}", f"{now:%d}", f"{call_uid}.json.gz")
    path = data_dir / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(path, "wt", encoding="utf-8") as f:
        json.dump(redact(payload), f, ensure_ascii=False, default=str)
    return rel.as_posix()


def read_payload(data_dir: Path, rel: str | None) -> dict | None:
    if not rel:
        return None
    path = (data_dir / rel).resolve()
    if data_dir.resolve() not in path.parents or not path.is_file():
        return None
    with gzip.open(path, "rt", encoding="utf-8") as f:
        return json.load(f)


@dataclass(frozen=True)
class LlmCallRow:
    call_uid: str
    run_id: int | None
    run_uid: str | None
    provider: str
    model: str
    effort: str | None
    settings_group: str | None
    prompt_id: str
    prompt_version: str
    prompt_hash: str
    input_tokens: int
    output_tokens: int
    cache_read_tokens: int
    cache_write_tokens: int
    web_searches: int
    cost_usd: float
    latency_ms: int | None
    status: str
    error: str | None
    retries: int
    stop_reason: str | None
    subject_type: str | None
    subject_id: int | None
    twin_hashes: str | None          # JSON
    payload_path: str | None
    at: str
```

11. `obs/prompts.py` (TP ADR-0030):

```python
import hashlib
import importlib
import json
import pkgutil
import sys
from dataclasses import dataclass
from importlib.resources import files
from pathlib import Path

LOCK = "registry.lock.json"


@dataclass(frozen=True)
class PromptSpec:
    id: str
    version: str
    module: str
    includes: tuple[str, ...] = ()
    source: str | None = None

    @property
    def hash(self) -> str:
        h = hashlib.sha256()
        for mod in (self.module, *sorted(self.includes)):
            text = Path(importlib.import_module(mod).__file__).read_text(encoding="utf-8").replace("\r\n", "\n")
            h.update(mod.encode() + b"\0" + text.encode() + b"\0")
        return h.hexdigest()[:16]


def all_specs() -> dict[str, PromptSpec]:
    import career_os.prompts as pkg

    out: dict[str, PromptSpec] = {}
    for info in pkgutil.iter_modules(pkg.__path__):
        mod = importlib.import_module(f"career_os.prompts.{info.name}")
        for value in vars(mod).values():
            if isinstance(value, PromptSpec) and value.module == mod.__name__:
                if value.id in out and out[value.id] != value:
                    raise ValueError(f"two prompt specs share the id {value.id}")
                out[value.id] = value
    return out


def read_lock() -> dict[str, dict[str, str]]:
    return json.loads(files("career_os.prompts").joinpath(LOCK).read_text(encoding="utf-8"))


def lock_main() -> None:
    """`career-os-prompts lock`: update lock entries whose version changed; refuse silent text changes."""
    if sys.argv[1:] != ["lock"]:
        print("usage: career-os-prompts lock", file=sys.stderr)
        raise SystemExit(2)
    path = Path(files("career_os.prompts").joinpath(LOCK))
    lock = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    bad = []
    for pid, spec in sorted(all_specs().items()):
        cur = lock.get(pid)
        if cur and cur["version"] == spec.version and cur["hash"] != spec.hash:
            bad.append(f"{pid}: text changed but PROMPT version is still {spec.version}; bump it in {spec.module}")
        elif not cur or cur["version"] != spec.version:
            lock[pid] = {"version": spec.version, "hash": spec.hash}
    if bad:
        print("\n".join(bad), file=sys.stderr)
        raise SystemExit(1)
    path.write_text(json.dumps(dict(sorted(lock.items())), indent=2) + "\n", encoding="utf-8", newline="\n")
```

   `pyproject.toml` `[project.scripts]`: add `career-os-prompts = "career_os.obs.prompts:lock_main"`.
   Note: the lock lives inside the package so `files()` finds it; hatch includes non-Python files under `src/career_os` by default; verify with `uv run career-os-prompts lock` from a clean `uv sync`.

12. Add specs to every prompt module (append at the end of each file; no other change). Exact ids, which equal today's `llm_calls.purpose` values so history lines up:

| Module | Constant | id | includes |
|---|---|---|---|
| `preamble.py` | `PROMPT` | `preamble` | — |
| `screening.py` | `PROMPT` | `screening` | `career_os.prompts.preamble` |
| `research.py` | `PROMPT` | `research` | — |
| `kit.py` | `PROMPT` | `kit` | `preamble`, `screening` |
| `resume.py` | `PROMPT` | `resume` | `preamble`, `screening` |
| `audit.py` | `PROMPT` | `audit` | `preamble` |
| `fix.py` | `PROMPT_TRUTH_FIX`, `PROMPT_AUTOFIX` | `truth_fix`, `autofix` | `preamble` |
| `fit_edit.py` | `PROMPT` | `fit_edit` | `preamble` |
| `scoring.py` | `PROMPT` | `score` | `preamble` |
| `regenerate.py` | `PROMPT` | `regenerate_section` | `preamble`, `screening` |

   (In `includes`, write full module names, e.g. `("career_os.prompts.preamble", "career_os.prompts.screening")`.) All versions start at `"1"`. Example:

```python
from career_os.obs.prompts import PromptSpec

PROMPT = PromptSpec(id="resume", version="1", module=__name__,
                    includes=("career_os.prompts.preamble", "career_os.prompts.screening"))
```

   Layering: `prompts` may import `obs.prompts` (pure, no DB). Add this pair to the layering allowlist only if a layering test flags it (it should not: rule 1 covers `domain/` only).
   Then run `uv run career-os-prompts lock` to create `registry.lock.json`.

13. `obs/retention.py`:

```python
def purge(data_dir: Path, src, settings: dict[str, str], now: datetime | None = None) -> dict[str, int]:
    """Delete expired payload files, log files and pipeline_events; then enforce obs.maxDiskMb on
    data/traces + data/logs (oldest files first). Returns counts {"payloads":…, "logs":…, "events":…, "capped":…}."""
```

   Rules: payloads older than `obs.payloadRetentionDays` (by `llm_calls.at`) → delete file, `clear_payload_path`; `data/logs/*.jsonl` whose date prefix is older than `obs.logRetentionDays` → delete; `purge_events(now - obs.eventsRetentionDays)`; then if the total size of `data/traces/**` + `data/logs/**` > `obs.maxDiskMb`, delete oldest files (by mtime) until under, clearing payload paths that point at deleted traces. Missing settings keys fall back to the TP §3.6 defaults (A4/A5 add the defaults to the DB).

14. `obs/__init__.py`: docstring only. `obs/cli.py`: empty placeholder is **not** needed; delete from the list if unused.

**Tests** (`service/tests/obs/`, `service/tests/prompts/`)
- `test_redact.py`: keys (`apiKey`, `Authorization`, `x_token`) masked; `sk-ant-…`, `sk-…`, `Bearer …` masked inside longer strings; registered literal masked; nested lists/dicts; non-strings untouched.
- `test_logging.py`: configure into `tmp_path`, log with `extra={"event": "x.y", "detail": {"apiKey": "k"}}`, assert one JSON line with `event`, masked `detail.apiKey`; size roll-over to `.1.jsonl` with `max_mb` patched to a tiny value.
- `test_decisions.py`: record → row; same inputs within 24 h → same id, one row; different inputs → new row; `user_chose` same as result → False, no change; different → True, `overridden_to` set; idempotent second call → False.
- `test_feedback.py`: edit distance 0.0 for identical, > 0 for edits, diff text contains `-`/`+` lines; linking ids stored.
- `test_events.py`: `span` ok → started + ok rows, `duration_ms ≥ 0`; exception → failed row with `error` and redacted message, exception re-raised; `h.status = "partial"` honoured.
- `test_trace_payload.py`: write → read round trip; path under `traces/YYYY/MM/DD/`; read refuses `../` escapes.
- `test_retention.py`: fake files with old mtimes and dated names, llm_calls rows with payload paths → purge deletes and nulls exactly the expired ones; disk cap deletes oldest first.
- `tests/prompts/test_registry.py`:

```python
def test_every_prompt_module_has_a_spec():
    import career_os.prompts as pkg
    names = {m.name for m in pkgutil.iter_modules(pkg.__path__)}
    with_spec = {s.module.rsplit(".", 1)[1] for s in all_specs().values()}
    assert names - with_spec == set()


def test_lock_matches_specs():
    lock, problems = read_lock(), []
    for pid, spec in all_specs().items():
        cur = lock.get(pid)
        if cur is None:
            problems.append(f"{pid}: not in registry.lock.json; run `uv run career-os-prompts lock`")
        elif cur["version"] == spec.version and cur["hash"] != spec.hash:
            problems.append(f"{pid}: prompt text changed; bump PROMPT version in {spec.module}")
        elif cur["version"] != spec.version:
            problems.append(f"{pid}: version bumped; run `uv run career-os-prompts lock`")
    assert problems == []
```

- `test_rules_file_versions.py`: every `rules/*.json` has a 12-hex version; `rule_ref(rules, "gates.json")` format.
- `test_migration_005.py`: migrate a fresh db; insert via `ObsRepo` for each table; legacy backfill `UPDATE` works on a 004 db with one `llm_calls` row (build with the A1 `make_v4` approach inline; do not import A1's test module).

**Acceptance**
- `uv run pytest -q tests/obs tests/prompts` passes.
- Edit one word in `prompts/audit.py` without bumping its version: `uv run pytest -q tests/prompts` fails with "prompt text changed; bump PROMPT version in career_os.prompts.audit". Revert.
- `uv run career-os-prompts lock` on a clean tree changes nothing.

---

#### WP A3: Web scaffold, `shared/`, theme, router, Phase A types

| | |
|---|---|
| Wave | A-1 |
| Features | UI foundation for all screens; UX-D17 theme |
| Depends on | `main` |
| Size | ~700 (theme.css ~250 of it) |

**Owns**
- `web/` (new): `package.json`, `package-lock.json`, `tsconfig.json`, `vite.config.ts`, `vitest.config.ts` (or `test` block in vite config), `index.html`, `src/main.tsx`, `src/App.tsx`, `src/lib/{api.ts,useApi.ts,router.ts,toast.tsx}`, `src/ui/*.tsx`, `src/pages/Placeholder.tsx`, `src/test/setup.ts`, `src/**/*.test.tsx`
- `shared/` (new): `types/{index,common,core,platform,jobs,truth}.ts`, `http.ts`, `routes.ts`, `moves.ts`, `format.ts`, `theme.css`
- `extension/tsconfig.json`, `extension/vite.config.ts` (alias only), `extension/src/types.ts` (becomes a re-export), any extension file whose only change is an import path or the `LegacyContactStatus` rename (list them in the report)
- `.github/workflows/ci.yml` (add a `web` job mirroring `extension`)

**Reads**: TP ADR-0017/0020/0021, TP §4.1–4.4, `docs/design/career-os-demo.html` (CSS lines 1–400), `extension/src/types.ts`, `extension/src/messages.ts`, `extension/src/board/moves.ts`.

**Contracts**: TP §4.1 layout; `common.ts`, `platform.ts`, `jobs.ts`, `truth.ts` exactly as TP §4.2–4.4; `core.ts` = today's `extension/src/types.ts` with the TP §4.3 changes (`Column` + `offer`, `Source` additions, `JobSummary` new fields, `MoveBody` new fields) and `ContactStatus` renamed `LegacyContactStatus` (the new `ContactStatus` arrives with `people.ts` in Phase C). `routes.ts` exactly as TP ADR-0020 + the TP §4.2 route table.

**Instrumentation**: none.

**Steps**
1. Create `web/package.json` per TP ADR-0017. Resolve exact versions for `@fontsource/young-serif`, `@fontsource/atkinson-hyperlegible`, `@fontsource/ibm-plex-mono`, `@playwright/test` with `npm view <pkg> time --json` and pick the newest version published **at least 14 days ago**; write exact versions (no `^`). Record them in the WP report.
2. `web/vite.config.ts`:

```ts
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import { fileURLToPath } from "node:url";

const svc = "http://127.0.0.1:4317";
export default defineConfig({
  base: "/app/",
  plugins: [react()],
  resolve: { alias: { "@shared": fileURLToPath(new URL("../shared", import.meta.url)) } },
  server: {
    host: "127.0.0.1", port: 5173,
    proxy: { "^/(?!app/).*": { target: svc, changeOrigin: false } },
  },
  build: { outDir: "dist", emptyOutDir: true },
  test: { environment: "jsdom", setupFiles: ["src/test/setup.ts"], include: ["src/**/*.test.{ts,tsx}"] },
});
```

3. `shared/theme.css`: copy the demo's `:root` blocks (lines 13–36) verbatim, replacing `body[data-view="…"]` selectors with `body[data-section="…"]`. Then port these demo rules, renaming to the class names in TP ADR-0021 (keep values identical): logo, nav, status strip, `.panel`, buttons (`.btn`, primary, danger, press-in `:active` transform + shadow removal), chips, tags, stepper, queue rows, draft box, toast, inline confirm, progress (respect `prefers-reduced-motion`), tables (`.table-wrap{overflow-x:auto}`), phone tab bar and `@media (max-width: 600px)` rules from the demo, `.hl-title` highlighter stroke for light and dark, `.mono`, focus ring. Fonts via `--display`, `--sans`, `--mono` tokens.
4. `shared/routes.ts`: TP ADR-0020 code with full `parse()` and `href()` implementing the TP §4.2 route table. Export `SECTIONS = ["today","jobs","people","interviews","insights","memory"] as const` and `SECTION_LABEL`.
5. `shared/http.ts`: move `ApiReply`, `OFFLINE_MESSAGE`, `errorText` from `extension/src/messages.ts` (the extension re-imports them from `@shared/http`); add `errorCode(e): ErrorCode | null` parsing `{"code": …}` from the `"<status>: <body>"` message format.
6. `shared/format.ts`: `money(usd)` → `$0.30` (2 decimals, 4 when < 0.01); `ago(iso, now?)` → `"3 h ago"`, `"2 days ago"`, `"Never"` for null; `dayShort(iso)` → `"Tue 10 Nov"`; `minutes(n)` → `"about 25 minutes"`; `fresh(postedAt, hours=24)`.
7. `web/src/lib/api.ts`:

```ts
export class ApiError extends Error {
  constructor(public status: number, message: string, public code: ErrorCode | null, public body: unknown) { super(message); }
}

async function call<T>(method: string, path: string, body?: unknown): Promise<T> {
  let res: Response;
  try {
    res = await fetch(path, {
      method,
      credentials: "same-origin",
      headers: { "content-type": "application/json", "x-twin": "1" },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new ApiError(0, OFFLINE_MESSAGE, null, null);
  }
  if (res.status === 204) return undefined as T;
  const text = await res.text();
  const json = text ? JSON.parse(text) : null;
  if (!res.ok) {
    const detail = typeof json?.detail === "string" ? json.detail : `${res.status}: ${text}`;
    throw new ApiError(res.status, detail, json?.code ?? null, json);
  }
  return json as T;
}

export const apiGet = <T,>(path: string) => call<T>("GET", path);
export const apiSend = <T,>(method: "POST" | "PATCH" | "PUT" | "DELETE", path: string, body?: unknown) => call<T>(method, path, body);
```

8. `useApi.ts` per TP ADR-0020 (stops polling while `document.hidden`; `reload()` returns a promise; keeps last data on error). `router.ts`: `useRoute()` via `useSyncExternalStore` on `popstate` + a custom `twin:navigate` event; `navigate(href)`; `<Link to={route}>` that prevents default and calls `navigate`. `toast.tsx`: `ToastProvider` + `useToast()` → `toast(text, section?)`, 2.4 s, bottom centre.
9. `web/src/ui/`: `Panel`, `Button` (`variant: "default"|"primary"|"danger"`, `busy`), `Chip` (`tone`), `Tag` (`type: TodayTag-like string`), `Stepper` (`steps: {key,label,state}[]`, `onPick`), `DraftBox` (`text`, `limit?`, `unit: "characters"|"words"`, `note`, `onCopy`), `InlineConfirm`, `Progress`, `Empty`, `Skeleton`. Each with a tiny Vitest render test.
10. `App.tsx`: theme on mount (`localStorage["twin.theme"]` read in `try/catch`), `document.body.dataset.section = SECTION_OF[route.name]`, route switch rendering `<Placeholder title=…/>` for every route (feature WPs replace them). A3 does **not** build the header/nav (A7 does); render a minimal `<main>`.
11. `extension/src/types.ts` → `export * from "@shared/types";`. Update extension `tsconfig.json`/`vite.config.ts` with the alias. Fix extension compile errors caused only by the move (imports, `LegacyContactStatus`). `npm run build` in `extension/` must still emit the same entries.
12. CI: add the `web` job (Node 22, `npm ci`, `npm run build`, `npm run typecheck`, `npm test`), `working-directory: web`.

**Tests**: `shared/routes.test.ts` (in `web/src/` so Vitest picks it up: every row of the TP route table parses and round-trips through `href`), `format.test.ts`, `api.test.ts` (mock `fetch`: 204, 409 with code, network error → OFFLINE_MESSAGE), UI component smoke tests, extension tests unchanged and green.

**Acceptance**
- `cd web && npm run build` creates `web/dist/index.html` with asset URLs under `/app/assets/`.
- `npm run dev` in `web/` and open `http://127.0.0.1:5173/app/jobs/12/prepare`: the placeholder shows "Job 12 · prepare"; the System/Light/Dark preference persists across reloads (set `localStorage["twin.theme"]="dark"` by hand for now).
- The extension still builds and its 46 tests pass.

---

#### WP A4: API platform

| | |
|---|---|
| Wave | A-2 |
| Features | TOD-4 (status), spend estimates (principle 6), OBS-3 copy signal, OBS-5 logging wiring, ADR-0018/0019 |
| Depends on | A1, A2, A3 merged |
| Size | ~550 |

**Owns**
- `service/src/career_os/app.py`
- `service/src/career_os/api/errors.py` (new), `api/webapp.py` (new), `api/auth.py`, `api/status.py` (new), `api/estimate.py` (new), `api/signals.py` (new), `api/tasks.py` (new: `GET /tasks`, `GET /tasks/{id}` returning `404` for any id until Phase B creates the table; see step 6)
- `service/src/career_os/domain/contracts/__init__.py` (new), `domain/contracts/platform.py` (new)
- `service/src/career_os/db/repos/platform.py` (new)
- `service/tests/api/test_webapp.py`, `test_auth_cookie.py`, `test_status.py`, `test_estimate.py`, `test_signals.py`, `test_errors.py` (new); `service/tests/api/openapi.snapshot.json` (regenerate)

**Reads**: TP ADR-0018/0019/0027, TP §4.0, §4.2; `obs/*`; `rules/pricing.json`.

**Contracts**: TP §4.0.4 `ApiError`; §4.2 `StatusOut`, `EstimateAction`, `EstimateOut`, `TaskOut`, `TaskList`, `CopySignal`; `typicalTokens` in `rules/pricing.json` is **added by A5** (this WP reads it with a fallback when absent: `basis = "typical"` uses a built-in default table identical to TP §4.2 so the endpoint works before A5 merges).

**Instrumentation**: `F:copied` in `/signals/copy`; logging configured once in `create_app` via `obs.logging.configure(cfg.data_dir, cfg.token)`.

**Steps**
1. `api/errors.py` per TP §4.0.4; `install(app)` in `create_app`.
2. `api/auth.py` per TP ADR-0019 (keep the function name `require_token`).
3. `api/webapp.py` per TP ADR-0018. Mount **without** the token dependency, before the protected routers.
4. `domain/contracts/platform.py`: Pydantic models with the exact TS names/fields of TP §4.2 (`StatusOut` with nested `AgentOut`, `SpendOut`, `ScanOut` models; field names `agent`, `spend`, `scan`, `nothingSent: Literal[True] = True`).
5. `db/repos/platform.py` `PlatformRepo`: `agent_state() -> tuple[str, str | None]` (implements the TP §4.2 first-match rule with `SELECT … FROM jobs WHERE processing_status IN ('generating','screening') ORDER BY updated_at DESC LIMIT 1`; the `worker_tasks` checks run only if that table exists: `SELECT name FROM sqlite_master WHERE type='table' AND name='worker_tasks'`); `prompt_mean_cost(prompt_id, n=20) -> float | None` (`SELECT AVG(cost_usd) FROM (SELECT cost_usd FROM llm_calls WHERE prompt_id=? AND status='ok' ORDER BY at DESC LIMIT ?)`); `copy_target(target_type, target_id) -> tuple[str, int | None] | None` (draft text + llm_call_id; for Phase A only `cover_letter`/`job_question`/`contact_step`/`followup` tables may not exist → return None → 404).
6. `api/status.py`, `api/estimate.py`, `api/signals.py`, `api/tasks.py`:
   - `GET /status`: spend from `repo.month_spend()` + cap setting; scan block all null/false (Phase B fills by editing this file in WP B4).
   - `GET /estimate`: `action → prompt ids` mapping of TP §4.2; per id: history mean if ≥ 3 ok calls, else typical tokens × price of the model configured for the id's group (`screening`→screening, `research`→research, `kit`→kit, `resume|fit_edit`→resume, `audit|score`→audit, others→outreach); `usd = perItemUsd × count`, rounded to 4 places; `basis = "history"` only if every id used history.
   - `POST /signals/copy`: look up target; `obs.feedback.record(kind="copied", llm_call_id=…, subject_type=…, subject_id=target_id, before=draft, after=text)`; 204.
   - `GET /tasks*`: if `worker_tasks` doesn't exist, list → `{"tasks": []}`, get → 404.
7. `app.py`: call `configure` from `obs.logging`, install errors, include `webapp.router` (no auth), then the protected list adding `status`, `estimate`, `signals`, `tasks`.
8. Regenerate the OpenAPI snapshot.

**Tests**
- `test_webapp.py`: no `web/dist` → 200 "not built" HTML + `set-cookie: twin_session=…; HttpOnly; Path=/; SameSite=strict`; with a temp `dist` (monkeypatch `cfg.repo` to a temp dir containing `web/dist/index.html` and `web/dist/assets/a.js`) → index for `/app/jobs/3`, file for `/app/assets/a.js`; `Host: evil.example` → 403; path traversal `/app/../pyproject.toml` → index, not the file.
- `test_auth_cookie.py`: cookie GET → 200; cookie POST without `X-Twin` → 403; with → passes auth; wrong cookie → 401; Bearer still works.
- `test_status.py`: idle; a `generating` job → `building` with company in detail; spend numbers.
- `test_estimate.py`: no history → typical; 3 fake ok calls at $0.02 → history $0.02; `count=5` multiplies; unknown action → 422.
- `test_signals.py`: unknown target → 404 (Phase A); a monkeypatched `copy_target` returning ("draft", 7) → a `feedback_events` row with `kind='copied'`, `llm_call_id=7`, `edit_distance` set.
- `test_errors.py`: a route raising `ApiError(409, "x", "stale")` → body `{"detail":"x","code":"stale"}`.
- Logging: after a request, `data/logs/<today>.jsonl` exists when an error is logged (call a route that logs a warning).

**Acceptance**
- Start the service, open `http://127.0.0.1:4317/app/` → "The web UI is not built yet" (or the placeholder app if `web/dist` exists); devtools shows the `twin_session` cookie.
- `curl -H "Authorization: Bearer <token>" "http://127.0.0.1:4317/estimate?action=tailor"` returns a JSON estimate.
- `data/logs/` gets a file the first time something logs.

---

#### WP A5: LLM tracing, six model groups, fake provider

| | |
|---|---|
| Wave | A-2 |
| Features | OBS-1, OBS-2 (use), SET-1 (groups), ADR-0036 fake provider |
| Depends on | A1, A2 merged |
| Size | ~700 |

**Owns**
- `service/src/career_os/llm/client.py`, `llm/providers/anthropic_provider.py`, `llm/providers/openai_provider.py`, `llm/providers/fake_provider.py` (new)
- `service/src/career_os/worker/generate.py`, `worker/screen.py`, `worker/resume_edit.py`, `worker/steps.py`
- `service/src/career_os/domain/settings.py`, `api/settings.py`, `api/resume.py` (only `llm_for` if needed)
- `service/src/career_os/db/repo.py` (only: `ensure_default_settings`, delete `insert_llm_call` once unused)
- `rules/pricing.json` (add `"fake"` model and `typicalTokens`), `service/src/career_os/rules.py` (`Pricing.typicalTokens: dict[str, dict[str, int]] = {}`, `ModelPrice` unchanged)
- `service/tests/llm/**`, `service/tests/worker/**` (update for new signatures), `service/tests/obs/test_no_secrets.py` (new, TP ADR-0034 test), `service/tests/test_layering.py` (rules 5–7), `service/tests/fixtures/fake_llm/*.json` (new), `scripts/make_fake_llm_fixtures.py` (new)
- `service/tests/api/test_settings_api.py`, `extension/src/options/Models.tsx` + `models.test.tsx` (only to keep the extension Options page working with six groups until A14 removes it; minimal change: render the six groups)

**Reads**: TP ADR-0023/0029/0030/0036, TP §3.6, `obs/*`, `domain/decision.py`.

**Contracts**: `Llm.structured/research` signatures and `Traced` (TP ADR-0029); `Subject`; settings keys and defaults (TP §3.6, Phase A rows).

**Instrumentation**
- Every provider call → one `llm_calls` row via `ObsRepo.insert_llm_call`, payload file via `obs.trace.write_payload`, `prompt_versions` upsert (drift → `obs.events.emit(src, "worker", "prompt_hash_drift", "failed", detail={…})`).
- `worker/steps.py`: `run_guarded` wraps the body in `obs.events.span(repo, "worker", ctx.kind, subject_type="job", subject_id=ctx.job_id)`; paused (cap) → span status `partial` with `detail.reason = "spend_cap"`.
- `worker/screen.py`: after routing, `obs.decisions.record(repo, Decision(kind="routing", subject_type="job", subject_id=job_id, inputs={fitTotal, fitHigh, gates, passCutoff, reviewBandFloor}, rule_ref=rule_ref(rules,"scoring.json"), result={"to": route.to, "reason": route.reason}, result_key=route.to))`. `api/jobs.py` actions that contradict routing (`approve`, `rescreen`, `override`) record `O:routing` **in WP A8** (A8 owns `api/jobs.py`).
- `worker/generate.py` finalize: `F:resume_score` (`detail={"total":…, "threshold":…}`, `run_uid`, `llm_call_id` of the score call); after Stage 0: `F:truth_fail` with `detail={"lines": failures}` when the first audit fails (before the fix pass) and again if the run ends `needs_attention` for truth.
- `api/resume.py` regenerate → `F:regenerated` with `subject` job (**A5 owns `api/resume.py`**).

**Steps**
1. `rules/pricing.json`: add `"fake": {"input": 0, "output": 0, "cacheRead": 0, "cacheWrite5m": 0}` under `models` and the `typicalTokens` block of TP §4.2. `rules.py`: `Pricing.typicalTokens`.
2. `domain/settings.py`:

```python
PROVIDERS = ("anthropic", "openai", "fake")
GROUPS = ("screening", "research", "kit", "resume", "audit", "outreach")
INT_KEYS = ("fit.passCutoff", "fit.reviewBandFloor", "resume.sendThreshold", "verdict.freshPostingHours",
            "obs.payloadRetentionDays", "obs.logRetentionDays", "obs.eventsRetentionDays", "obs.logMaxMb",
            "obs.maxDiskMb", "insights.minGroupSize")
BOOL_KEYS = ("twin.gitCommit", "ui.underTheHood", "dev.enabled")
EDITABLE = (*INT_KEYS, *BOOL_KEYS, "spend.monthlyCapUsd", "twin.root",
            *(f"{p}.{g}" for p in ("provider", "model", "effort") for g in GROUPS))
RANGES = {"obs.payloadRetentionDays": (1, 3650), "obs.logRetentionDays": (1, 3650),
          "obs.eventsRetentionDays": (1, 3650), "obs.logMaxMb": (1, 1000), "obs.maxDiskMb": (50, 100000),
          "insights.minGroupSize": (1, 1000)}


def provider_of(model: str) -> str:
    if model == "fake":
        return "fake"
    return "anthropic" if model.startswith("claude-") else "openai"
```

   `validate_settings(s, priced, allow_fake: bool)`: existing checks + ranges + bools in {"true","false"} + `twin.root` (empty allowed; else must exist and contain `02_Resume_System/Master_Resume.md`, message "twin.root must be your Twin folder (it should contain 02_Resume_System/Master_Resume.md).") + provider `fake` only when `allow_fake` (from `os.environ.get("CAREER_OS_ALLOW_FAKE") == "1"`, passed in by the API layer, never read inside `domain/`).
3. `db/repo.py ensure_default_settings`: replace the 4 provider/model/effort lines with six groups using TP §3.6 defaults; cap default `15`; add `twin.root` (from `os.environ.get("TWIN_ROOT", "")`), `twin.gitCommit=true`, `ui.underTheHood=false`, `dev.enabled=false`, `obs.*`, `insights.minGroupSize=20`. (`INSERT OR IGNORE` keeps live values.)
4. `api/settings.py`: `EDITABLE` from `domain/settings`; pass `allow_fake`; `models_by_provider` includes `"fake"` only when allowed.
5. `llm/client.py`: rewrite per TP ADR-0029. Structure:

```python
@dataclass(frozen=True)
class Subject:
    type: SubjectType
    id: int | None = None


@dataclass(frozen=True)
class Traced(Generic[T]):
    value: T
    llm_call_id: int


RETRY_DELAYS = (2.0, 8.0)
_RETRYABLE = re.compile(r"\b(429|5\d\d|overloaded|timed? ?out|timeout)\b", re.I)


class Llm:
    def __init__(self, repo, pricing: Pricing, settings_fn, data_dir: Path | None = None, sleep=time.sleep):
        self.repo, self.pricing, self.settings, self.sleep = repo, pricing, settings_fn, sleep
        self.data_dir = data_dir or repo.db_path.parent
        self._providers: dict[str, LlmProvider] = {}

    def structured(self, *, group, prompt, subject, run_uid, system_text, user, schema,
                   twin_hashes=None, pipeline_run_id=None, max_tokens=16000) -> Traced:
        def call(p, model, effort):
            return p.structured(model=model, effort=effort, system_text=system_text, user=user,
                                schema=schema, max_tokens=max_tokens)
        return self._invoke(group, prompt, subject, run_uid, pipeline_run_id, twin_hashes,
                            {"system": system_text, "user": user, "schema": schema.__name__}, call)

    def research(self, *, prompt, subject, run_uid, user, pipeline_run_id=None) -> Traced:
        def call(p, model, effort):
            return p.research(model=model, effort=effort, user=user)
        return self._invoke("research", prompt, subject, run_uid, pipeline_run_id, None,
                            {"system": None, "user": user, "schema": "ResearchResult"}, call)

    def _invoke(self, group, prompt, subject, run_uid, pipeline_run_id, twin_hashes, envelope, call) -> Traced:
        s = self.settings()
        provider, model, effort = s[f"provider.{group}"], s[f"model.{group}"], s[f"effort.{group}"]
        if model not in self.pricing.models:
            raise RuntimeError(f"No price for {model} in rules/pricing.json; add it before using this model")
        base = dict(group=group, prompt=prompt, subject=subject, run_uid=run_uid, run_id=pipeline_run_id,
                    provider=provider, model=model, effort=effort, twin_hashes=twin_hashes)
        cap = float(s["spend.monthlyCapUsd"])
        if self.repo.month_spend_usd() >= cap:
            self._record(**base, usage=None, status="cap_blocked", error=None, latency=None, retries=0,
                         stop=None, envelope=envelope, response=None)
            raise SpendCapReached(f"Monthly cap ${cap:.2f} reached")
        retries, t0 = 0, time.monotonic()
        while True:
            try:
                parsed, usage, stop = call(self._provider(provider), model, effort)
                break
            except ProviderUnavailable as e:
                if retries < len(RETRY_DELAYS) and _RETRYABLE.search(str(e)):
                    self.sleep(RETRY_DELAYS[retries])
                    retries += 1
                    continue
                self._record(**base, usage=None, status="error", error=str(e), latency=_ms(t0),
                             retries=retries, stop=None, envelope=envelope, response=None)
                raise
            except ModelRefused as e:
                self._record(**base, usage=e.usage, status="refused", error=str(e), latency=_ms(t0),
                             retries=retries, stop=None, envelope=envelope, response=None)
                raise type(e)(f"{prompt.id}: {e}", e.usage) from e
            except ApiKeyMissing:
                raise                       # nothing was sent; no row
            except LlmError as e:
                self._record(**base, usage=e.usage, status="error", error=str(e), latency=_ms(t0),
                             retries=retries, stop=None, envelope=envelope, response=None)
                raise type(e)(f"{prompt.id}: {e}", e.usage) from e
            except ValidationError as e:
                self._record(**base, usage=None, status="schema_error", error=f"{e.error_count()} errors",
                             latency=_ms(t0), retries=retries, stop=None, envelope=envelope, response=None)
                raise LlmError(f"{prompt.id}: response did not match schema") from e
        response = parsed.model_dump(mode="json") if isinstance(parsed, BaseModel) else asdict(parsed)
        call_id = self._record(**base, usage=usage, status="ok", error=None, latency=_ms(t0), retries=retries,
                               stop=stop, envelope=envelope, response=response)
        return Traced(parsed, call_id)
```

   `_record(...)` computes cost exactly like today's `record()` (zero when `usage is None`), writes the payload (`{**envelope, "response": response, "error": error}`) with a new `call_uid`, inserts the `LlmCallRow` (`purpose = prompt.id`, `prompt_version = prompt.version`, `prompt_hash = prompt.hash`, `subject_type/id`, `twin_hashes = json.dumps(twin_hashes) if twin_hashes else None`), upserts `prompt_versions` (compare the returned hash; on drift emit the event), and returns the row id. Keep `SpendCapReached`, `LlmError`, `ModelRefused`, `ApiKeyMissing`, `ProviderUnavailable` class names. Delete the old `record()` and `guard_spend()` once no caller remains (search the codebase).
6. Providers: construct SDK clients with `max_retries=0` (Anthropic: `anthropic.Anthropic(max_retries=0)`; OpenAI: `OpenAI(max_retries=0)`); make sure their `ProviderUnavailable` messages include the HTTP status code (they already format `"Anthropic error 529: overloaded"`; verify for OpenAI). `fake_provider.py`:

```python
class FakeProvider:
    """Deterministic provider for e2e and smoke runs (TP ADR-0036). Allowed only with CAREER_OS_ALLOW_FAKE=1."""
    name = "fake"
    USAGE = Usage(input_tokens=1000, output_tokens=200)

    def __init__(self, folder: Path | None = None):
        if os.environ.get("CAREER_OS_ALLOW_FAKE") != "1":
            raise ApiKeyMissing("The fake model provider is only for tests (set CAREER_OS_ALLOW_FAKE=1).")
        self.folder = folder or Path(__file__).resolve().parents[4] / "tests" / "fixtures" / "fake_llm"

    def structured(self, *, model, effort, system_text, user, schema, max_tokens):
        data = json.loads((self.folder / f"{schema.__name__}.json").read_text(encoding="utf-8"))
        return schema.model_validate(data), self.USAGE, "end_turn"

    def research(self, *, model, effort, user):
        data = json.loads((self.folder / "ResearchResult.json").read_text(encoding="utf-8"))
        return ResearchResult(data["text"], [tuple(c) for c in data["citations"]]), self.USAGE, "end_turn"
```

   `Llm._provider("fake")` returns `FakeProvider()`.
7. `scripts/make_fake_llm_fixtures.py`: imports `service/tests/worker/gen_data.py` builders and writes one JSON per schema used by screening and a full successful generation for the synthetic profile (`ScreeningResult`, `ResearchResult`, `KitResult`, `ResumeResult`, `ResumeFix`, the audit schema, `FitEdit`, the scoring schema). Run it; commit the JSON. If a generation with the fake provider cannot pass Stage 0 because outputs depend on the request, STOP and report (the fixtures must be static).
8. Call sites: replace every `llm.structured(step=…, run_id=…, purpose=…, …)` and `llm.research(...)` with the new signature. Mapping:

| File / function | group | prompt |
|---|---|---|
| `screen.py` screening | `screening` | `prompts.screening.PROMPT` |
| `generate.py research_step` | (research) | `prompts.research.PROMPT` |
| `kit_step` | `kit` | `prompts.kit.PROMPT` |
| `resume_step` | `resume` | `prompts.resume.PROMPT` |
| `audit_step` | `audit` | `prompts.audit.PROMPT` |
| `fix_step` (purpose `truth_fix`) | `resume` | `prompts.fix.PROMPT_TRUTH_FIX` |
| `fix_step` (purpose `autofix`) | `resume` | `prompts.fix.PROMPT_AUTOFIX` |
| `fit_step ask` | `resume` | `prompts.fit_edit.PROMPT` |
| `score_step` | `audit` | `prompts.scoring.PROMPT` |
| `regenerate_section` | `resume` | `prompts.regenerate.PROMPT` |
| `resume_edit.py` audit | `audit` | `prompts.audit.PROMPT` |
| `resume_edit.py` score | `audit` | `prompts.scoring.PROMPT` |

   `subject = Subject("job", job_id)`; `run_uid` = `pipeline_runs.run_uid`, set at run start. Add `Repo.set_run_uid(run_id, uid)` (in `db/repo.py`, A5 owns) and call it in `run_generation`/`run_screening` right after the run starts; `RunContext` gains `run_uid` and `kind`. Each step stores `.value` where it used to store the parsed model; keep the `llm_call_id` for the score call (step 9). `twin_hashes` = the `opened` dict from `ground_truth_system` (store it on `Gen` as `g.opened`).
   `resume_edit.py`: a manual edit is its own run: `run_uid = new_run_uid()`, `pipeline_run_id=None`.
9. Instrumentation listed above. Fix ADR-0023 mapping drift: TP lists `fix` under resume and `truth_fix` under audit; **use this WP's table** (truth_fix → resume). (TP is corrected by A14.)
10. `test_layering.py`: add rules 5, 6, 7 (TP §2.3). Rule 6 implementation:

```python
def test_rule_6_providers_called_only_in_invoke() -> None:
    tree = MODULES["career_os.llm.client"]
    bad = []
    for fn in ast.walk(tree):
        if not isinstance(fn, ast.FunctionDef) or fn.name == "_invoke":
            continue
        for node in ast.walk(fn):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) \
                    and node.func.attr in {"structured", "research"} \
                    and isinstance(node.func.value, ast.Call) \
                    and getattr(node.func.value.func, "attr", "") == "_provider":
                bad.append(f"{fn.name} calls a provider directly")
    # nested `call` closures inside structured()/research() are allowed only when invoked through _invoke:
    assert bad == []
```

   (The closures `call(p, …)` call `p.structured`, not `self._provider(...).structured`, so they pass; `_invoke` is the only place `self._provider(` appears: add `assert source.count("self._provider(") == 1`.)
   Rule 7: only `bridge/runner.py`, `latex/compile.py`, `latex/verify_toolchain.py`, `twin_write.py` may import `subprocess`; no module except `bridge/runner.py` may contain the string literal `"node"` in a subprocess argument (approximate: string constant `"node"` anywhere outside `bridge/`).

**Tests**
- `tests/llm/test_client_trace.py`: with a stub provider: ok call → row with every column filled (`prompt_id`, `prompt_version`, `prompt_hash`, `run_uid`, `settings_group`, `effort`, `latency_ms`, `status='ok'`, `subject_type`, `payload_path`), payload file readable and redacted (put `sk-ant-ABCDEFGHIJKLMNOP` in the user text and assert it is masked in the file); 529 twice then ok → `retries=2`, sleep called with 2.0 and 8.0 (inject `sleep`); 400 error → no retry, `status='error'` row, exception raised; refusal → `refused`; schema error → `schema_error`; cap reached → `cap_blocked` row with cost 0 and `SpendCapReached`; `ApiKeyMissing` → no row.
- `tests/llm/test_fake_provider.py`: refuses without env; with env returns fixtures; a full `run_generation` with the fake provider and the synthetic profile reaches `ready` (or the documented status) and writes one `llm_calls` row per step, all sharing one `run_uid`.
- `tests/worker/*`: update for new signatures; add `test_trace_coverage.py`: run screening + generation with the existing `GenStub`; assert `count(GenStub calls) == count(llm_calls rows)` and no row has a null `prompt_id`, `prompt_version` or `run_uid`.
- `tests/worker/test_routing_decision.py`: screening records one `routing` decision with `rule_ref` like `scoring.json@…`.
- `tests/worker/test_feedback_finalize.py`: a finalize records `resume_score`; a truth failure records `truth_fail` with the lines.
- `tests/test_layering.py`: rules 5–7 pass; a temporary module calling a provider directly would fail (assert the detector on a synthetic AST string).
- `tests/api/test_settings_api.py`: six groups; fake rejected without env; ranges; `twin.root` validation.

**Acceptance**
- With the service running on the live DB (OpenAI configured), screen one real job: `SELECT prompt_id, prompt_version, settings_group, status, latency_ms, run_uid FROM llm_calls ORDER BY id DESC LIMIT 1` shows `screening | 1 | screening | ok | <n> | <hex>`, and `data/traces/<today>/…json.gz` exists.
- Settings › Models (extension Options for now) shows six groups with your OpenAI models preserved.
- Edit any prompt text without bumping its version → `pytest tests/prompts` fails.

---

#### WP A6: Twin direct read and write-back, housekeeping

| | |
|---|---|
| Wave | A-2 |
| Features | MEM-1 base (read Twin directly), PRE-3/MEM-3 base (`twin_write`), OBS retention schedule |
| Depends on | A1, A2 merged |
| Size | ~600 (+ fixture files) |

**Owns**
- `service/src/career_os/twin_paths.py` (new), `twin_write.py` (new), `profile.py`, `config.py`
- `service/src/career_os/db/repos/twin.py` (new: `TwinRepo`)
- `service/src/career_os/api/health.py`
- `service/src/career_os/worker/loop.py`, `worker/schedule.py` (new, housekeeping only in Phase A), `worker/housekeeping.py` (new)
- `scripts/import_twin.py` (delete), `.env.example`
- `service/tests/fixtures/twin/**` (new: the synthetic profile re-laid-out as a Twin folder), `service/tests/test_profile.py`, `service/tests/twin/**` (new), `service/tests/worker/test_schedule.py`, `test_housekeeping.py` (new), `service/tests/conftest.py` (add `twin_root` to the `cfg` fixture)
- `service/tests/api/openapi.snapshot.json` (regenerate: `Health` changed; A4 also regenerates in this wave, so A6 merges after A4 and regenerates after `git merge main`)

**Reads**: TP ADR-0022, ADR-0026, ADR-0034; `obs/retention.py`, `obs/events.py`.

**Contracts**: `TWIN_FILES`, `TWIN_DIRS`, `APP_FILES` exactly as TP ADR-0022 (with PL-D13 paths); `TwinWrite`, `TwinWriteResult`, `StaleTwinFile`, `write()`; `Health.twin` (TP §4.2).

**Instrumentation**: `twin_write.write()` callers record `E:twin.write` (this WP adds a convenience `write_and_log(src, root, w) -> (TwinWriteResult, change_id)` that inserts the `twin_changes` row **and** emits the event, so feature WPs make one call); housekeeping runs in `span(src, "housekeeping", "daily")` with the purge counts in `detail`.

**Steps**
1. Build `tests/fixtures/twin/` from `tests/fixtures/profile/` using the Twin layout (paths of `TWIN_FILES`): `ground_truth/Master_Resume.md` → `02_Resume_System/Master_Resume.md`, `role_variants/*` → `02_Resume_System/Role_Variants/*`, `gold_resumes/*` → `02_Resume_System/Gold_Resumes/*`, `rules/candidate_archetype.md` → `01_Profile/candidate_archetype.md`, `rules/Resume_*` → `02_Resume_System/`, `networking/*` → `06_Networking/`, plus an empty `02_Resume_System/General_Resume/Alex_Example_General_Resume.pdf` (a 1-page PDF generated once with pdflatex from the fixture template; commit the PDF; it is synthetic). Keep `tests/fixtures/profile/settings.json` where it is (candidate settings still come from `profile/settings.json`).
2. `twin_paths.py` per TP ADR-0022 plus:

```python
def lane_path(file_name: str) -> str:
    return f"02_Resume_System/Role_Variants/{file_name}"


def resolve(root: Path, rel: str) -> Path:
    p = (root / rel).resolve()
    if root.resolve() not in p.parents and p != root.resolve():
        raise ValueError(f"{rel} is outside the Twin folder")
    return p
```

3. `profile.py`: when `twin_root` is given, read every file from Twin paths (`LoadedFile.rel_path` = the Twin-relative path, e.g. `02_Resume_System/Master_Resume.md`), `settings.json` still from `root` (the `profile/` folder). When `twin_root` is None, keep today's behaviour (so tests that still pass a profile copy work). Error messages: `"Twin file 02_Resume_System/Master_Resume.md is missing. Check Settings › Twin folder."`.
   **Fact files keys change** from `ground_truth/...` to Twin paths. Search for hard-coded `ground_truth/` strings in `service/src` (e.g. claims' `sourceFile` prompts, tests): the prompts tell the model to cite `<file path=…>` values, so they follow automatically; fix any code that compares against literal `ground_truth/` paths **only if inside A6's files**; otherwise STOP and report the location.
4. `config.py`: `load_config()` sets `twin_root` from env `TWIN_ROOT`; `create_app` (A4 owns `app.py`, so **do not edit it**) must later prefer the DB setting: instead, add `def effective_twin_root(cfg, settings: dict[str, str]) -> Path | None` in `twin_paths.py`, and use it in `worker/loop.py` when building the per-unit `cfg` (`dataclasses.replace(cfg, twin_root=…)`) before calling `run_screening`/`run_generation`. API paths that load the profile (`api/resume.py` → `apply_manual_edit`) get it in A5? **No**: A5 owns `api/resume.py`; A6 adds `twin_paths.effective_twin_root` and A8/A9 (wave A-3) wire it into the API routes they own. Document this in the WP report.
5. `twin_write.py` per TP ADR-0022 with the git step. Use `subprocess.run(["git", "-C", str(root), …], capture_output=True, text=True, timeout=20, creationflags=CREATE_NO_WINDOW)`. Read `twin.gitCommit` from a parameter (`commit: bool`), not from the DB.

```python
def write_and_log(src, root: Path, w: TwinWrite, *, commit: bool) -> tuple[TwinWriteResult, int]:
    with events.span(src, "twin", "write", subject_type="job" if w.job_id else None, subject_id=w.job_id) as h:
        before = _read_or_none(resolve(root, w.rel_path))
        result = write(root, w, commit=commit)
        change_id = TwinRepo(src).insert_change(path=w.rel_path, source=w.source, section=w.section,
                                                summary=w.summary, before_sha=_sha(before), after_sha=result.after_sha,
                                                diff=_diff(before or "", w.new_text), job_id=w.job_id,
                                                git_commit=result.git_commit, git_status=result.git_status)
        h.detail.update(path=w.rel_path, git=result.git_status)
    return result, change_id
```

   `TwinRepo` lives in `db/repos/twin.py` (A6 owns; add to the Owns list) with `insert_change`, `changes_for(path, limit)`, `recent(limit)`.
6. `api/health.py`: add the `twin` block (`ok` when the root resolves and `Master_Resume.md` exists; `gitRepo` from `git -C root rev-parse --is-inside-work-tree` with a 5 s timeout; `detail` plain sentence); `node`, `careerOps` blocks with `ok: false` placeholders; `web.built` = `cfg.repo / "web/dist/index.html"` exists. Keep existing fields.
7. `worker/schedule.py` with `due_actions()` exactly as TP ADR-0026 but **only the housekeeping part active** (scan slots return nothing until B4 changes the file; keep the code path behind `if settings.get("scan.times")` which is absent in Phase A). `LastRuns.housekeeping_at` comes from the latest `pipeline_events` row with `source='housekeeping' AND kind='daily' AND status='ok'`.
8. `worker/housekeeping.py`: `run_daily(cfg, repo)` → `span(..., "housekeeping", "daily")` → `obs.retention.purge(...)`. Add `if __name__ == "__main__":` that loads config, migrates and calls `run_daily` once (manual check: `uv run python -m career_os.worker.housekeeping`).
9. `worker/loop.py`: add the `housekeeping` lane: every loop tick call `schedule.due_actions(datetime.now().astimezone(), repo.settings(), last_runs(repo))`; for a housekeeping request, run `run_daily` in `asyncio.to_thread` if the lane is free. Build per-unit `cfg` with `effective_twin_root`.
10. Delete `scripts/import_twin.py`; update `.env.example` comment for `TWIN_ROOT`: "Absolute path to the Twin folder. Read at run time (Settings › Twin folder overrides it)."
11. `tests/conftest.py`: `cfg` fixture sets `twin_root=FIXTURES / "twin"` (copied into `tmp_path / "twin"` so writes don't touch the repo). Run the full suite; fix failures caused by path keys inside A6-owned files; anything else → STOP.

**Tests**
- `tests/twin/test_paths.py`: resolve refuses `../`; `effective_twin_root` prefers a non-empty `twin.root` setting.
- `tests/twin/test_write.py`: stale `base_sha` → `StaleTwinFile`; new file; CRLF source normalised; `PermissionError` on the first two `os.replace` calls (monkeypatch) → succeeds on the third; git: init a temp repo, write → `committed` with a commit whose message starts `twin(app): `; a file with local edits → `not_committed_local_edits`, file still written; non-repo folder → `not_a_repo`; `write_and_log` inserts a `twin_changes` row and a `twin.write` ok event.
- `tests/test_profile.py`: loading from the Twin fixture gives the same file texts as the old profile fixture; rel paths are Twin paths; missing master → plain-sentence error.
- `tests/worker/test_schedule.py`: housekeeping due at 03:00, not before; once per day; caught up after a gap.
- `tests/worker/test_housekeeping.py`: run_daily emits a span and calls purge.

**Acceptance**
- Edit a word in your real `Twin/02_Resume_System/Master_Resume.md`, screen a job: `pipeline_runs.profile_hashes` of the new run contains the new sha for `02_Resume_System/Master_Resume.md` (no import step).
- `GET /health` shows `"twin": {"ok": true, "gitRepo": true, …}`.
- `cd service; uv run python -m career_os.worker.housekeeping` prints the purge counts, and `SELECT source, kind, status FROM pipeline_events ORDER BY id DESC LIMIT 2` shows `housekeeping | daily | ok`.

---

#### WP A7: App shell, Settings page, Playwright harness, fake service runner

| | |
|---|---|
| Wave | A-3 |
| Features | Header, nav, status strip (TOD-4), theme switch (UX-D17), phone tab bar (UI §7), SET-1, SET-3 (Twin folder, Under the hood), developer toggle + retention |
| Depends on | A3, A4, A5, A6 merged |
| Size | ~700 |

**Owns**
- `web/src/App.tsx`, `web/src/shell/**` (new), `web/src/ui/Hood.tsx` (new), `web/src/lib/settings.tsx` (new: `SettingsProvider`, `useSettings()`)
- **Section page files, all created as placeholders here** (later WPs own and replace them; App.tsx never changes again):
  `web/src/today/TodayPage.tsx`; `web/src/jobs/JobsPage.tsx`; `web/src/jobs/job/JobPage.tsx`; `web/src/people/{PeoplePage,EveryonePage,PersonPage,CampaignsPage,CampaignPage}.tsx`; `web/src/interviews/InterviewsPage.tsx`; `web/src/insights/InsightsPage.tsx`; `web/src/memory/MemoryPage.tsx`; `web/src/settings/DeveloperPage.tsx`
- `web/src/settings/SettingsPage.tsx`, `web/src/settings/{ModelsPanel,TwinPanel,DeveloperTogglePanel}.tsx`, and **placeholder panels returning `null`** for later phases: `web/src/settings/{ScanPanel,TargetsPanel,TierPanel}.tsx`
- `web/playwright.config.ts`, `web/e2e/shell.spec.ts`, `web/e2e/settings.spec.ts`, `web/e2e/helpers.ts`
- `scripts/run_fake_service.py` (new), `scripts/e2e_seeds/__init__.py` (new), `scripts/e2e_seeds/a0_base.py` (new)
- `scripts/smoke/__init__.py`, `scripts/smoke/run.py` (new: the smoke runner of Section 6.4; ships with no check modules; each phase's last WP adds one)
- `scripts/check.ps1` (new: the one-command check of Section 6.2)
- `web/package.json` (scripts only: `"e2e": "playwright test"`, `"e2e:install": "playwright install chromium"`)

**Reads**: UI spec §2, §3, §4.12, §6, §7; demo header/status/tab bar/settings markup; TP §4.2, §3.6; `shared/*`.

**Contracts**: `GET /status` (`StatusOut`), `GET/PATCH /settings` (`SettingsOut`), `GET /health` (`Health`), route table.

**Instrumentation**: none server-side. The Settings save button sends only changed keys.

**Steps**
1. `App.tsx`: wrap in `ToastProvider` + `SettingsProvider`; render `<Header/>` (desktop) / `<TabBar/>` (≤ 600 px via CSS, both rendered, CSS hides one), then the route switch that renders the **section page components** named above. `document.title = "twin · <Section label>"`.
2. `shell/Header.tsx`: row 1 = logo (`<span class="logo"><span>twin</span></span>`), `Nav` (six items, each with a colour square `.sw` in the section colour, `aria-current="page"` on the active one), **Settings** button (hidden on phone). Row 2 = `StatusStrip` + `ThemeSwitch`. No "Extension popup" button: in the product the popup is the real extension (UI spec §2, demo-only element).
3. `shell/StatusStrip.tsx`: polls `/status` every 5 s. Renders: dot + agent text (`idle` → "Agent idle", `scanning` → "Scanning…", `building` → detail or "Building resume…", `screening` → "Screening…", `working` → "Working…"); "AI spend $X / $CAP this month" (warning tone when ≥ cap); "Nothing sent · nothing submitted". Offline → strip shows `OFFLINE_MESSAGE` in warning tone.
4. `shell/ThemeSwitch.tsx`: segmented System · Light · Dark; writes `localStorage["twin.theme"]` in `try/catch`; System removes `data-theme`.
5. `shell/TabBar.tsx`: Today · Jobs · People · Interviews · More; More opens a sheet with Insights, Memory, Settings.
6. `lib/settings.tsx`: loads `/settings` once, exposes `values`, `reload()`; `ui/Hood.tsx` renders a dashed mono label `under the hood: <text>` only when `values["ui.underTheHood"] === "true"`.
7. `settings/SettingsPage.tsx`: title "Settings", note "Saved on this computer.", panels in this order: `ModelsPanel`, `ScanPanel` (null for now), `TargetsPanel` (null), `TierPanel` (null), `TwinPanel`, `DeveloperTogglePanel`; one **Save settings** button that PATCHes changed keys; 422 → show each error sentence under the panel; success → toast "Settings saved".
   - `ModelsPanel`: six rows (Screening · Company research · Application kit · Resume writing · Truth audit · Outreach and answers) mapping to groups `screening, research, kit, resume, audit, outreach`; provider select + model select (models from `SettingsOut.models[provider]`) + effort select; monthly cap input with the line "Generation stops, and says so, when the cap is reached."; shows month spend from `/spend`.
   - `TwinPanel`: Twin folder path input (`twin.root`) with "Every step reads your facts and rules from here. View and edit them in Memory."; checkbox "Commit app changes to Twin's git" (`twin.gitCommit`); checkbox **Show "Under the hood" labels** (`ui.underTheHood`). Shows `/health` `twin.detail`.
   - `DeveloperTogglePanel`: collapsed panel "Developer: runs and tuning · off by default · everything stays on this computer"; checkbox `dev.enabled`; retention inputs (`obs.payloadRetentionDays`, `obs.logRetentionDays`, `obs.eventsRetentionDays`, `obs.logMaxMb`, `obs.maxDiskMb`); link to `/app/settings/developer` (placeholder until F9).
8. `scripts/run_fake_service.py`:

```python
"""Start career-OS against a throwaway data folder with the fake model provider (e2e + smoke runs).

Usage: uv run --project service python scripts/run_fake_service.py [--port 4399] [--keep]
Seeds come from scripts/e2e_seeds/*.py (each module defines seed(repo, cfg)), applied in file-name order.
"""
import argparse, importlib, os, pkgutil, shutil, sys, tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
TOKEN = "e2e-token-0000000000000000000000000000"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=4399)
    ap.add_argument("--keep", action="store_true")
    a = ap.parse_args()
    tmp = Path(tempfile.mkdtemp(prefix="twin-e2e-"))
    shutil.copytree(REPO / "service/tests/fixtures/twin", tmp / "twin")
    shutil.copytree(REPO / "service/tests/fixtures/profile", tmp / "profile")
    os.environ.update({"CAREER_OS_DATA_DIR": str(tmp / "data"), "TWIN_ROOT": str(tmp / "twin"),
                       "CAREER_OS_ALLOW_FAKE": "1", "SERVICE_PORT": str(a.port), "SERVICE_TOKEN": TOKEN,
                       "ANTHROPIC_API_KEY": "", "OPENAI_API_KEY": ""})
    sys.path.insert(0, str(REPO / "service/src"))
    from career_os.app import create_app
    from career_os.config import load_config
    import uvicorn

    cfg = load_config()
    cfg = cfg.__class__(**{**cfg.__dict__, "profile_dir": tmp / "profile"})
    app = create_app(cfg)
    repo = app.state.repo
    repo.set_settings({f"{k}.{g}": v for g in ("screening", "research", "kit", "resume", "audit", "outreach")
                       for k, v in (("provider", "fake"), ("model", "fake"), ("effort", "low"))})
    import scripts.e2e_seeds as seeds   # run from the repo root
    for info in sorted(pkgutil.iter_modules(seeds.__path__), key=lambda m: m.name):
        importlib.import_module(f"scripts.e2e_seeds.{info.name}").seed(repo, cfg)
    print(f"twin e2e service on http://127.0.0.1:{a.port}/app/  data={tmp}", flush=True)
    uvicorn.run(app, host="127.0.0.1", port=a.port, log_level="warning")


if __name__ == "__main__":
    main()
```

   (Use the real repo method name for writing settings; if `set_settings` doesn't exist, use the one `PATCH /settings` uses and say so in the report. `scripts/` needs an `__init__.py` for `import scripts.e2e_seeds`; create it.)
   `scripts/e2e_seeds/a0_base.py`: `seed(repo, cfg)` does nothing but exist (later phases add `a1_jobs.py`, `b1_discover.py`, … each owned by its UI WP).
9. `web/playwright.config.ts`:

```ts
import { execSync } from "node:child_process";
import { defineConfig } from "@playwright/test";

// Parallel worktrees run e2e at the same time, so never hard-code the port. E2E_PORT wins when set;
// otherwise ask the OS for a free port once, in the main process. Setting process.env here makes
// Playwright's worker processes (spawned after the config loads) inherit the same value.
if (!process.env.E2E_PORT) {
  process.env.E2E_PORT = execSync(
    `node -e "const s=require('net').createServer();s.listen(0,'127.0.0.1',()=>{process.stdout.write(String(s.address().port));s.close()})"`,
  ).toString().trim();
}
const port = Number(process.env.E2E_PORT);

export default defineConfig({
  testDir: "e2e",
  timeout: 30_000,
  use: { baseURL: `http://127.0.0.1:${port}/app/`, trace: "retain-on-failure" },
  projects: [
    { name: "desktop", use: { viewport: { width: 1280, height: 860 } } },
    { name: "phone", use: { viewport: { width: 400, height: 860 }, isMobile: true, hasTouch: true } },
  ],
  webServer: {
    command: `uv run --project ../service python ../scripts/run_fake_service.py --port ${port}`,
    cwd: ".", url: `http://127.0.0.1:${port}/health`, reuseExistingServer: false, timeout: 60_000,
  },
});
```

   The service serves `web/dist`, so `npm run build` must run before `npm run e2e` (documented in Section 6).
   No spec or helper may hard-code a port: pages use the config's `baseURL` (relative paths such as `page.goto("today")`), and API calls from a spec use `apiBase()`, which `e2e/helpers.ts` exports as `` `http://127.0.0.1:${process.env.E2E_PORT}` ``. `shell.spec.ts` calls `/health` through `apiBase()` once, so a broken port setup fails loudly. Later UI WPs follow the same rule.
10. `e2e/shell.spec.ts`: nav switches sections and sets `aria-current`; status strip shows "Nothing sent · nothing submitted"; theme switch to Dark sets `data-theme="dark"` and survives reload; phone project shows the tab bar and hides the header Settings button. `e2e/settings.spec.ts`: change Resume writing model to another fake-priced model (only `fake` exists in fake mode: change effort instead), save → toast "Settings saved"; reload shows the new value; invalid retention (0) → error sentence shown.

**Tests**: Vitest for `StatusStrip` (fixture `StatusOut` typed with `satisfies`), `ThemeSwitch`, `ModelsPanel` (six rows), `Hood` visibility. Playwright specs above (both projects).

**Acceptance**
- `cd web; npm run build; cd ..; uv run --project service career-os` → `http://127.0.0.1:4317/app/today` shows the twin header, six nav items, status strip with your real month spend, and a working theme switch.
- Settings › Models shows six groups with your OpenAI models; changing the cap and saving shows "Settings saved" and the strip updates within 5 s.
- At 400 px wide (browser devtools), the bottom tab bar appears.
- `cd web; npm run e2e` passes (both projects).

---

#### WP A8: Jobs backend

| | |
|---|---|
| Wave | A-3 |
| Features | JOB-1 (step states), JOB-2 (Offer, Rejected stage choice), INS-1 v1 (funnel incl. offer), PL-D7 (past applications import) |
| Depends on | A1, A4, A5, A6 merged |
| Size | ~650 |

**Owns**
- `service/src/career_os/api/jobs.py`, `api/funnel.py`
- `service/src/career_os/domain/steps.py` (new), `domain/models.py` (JobSummary/Job/MoveBody fields), `domain/contracts/jobs.py` (new: `OfferBody`, `ImportStatusBody`, `JobSteps`)
- `service/src/career_os/db/repo.py` (job list/summary, move, close, offer, import-status, funnel methods)
- `scripts/import_applications.py` (new)
- `service/tests/api/test_jobs_api.py`, `test_funnel_api.py`, `service/tests/domain/test_steps.py` (new), `service/tests/scripts/test_import_applications.py` (new), `service/tests/api/openapi.snapshot.json` (regenerate)

**Reads**: TP §3.3, §3.4 (007), §4.3; `obs/*`.

**Contracts**: TP §4.3 exactly (`MoveBody`, `OfferBody`, `ImportStatusBody`, `ImportedStatus` mapping, step rules, `JobSummary` additions with `tier` always `null` in Phase A).

**Instrumentation**
- `F:outcome` on every **user** move into `screening`, `interview`, `offer`, `rejected`, on `POST /jobs/{id}/offer`, and on `PATCH /jobs/{id}/import-status`: `obs.feedback.record(repo, "outcome", subject_type="job", subject_id=id, run_uid=<latest succeeded generation run_uid or None>, detail={"stage": "screen"|"interview"|"offer"|"rejected", "outcome": <rejection or offer outcome or null>, "from": src})`. Add `Repo.latest_generation_run_uid(job_id)`.
- `O:routing` on `POST /jobs/{id}/approve` (chosen `generate`), `/rescreen` (chosen `rescreen`), `/override` (chosen `generate`), `/remove` from `to_apply` or `queue` when routing said generate (chosen `removed`).

**Steps**
1. `domain/steps.py` (pure):

```python
DONE_PREPARE = {"ready"}
SCREENED = {"awaiting_generation", "generating", "ready", "needs_attention", "generation_failed", "spend_cap_reached"}
AFTER_APPLY = {"applied", "screening", "interview", "offer", "rejected"}


@dataclass(frozen=True)
class StepFacts:
    column: str
    processing_status: str
    resume_score: int | None
    threshold: int
    tier: str | None
    base_resume_path: str | None
    applied_at: str | None
    reach_sent: bool               # Phase C fills; False before
    followup_closed: bool          # Phase D fills; False before


def steps(f: StepFacts) -> tuple[dict[str, str], str]:
    decide = f.column != "queue" or f.processing_status in SCREENED
    prepare = (f.processing_status in DONE_PREPARE and (f.resume_score or 0) >= f.threshold) or \
              (f.tier == "B" and bool(f.base_resume_path)) or f.column in AFTER_APPLY
    apply = f.column in AFTER_APPLY and f.applied_at is not None
    reach = f.reach_sent
    follow = f.followup_closed or f.column in {"screening", "interview", "offer", "rejected"}
    done = {"decide": decide, "prepare": prepare, "reach": reach, "apply": apply, "followup": follow}
    order = ["decide", "prepare", "reach", "apply", "followup"]
    out: dict[str, str] = {}
    now_given = False
    for k in order:
        if done[k]:
            out[k] = "done"
        elif not now_given and (k == "decide" or all(done[p] or p == "reach" for p in order[: order.index(k)])):
            out[k], now_given = "now", True
        else:
            out[k] = "todo"
    next_step = next((k for k in order if out[k] == "now"), "followup")
    return out, next_step
```

   (Reach is skippable: Apply can be `now` while Reach is `todo`. Write tests for each row of TP §4.3.)
2. `domain/models.py`: add to `JobSummary`: `offerOutcome`, `importStatus`, `appliedAt`, `steps: JobStepsOut`, `nextStep`, `tier` (always present). Add `rejectionOutcome`/`offerOutcome` to `MoveBody` (it lives in `api/jobs.py` today: move it to `domain/contracts/jobs.py` and import it).
3. `db/repo.py`: extend the summary SELECT with `offer_outcome`, `import_status`, `(SELECT MIN(at) FROM stage_events se WHERE se.job_id = j.id AND se.to_column = 'applied') AS applied_at`; build `steps` via `domain.steps.steps(...)` in the row mapper (threshold from settings passed in). Add `list_jobs(view=…, import_status=…)`:

| view | WHERE |
|---|---|
| `in_progress` | `column_key IN ('queue','to_apply') AND closed_outcome IS NULL` |
| `applied` | `column_key IN ('applied','screening','interview','offer') AND closed_outcome IS NULL` |
| `board` | `closed_outcome IS NULL OR column_key IN ('rejected','offer')` |
| `all` | no filter (today's behaviour) |

   `importStatus=unknown` adds `AND import_status = 'unknown'` and orders by `captured_at DESC`.
   Moves: `move_job(..., rejection_outcome=…)` already exists; add `offer_outcome` handling (move into `offer` sets `offer_outcome = COALESCE(?, 'pending')`); `set_offer(job_id, outcome, note, at)` per TP §3.4 semantics (accepted → also `close_job(... 'accepted')` in the same transaction); `apply_import_status(job_id, status, at)` per TP §4.3 mapping (writes the needed stage events in order, e.g. Rejected after screen = `applied → screening → rejected`, each `actor='user'`, `reason='import_status'`, then clears `import_status`).
   Funnel: exclude `import_status IS NOT NULL`; add the `offer` stage and `accepted`/`declined` counts to the report (extend `FunnelReport` with `offers: {"pending": n, "accepted": n, "declined": n}`; update `FunnelColumn` to include `"offer"`).
4. `api/jobs.py`: `GET /jobs?view&importStatus`; `move` uses `body.rejectionOutcome or derive_rejection_outcome(src)` and passes `offerOutcome`; new `POST /jobs/{id}/offer`, `PATCH /jobs/{id}/import-status`; instrumentation above.
5. `scripts/import_applications.py`:

```
uv run --project service python scripts/import_applications.py [--twin <path>] [--apply]
```

   - Reads `<twin>/03_Applications/TRACKER.md` (default twin from `TWIN_ROOT`). Parses table rows `| Folder date | [Company and role](<folder>/) | Kit | Resume PDF | Score | Networking | Status | Applied on | Last update | Notes |`.
   - Company/title: (a) if `<folder>/*application_kit*.md` exists and its first `# ` heading matches `^#\s*(?:Application kit:\s*)?(.+?)\s+[—–-]\s+(.+)$`, use groups 1/2; (b) else split the link text at the first word in `ROLE_WORDS = {"Engineer","Engineering","Developer","Scientist","Intern","Analyst","Fellowship","Staff","Member","Software","Machine","AI","ML","Data","Research","Applied","Forward","Junior","Senior","Associate","Quantitative","Support","Full","Python","Product","Founding","Backend","Frontend","Platform","Solutions","Technical","Rotational"}` that is **not** the first word: company = words before, title = the rest. Print every row's guess.
   - Each row → `JobDraft(title, company, source="twin_import", …)`, `import_key` = folder name, `captured_at` = folder date 12:00 local → UTC, `column_key='applied'`, `processing_status='none'`, `import_status='unknown'`, `resume_score` from the Score column when numeric. If Status ≠ `Unknown`, apply the TP §4.3 mapping immediately and leave `import_status` NULL.
   - Dry run by default (prints a table: folder · company · title · status → action). `--apply` inserts; re-running skips existing `import_key`s (idempotent). Add `Repo.insert_imported_job(...)`.
6. Regenerate the OpenAPI snapshot.

**Tests**
- `test_steps.py`: one test per TP §4.3 row + skippable reach + a tier B job (tier given in facts).
- `test_jobs_api.py` additions: views; move to offer (pending); offer accepted → closed `accepted`; declined stays open; move to rejected with explicit `rejectionOutcome`; transitions from `offer`; import-status for every `ImportedStatus` value (assert column, outcome, stage events, `import_status` cleared); `F:outcome` rows; `O:routing` on approve after a routing decision exists.
- `test_funnel_api.py`: imported unknown rows excluded; offer counts.
- `test_import_applications.py`: a fixture `TRACKER.md` (5 rows incl. one with a kit file, one `Status=Applied`) in `tmp_path`; dry run inserts nothing; `--apply` inserts 5 with the right company/title split and statuses; second run inserts 0.

**Acceptance**
- `uv run --project service python scripts/import_applications.py` prints ~162 rows with company/title guesses; spot-check 10. Then `--apply`.
- `GET /jobs?view=applied&importStatus=unknown` returns them; `PATCH …/import-status {"status":"Rejected after screen"}` on one moves it to Rejected with outcome after screen.
- `GET /funnel` does not count imported unknown rows.

---

#### WP A9: Provenance backend

| | |
|---|---|
| Wave | A-3 |
| Features | PRE-2 (per-line provenance), PRE-4 (download blocked while red lines remain) |
| Depends on | A1, A4, A5, A6 merged |
| Size | ~650 |

**Owns**
- `service/src/career_os/domain/provenance.py` (new, pure), `domain/contracts/truth.py` (new: `Provenance`, `ResumeLine`, `DiffToken`, `LineCandidates`, `LineCandidate`, `ReplaceLineBody`, `GapList`, `Gap`, `RemoveLineBody`)
- `service/src/career_os/latex/checks.py` (add `items_with_sections()`, `replace_item()`, `remove_item()`)
- `service/src/career_os/db/repos/truth.py` (new)
- `service/src/career_os/api/truth.py` (new), `api/artifacts.py` (truth_blocked), `api/resume.py` (effective Twin root + `F:edited` on manual edits)
- `service/src/career_os/worker/generate.py` (finalize hook only), `worker/resume_edit.py` (post-edit hook only)
- `service/src/career_os/app.py` (mount `truth.router`)
- tests: `service/tests/domain/test_provenance.py`, `service/tests/latex/test_items.py`, `service/tests/api/test_truth_api.py`, `service/tests/api/test_artifacts_api.py` (pdf block case), `service/tests/api/openapi.snapshot.json` (regenerate; **A8 also regenerates in this wave: merge order A8 → A9, A9 regenerates after `git merge main`**)

**Reads**: TP §3.4 (008), §4.4, `domain/truth.py`, `domain/verify.py`, `latex/checks.py`.

**Contracts**: TP §4.4 provenance part (everything except contests).

**Instrumentation**
- `F:edited` for line remove/replace (`before` = old line text, `after` = new text or `""`, `subject` job, `llm_call_id` = the artifact's `llm_call_id` when known) and for `PUT /jobs/{id}/resume` (before = previous tex, after = new tex).
- `F:truth_fail` already recorded by A5; A9 adds `detail.lines` with line numbers when `resume_lines` are computed and any is `no_source` (one row per artifact version, `dedup` by not recording twice for the same artifact id).

**Steps**
1. `latex/checks.py`:

```python
_SECTION = re.compile(r"\\section\*?\{([^}]*)\}")


def items_with_sections(tex: str) -> list[tuple[str, str]]:
    """(section, plain text) for every \\item in body order; section = the nearest preceding \\section title,
    upper-cased; 'HEADER' before the first section."""


def _item_spans(tex: str) -> list[tuple[int, int]]:
    """Character spans [start, end) of each \\item's raw text inside itemize blocks, in order."""


def remove_item(tex: str, index: int) -> str: ...
def replace_item(tex: str, index: int, plain_text: str) -> str:
    """Replace item `index` with `\\item <latex-escaped plain_text>` (escape & % $ # _ { } ~ ^ \\)."""
```

   `items_with_sections(tex)` must return the same texts, in the same order, as `item_texts(tex)` (assert in tests).
2. `domain/provenance.py`:

```python
@dataclass(frozen=True)
class LineProv:
    line_no: int
    section: str
    text: str
    cls: Literal["traced", "reworded", "no_source"]
    source_path: str | None
    source_text: str | None
    diff: list[dict] | None        # [{"op": "eq"|"del"|"ins", "text": "word "}]
    numbers_ok: bool
    keywords_added: list[str]


def word_diff(src: str, dst: str) -> list[dict]:
    a, b = src.split(), dst.split()
    out = []
    for op, i1, i2, j1, j2 in SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if op == "equal":
            out.append({"op": "eq", "text": " ".join(a[i1:i2])})
        if op in ("delete", "replace"):
            out.append({"op": "del", "text": " ".join(a[i1:i2])})
        if op in ("insert", "replace"):
            out.append({"op": "ins", "text": " ".join(b[j1:j2])})
    return out


def classify(items: list[tuple[str, str]], claims: list[ClaimIn] | None, fact_files: dict[str, str],
             jd_keywords: list[str]) -> list[LineProv]:
    """Per item:
    1. A claim whose _key(resume_text) equals the line's key and whose quote verify_quote() finds:
       - normalise(line) == normalise(quote) or normalise(line) in normalise(that source file's line) → traced
       - else → reworded (diff quote → line) if numbers_preserved(line, quote) is empty, otherwise no_source
    2. No claim (manual edits) → the manual_stage0 rules line by line:
       verbatim (verify_quote) or contiguous token run → traced (source = the matching fact line);
       best fuzzy ratio ≥ FUZZY_MIN with numbers unchanged → reworded (diff vs that line);
       otherwise → no_source.
    keywords_added = JD keywords (case-insensitive, whole word) present in the line and absent from the source."""
```

   Reuse `truth._key`, `truth._tokens`, `truth._contains_run`, `truth.FUZZY_MIN`, `verify.verify_quote`, `verify.numbers_preserved` (import the underscore helpers by name; add them to a `__all__` comment). `jd_keywords` = the kit's keyword list (`pipeline_runs.outputs["kit"]["kit"]["keywords"]`, or `[]` when absent; check the real key name in `llm/schemas.py KitResult` and use it).
3. `db/repos/truth.py` `TruthRepo`: `replace_lines(artifact_id, lines: list[LineProv], at)` (delete + insert), `lines(artifact_id)`, `set_resolution(artifact_id, line_no, resolution)`, `has_unresolved_red(job_id) -> bool` (joins the **current** tex artifact = max version of kind tex), `current_tex(job_id) -> sqlite3.Row | None`, `fact_lines(...)` is **not** here (facts come from the profile).
4. Hooks:
   - `worker/generate.py score_and_finalize`: after `_record_artifact` for `tex`, compute `classify(items_with_sections(final_fit.draft.tex), [ClaimIn(c["resumeText"], c["sourceQuote"], c["sourceFile"]) for c in final_fit.draft.claims], g.fact_files, kw)` and `TruthRepo.replace_lines(<new tex artifact id>, …)`. `_record_artifact` must return the artifact id (change it to return the id from `versions.record`).
   - `worker/resume_edit.py apply_manual_edit`: after the new tex artifact is recorded, `classify(items, None, fact_files, kw)` and store.
5. `api/truth.py` endpoints per TP §4.4 (provenance, remove, candidates, replace, gaps). Remove/replace build the new tex with `remove_item`/`replace_item` and call the existing `apply_manual_edit(...)` inside `job_lock(job_id)` (reuse `api/resume.py`'s `llm_for` and error mapping; move the shared helpers into `api/_resume_common.py` if needed: A9 owns `api/resume.py` this wave). After success set `resolution` on the **previous** artifact's line and return the new provenance. `replace` validates that `sourceText` is a line of a fact file (`verify_quote`), else 422 "That line is not in your Master Resume or lane files.".
   Candidates: all non-empty bullet lines (`- `/`* ` prefixed, or lines ≥ 40 chars) of the Master Resume and the job's lane files not already present in the resume; score = `SequenceMatcher(tokens(red), tokens(candidate)).ratio() + 0.05 * jd_keyword_hits`; top 5.
   Gaps: TP §4.4 gap rules (requirements labelled `Missing`/`Unknown` with importance `core`/`supporting` from `job.fitBreakdown.requirements`, plus unresolved `no_source` lines); `gap_contests` lookup happens only if the table has rows (A12 fills it); key = `"req:" + sha256(requirement)[:8]` / `"line:<n>"`.
6. `api/artifacts.py`: before serving `kind=pdf` with no explicit `version`, if `TruthRepo.has_unresolved_red(job_id)` → `ApiError(409, "Download is blocked: 1 line has no source in your Master Resume or lane files.", "truth_blocked")` (count the lines in the message).
7. `api/resume.py`: load the profile with `twin_root=effective_twin_root(cfg, repo.settings())` (TP ADR-0022 wiring); record `F:edited` on manual edits.
8. `app.py`: include `truth.router` in the protected list.

**Tests**
- `test_items.py`: `items_with_sections` agrees with `item_texts` on `tests/fixtures/resume/Alex_Example_Resume.tex`; remove/replace round trips; escaping.
- `test_provenance.py`: traced (verbatim), reworded (keyword added, diff tokens), number changed → no_source, no claim + fuzzy → reworded, nothing → no_source, keywords_added.
- `test_truth_api.py`: seed a job + tex artifact + resume_lines (use factories + a copy of the fixture tex under `data/applications/<stem>/`); provenance shape; `downloadBlocked` true with one red line; candidates sorted; replace with a non-fact line → 422; remove → new version and the old line's `resolution='removed'` (use the compile fake the existing tests use: read `tests/worker/test_resume_edit.py` and reuse its fixtures); gaps from a fit breakdown with one Missing core requirement.
- `test_artifacts_api.py`: pdf → 409 `truth_blocked` while a red line is unresolved; explicit `version` still downloadable (history).
- Generation test: `run_generation` with `GenStub` writes `resume_lines` for the new tex (all traced with the stub data).

**Acceptance**
- For a job with a ready resume, `GET /jobs/<id>/resume/provenance` returns lines with `traced`/`reworded` classes and source paths like `02_Resume_System/Master_Resume.md`.
- Edit the resume by hand to add an invented bullet: provenance shows one `no_source` line and `GET /jobs/<id>/artifacts/pdf` returns 409 with "Download is blocked".

---

#### WP A10: Jobs lists, Board view, Set status, Funnel page

| | |
|---|---|
| Wave | A-4 |
| Features | JOB-2 (Board view with Move to, Rejected stage, Offer outcome), Jobs › In progress / Applied lists (UI §4.3), PL-D7 Set status list, INS-1 v1 funnel (moved from the extension) |
| Depends on | A7, A8 merged |
| Size | ~700 |

**Owns**
- `web/src/jobs/JobsPage.tsx` (tab bar + tab routing), `web/src/jobs/{InProgressTab,AppliedTab,BoardTab,SetStatusList,MoveMenu,OutcomeDialog,JobRow}.tsx` (new), `web/src/jobs/jobs.css`
- `web/src/jobs/{DiscoverTab,CompaniesTab}.tsx` (**create as placeholders**: "Discover arrives with the scanner." / "Companies arrive with the scanner."; Phase B owns them)
- `web/src/insights/InsightsPage.tsx` (Funnel panel only; Phase F replaces the page), `web/src/insights/FunnelPanel.tsx`
- `web/src/test/fixtures/jobs.json`, tests next to components, `web/e2e/jobs.spec.ts`, `scripts/e2e_seeds/a1_jobs.py`

**Reads**: UI spec §4.2 (sub-tab bar), §4.3, §4.3a, §4.9 (funnel panel), demo Jobs/Board/Insights markup and copy; `extension/src/board/{Board,Card,Dialogs,moves,Archive,Funnel}.tsx` (port logic, restyle); TP §4.3; `shared/moves.ts`.

**Contracts**: `GET /jobs?view=…`, `GET /meta`, `POST /jobs/{id}/move`, `POST /jobs/{id}/offer`, `PATCH /jobs/{id}/import-status`, `GET /funnel`.

**Instrumentation**: none client-side (server records outcomes).

**Steps**
1. `JobsPage.tsx`: sub-tabs with counts (Discover · In progress · Applied · Board view · Companies); counts for In progress / Applied from the list endpoints; Discover/Companies counts hidden until Phase B. Route `jobs/<tab>`.
2. `InProgressTab`: rows (title; company · location; chip "Next: Decide/Prepare/…" from `nextStep`; status chip for `processingStatus` when not `none`/`ready`; **Open** → `/app/jobs/<id>/<nextStep>`). Empty: "Nothing yet. Evaluate a job in Discover." (until Phase B, add: "or save one with the extension.").
3. `AppliedTab`: rows with chip "Applied · day N" (N = days since `appliedAt`), "Screen", "Interview", "Offer · pending"; **Open** → `/app/jobs/<id>/followup`. Above the list, when `GET /jobs?view=applied&importStatus=unknown` is non-empty: panel **"Set status for past applications · N left"** (`SetStatusList`): newest first, each row shows folder date, company, title and a select of `ImportedStatus` values + **Set**; on success the row disappears and a toast says "Moved to <stage>.".
4. `BoardTab`: columns from `meta.boardColumns` with `meta.stageLabels` and counts; cards (title, company, outcome chip: "Offer · accepted", "Rejected after screen"); **Move to** menu listing allowed targets from `meta.transitions[job.column]` mapped through `meta.stageOf` (when a stage maps to two columns, i.e. In progress, use `to_apply` for moves into it). Selecting Rejected opens `OutcomeDialog` "Rejected from?" (no screen · after screen · after interview, preselected from `meta.rejectionFrom[column]`), sends `rejectionOutcome`. Selecting Offer opens "Offer outcome?" (pending · accepted · declined) and sends `offerOutcome`; accepted/declined call `POST /offer` after the move. Closed jobs (Archive) are reachable from a "Closed (N)" toggle grouped by closed outcome (port `Archive.tsx`). Columns scroll sideways inside the page. 409 → toast "This job changed since you opened it. Reloaded." + reload.
5. `InsightsPage` (temporary): one panel "Funnel, last 30 days" (bars Applied · Screen · Interview · Offer from `/funnel` with filters from the old `Funnel.tsx`: date range, source, lane, company) + the plain-language reading line, using the green section colour. Footnote: "More insights arrive later."
6. `scripts/e2e_seeds/a1_jobs.py`: 6 jobs across columns (queue/needs_review, to_apply/ready, applied 9 days ago, screening, offer pending, rejected after screen) + 3 imported unknown rows; stage events to match.
7. `e2e/jobs.spec.ts`: In progress lists 2; Applied shows "Applied · day 9"; Set status on an imported row moves it (count drops); Board: move the applied job to Rejected choosing "after screen" → card shows "Rejected after screen"; move screening job to Offer with "accepted" → appears in Closed. Phone project: Board columns scroll horizontally; Move to menu works by tap.

**Tests**: Vitest per component with `jobs.json` fixtures (`satisfies JobSummary[]`); move-menu target mapping unit test.

**Acceptance**
- `/app/jobs/board` shows seven columns with counts; moving a card to Rejected asks "Rejected from?", then the card shows the outcome and Insights › Funnel counts it.
- `/app/jobs/applied` shows the "Set status for past applications" panel after the A8 import; setting a few statuses works.

---

#### WP A11: Job page, Decide and Prepare (existing review)

| | |
|---|---|
| Wave | A-4 |
| Features | JOB-1 (stepper), DEC-1 (five decision tiles from screening v2), PRE-1 (build status), PRE-4 (score panel, download), v1 resume review: kit view, editor, regenerate |
| Depends on | A7, A8, A9 merged |
| Size | ~750 (port of `Detail.tsx` 671 lines + `ResumeEditor.tsx` 191 lines, restyled) |

**Owns**
- `web/src/jobs/job/JobPage.tsx`, `web/src/jobs/job/{Stepper,DecideStep,PrepareStep,ScorePanel,KitView,ResumeEditor,RegenerateDialog,GatesTile,CapabilityTile,PreferenceTile,AccessTile,ActionTile}.tsx`, `web/src/jobs/job/job.css`
- **Placeholders** owned later by other WPs: `web/src/jobs/job/{ReachStep,ApplyStep,FollowupStep,TruthView}.tsx` (create; `TruthView` returns `null`; the step placeholders say "Reach arrives with People.", "Apply in the extension arrives later.", "Follow-ups arrive with Today.")
- `web/src/test/fixtures/job_detail.json`, tests, `web/e2e/job.spec.ts`, `scripts/e2e_seeds/a2_job_page.py`

**Reads**: UI spec §4.5 (header, stepper, Decide, Prepare: score panel, build panel), demo job page; `extension/src/board/{Detail,ResumeEditor,actions}.tsx`; TP §4.3, §4.4 (provenance for the score panel).

**Contracts**: `GET /jobs/{id}`, `GET /jobs/{id}/resume/provenance`, existing resume endpoints (`PUT /jobs/{id}/resume`, `POST /jobs/{id}/regenerate`), artifacts download, `POST /jobs/{id}/approve|remove|override|retry|rescreen`, `GET /estimate?action=tailor|resume_edit`.

**Instrumentation**: `POST /signals/copy` is not used here. Opening the kit or downloading the PDF records nothing.

**Steps**
1. `JobPage.tsx`: header ("‹ Jobs" back link to the job's list tab; title; company · location · posted age · source); `Stepper` from `job.steps` (labels "1 Decide · 2 Prepare · 3 Reach · 4 Apply · 5 Follow up", states Done / Now / —; clicking navigates to `/app/jobs/<id>/<step>`); `/app/jobs/<id>` redirects to `nextStep`. Polls every 3 s while `processingStatus ∈ {screening, generating}`.
2. `DecideStep`: five tiles (UI spec §4.5): Eligibility ("Pass · 4/4" or the failing gate with its JD evidence line), Capability (range `fitTotal–fitHigh` + main gap from requirements), Preference (score/max + top line), Access (Cold/Warm + people count from `contacts.length`; warning tint when cold), Action (ink tile: verdict + posted age). Below: today's actions by status (port from `Detail.tsx`): needs_review → **Generate anyway** / **Remove**; removed by gate → **Generate anyway (override)** / **Re-screen**; screening_failed → **Retry**. The tier suggestion panel arrives in E7 (leave a `<div data-slot="tier"/>` comment marker only, no component).
3. `PrepareStep`: build panel when `processingStatus ∈ {awaiting_generation, generating}` (progress + current step from `runs[0].step`); failures with **Retry**; `needs_attention` reason; spend-cap pause notice with a link to Settings. When a resume exists: two-column layout: main column renders `<TruthView job={…}/>` (null until A13) then the **Kit** (`KitView`, markdown rendered as preformatted text with headings) and **Edit resume** (`ResumeEditor`: raw LaTeX textarea, base version, Save → `PUT /jobs/{id}/resume`, warnings/failures list, preamble confirmation flow, "est. $X" label from `/estimate?action=resume_edit`); side column `ScorePanel`: score / threshold, "1 page · 97% full · keywords 84%" (`pageFillPct`, `keywordPct` from provenance), truth status line ("Every line traced" / "N lines have no source"), **Download PDF** (disabled with "(blocked)" when `downloadBlocked`), **Regenerate** (whole or section, with overwrite confirmation, port of the existing dialog).
4. Download: fetch `/jobs/<id>/artifacts/pdf` as a blob (cookie auth) and save via an object URL with the artifact's file name.

**Tests**: Vitest for tiles with fixture jobs (pass, gate fail, needs review), ScorePanel blocked/unblocked, ResumeEditor 409 stale handling.
`e2e/job.spec.ts` (seed `a2_job_page.py`: one ready job with a compiled resume from the fixture tex, one needs_review job): stepper states; Decide shows tiles; Generate anyway moves the needs_review job to awaiting_generation (fake provider then completes it; wait for "ready" up to 20 s); Prepare shows score and an enabled Download PDF; editing the resume to add "Invented 99% metric." blocks download.

**Acceptance**
- Open a ready job from Jobs › In progress: stepper shows Decide done, Prepare now; Prepare shows score, page fill, keyword coverage and Download PDF.
- The kit and LaTeX editor work as they did in the extension board.

---

#### WP A12: Contest backend

| | |
|---|---|
| Wave | A-4 |
| Features | PRE-3 (contest a gap), PB-D14 (new facts only on confirmation, dated, "added by you") |
| Depends on | A6, A9 merged |
| Size | ~600 |

**Owns**
- `service/src/career_os/domain/contest.py` (new, pure), `domain/contracts/contests.py` (new: `ContestIn`, `ContestOut`, `ContestConfirm`, `ContestConfirmOut`, `TwinChangeOut`, `MasterSections`, `MasterSection`)
- `service/src/career_os/prompts/contest_match.py`, `prompts/contest_rewrite.py` (new), `prompts/registry.lock.json` (add two entries)
- `service/src/career_os/db/repos/contests.py` (new)
- `service/src/career_os/api/contests.py` (new), `service/src/career_os/app.py` (mount)
- `service/src/career_os/llm/schemas.py` (add `ContestMatch`, `ContestRewrite` schemas at the end of the file only)
- tests: `service/tests/domain/test_contest.py`, `service/tests/api/test_contests_api.py`, fake fixtures `service/tests/fixtures/fake_llm/ContestMatch.json`, `ContestRewrite.json`; `openapi.snapshot.json` (regenerate)

**Reads**: TP §2.7.3, §4.4 (contest part + algorithm), ADR-0022; `twin_write.py`; `domain/verify.py`, `domain/truth.py`; career-ops `story-provenance-check.mjs` @35b7c53 (read with `gh api "repos/career-ops-hq/career-ops/contents/story-provenance-check.mjs?ref=35b7c53" -H "Accept: application/vnd.github.raw"`; port only the numeric-claim rule; credit it in the header comment).

**Contracts**: TP §4.4 contest endpoints and types; `TwinChangeOut`; `MasterSection.key = "master:<slug>"`.

**Instrumentation**
- `L` for `contest_match` (group `outreach`, `Subject("job", id)`, one `run_uid` per contest stored on `gap_contests.run_uid`) and `contest_rewrite` (same run_uid).
- `F:gap_contested` on create (`detail={"result":…, "where":…, "hasProof":bool}`) and on confirm (`detail={"result":…, "twinChange": id|None}`).
- `E:twin.write` via `twin_write.write_and_log`.

**Steps**
1. `domain/contest.py`:

```python
_NUM = re.compile(r"~?\d(?:[\d,.]*\d)?\s*%?")   # same as verify._NUM; ported from story-provenance-check.mjs


def numbers_in(text: str) -> list[str]:
    return [n.replace(" ", "") for n in _NUM.findall(text)]


def unsupported_numbers(user_text: str, source_text: str) -> list[str]:
    src = set(numbers_in(source_text))
    return [n for n in numbers_in(user_text) if n not in src]


def sections(master_text: str) -> list[tuple[str, str, str]]:
    """(key, heading, kind) for each '## '/'### ' heading in the Master Resume. kind: 'role' under an
    Experience-like '## ' parent, 'project' under Projects, 'coursework' under Education/Coursework, else 'other'.
    key = 'master:' + slug(heading)."""


def section_lines(master_text: str, key: str) -> list[str]: ...


def best_local_match(user_text: str, lines: list[str], min_overlap: float = 0.6) -> str | None:
    """A line sharing ≥ 60% of the user's content tokens (stop words removed), best first."""


def addition_text(user_text: str, today: date, proof_url: str | None) -> str:
    """'- <first sentence, trimmed> _(added by you YYYY-MM-DD)_' + ' [proof](url)' when given."""


def insert_under(master_text: str, heading: str, bullet: str) -> str:
    """Insert the bullet after the last bullet of that heading's block (or right under the heading).
    A missing heading → append '## Additional experience' at the end with the bullet."""
```

2. Prompts (`contest_match`, version 1): system = the usual ground-truth system text (Master Resume + lanes); user = "The candidate says: <what_you_did>. Section hint: <heading or none>. Return up to 3 lines **copied verbatim** from the Master Resume that state the same experience. Return an empty list if none does. Never paraphrase." Schema `ContestMatch {quotes: list[str]}`.
   `contest_rewrite` (version 1): user = the current resume line, the JD keywords, the supporting source line, the candidate's own wording; rules: keep the candidate's wording where possible, every number must appear in the source line, one line, ≤ the original line length + 20%; schema `ContestRewrite {line: str, sourceQuote: str}`. Both files carry `PROMPT = PromptSpec(...)` with `includes=("career_os.prompts.preamble",)`.
3. `db/repos/contests.py` `ContestRepo`: `insert(...)`, `get(id)`, `resolve(id, twin_change_id, at)`, `for_job(job_id)`.
4. `api/contests.py`:
   - `GET /master-resume/sections` → from the Twin Master Resume.
   - `POST /jobs/{id}/contests`: validate exactly one of `lineNo`/`gapKey`; resolve `gap_text` (the red line text, or the requirement); run TP §4.4 steps 1–3; persist; return `ContestOut`. Model calls only in step 2's fallback; `409 spend_cap` when blocked.
   - `POST /contests/{id}/confirm`: `new_fact` → build the addition with `editedText or proposed`, `twin_write.write_and_log(src, twin_root, TwinWrite(rel_path=TWIN_FILES["master"], new_text=insert_under(...), base_sha=<sha read at contest time>, source="contest", summary=f"add fact to {heading}", section=heading, job_id=id), commit=settings["twin.gitCommit"]=="true")`; `StaleTwinFile` → 409 stale "Your Master Resume changed since the check. Check again.". Then (both results) `contest_rewrite` → new line → `code_stage0([ClaimIn(line, sourceQuote, path)], [line], fact_files_after_write)` must be empty else 422 with the failure → `replace_item` on the current tex → `apply_manual_edit` → set the old line's `resolution='contested'` → return `ContestConfirmOut`.
   - `result='rejected'` cannot be confirmed (422 "This needs a change before it can be added.").
5. Fake fixtures for the two schemas (static, valid for the synthetic profile).

**Tests**
- `test_contest.py`: numbers rule (user adds "40%" absent from the source → rejected list), sections parsing on the fixture Master Resume, `best_local_match`, `insert_under` (existing heading, missing heading), `addition_text` with and without proof.
- `test_contests_api.py`: local match → `match` with **no model call** (stub asserts zero calls); fallback with the stub returning one verbatim quote → `match`; stub returning a paraphrase → discarded → `new_fact`; `where="new"` → `new_fact` without a model call; confirm `new_fact` writes the Twin fixture copy (assert the bullet text with today's date and "added by you"), inserts `twin_changes`, rewrites the resume line (stub), new provenance has the line `traced` with `sourcePath` = Master Resume; stale Twin → 409; cap reached → 409 spend_cap; `F:gap_contested` rows.

**Acceptance**
- Against a seeded job with one red line: `POST /jobs/<id>/contests` with a true fact that is in the Master Resume returns `match` and the matching line; confirming makes the line traced and `GET …/artifacts/pdf` downloads again.
- With "Not on my Master Resume yet", confirming adds a dated "added by you" bullet to `Twin/02_Resume_System/Master_Resume.md` and `git log -1` in Twin shows `twin(app): add fact to …`.

---

#### WP A13: Truth view, contest panel, honest gaps

| | |
|---|---|
| Wave | A-5 |
| Features | PRE-2 (UI), PRE-3 (UI), UX-D6, UX-D7 (contest in place) |
| Depends on | A11, A12 merged |
| Size | ~600 |

**Owns**
- `web/src/jobs/job/TruthView.tsx` (replaces the placeholder), `web/src/jobs/job/{TruthLine,SourceBox,ContestPanel,GapsPanel,CandidatesPicker}.tsx` (new), `web/src/jobs/job/truth.css`
- `web/src/test/fixtures/provenance.json`, tests, `web/e2e/truth.spec.ts`, `scripts/e2e_seeds/a3_truth.py`

**Reads**: UI spec §4.5 Prepare (truth view, contest panel, honest gaps), demo Prepare markup and copy (legend, source box, red-line buttons, contest states), TP §4.4.

**Contracts**: `GET /jobs/{id}/resume/provenance`, `POST …/lines/{n}/remove`, `GET …/candidates`, `POST …/replace`, `GET /jobs/{id}/gaps`, `GET /master-resume/sections`, `POST /jobs/{id}/contests`, `POST /contests/{id}/confirm`, `GET /estimate?action=contest|resume_edit`.

**Instrumentation**: server-side only.

**Steps**
1. `TruthView`: legend "green traced · blue reworded · red no source"; lines grouped by section; `TruthLine` per line with the class tint (UI spec colours via theme classes `.line-traced/.line-reworded/.line-red`); reworded lines show bold `keywordsAdded` and a `SourceBox` (file name, word diff: `del` struck through, `ins` green, footer "Wording only · number unchanged · keyword added" assembled from `numbersOk` and `keywordsAdded`); red lines show "No source in your Master Resume or lane files. Download is blocked." and three buttons **Remove line** (with "est. $X" from `resume_edit`), **Replace with closest true bullet** (opens `CandidatesPicker`), **I have this experience** (opens `ContestPanel` for that line). Resolved lines are hidden (they're no longer in the current version).
2. `ContestPanel` (opens below the bullets): "What did you do?" textarea (10–1000 chars), "Where?" select (`GET /master-resume/sections` + "Not on my Master Resume yet"), "Proof link (optional)"; **Check against Master Resume · est. $X** (estimate `contest`, PL-D12), Cancel. States exactly as UI spec: checking (progress); **match found** (green border, the matching line, "uses your wording; any number must appear in that line", **Update resume**, Edit); **not in Master Resume** (warning border, "+ <text>" with section, "added by you today" and proof, **Add to Master Resume and update resume**, Edit wording → textarea prefilled → sent as `editedText`); **rejected** (red border, `reason` and `numberProblems`, Edit). After confirm: toast "Resume updated. <n> lines still need a source." or "Every line traced. Download unlocked."; reload provenance and gaps.
3. `GapsPanel` (side column, "Honest gaps"): each open gap with its suggestion and **Contest this gap** (opens `ContestPanel` with `gapKey`); after contests: "None open".
4. Errors: 409 `spend_cap` → inline notice with a link to Settings; 409 `stale` → "Your Master Resume changed since the check. Check again." with a **Check again** button.

**Tests**: Vitest for each line class, SourceBox diff rendering, ContestPanel state machine (mock api), GapsPanel empty state.
`e2e/truth.spec.ts` (seed `a3_truth.py`: a ready job whose current tex has one invented bullet → provenance with one red line): red line visible and Download PDF disabled; **I have this experience** → "Not on my Master Resume yet" → Check → Add to Master Resume and update resume → line turns green, Download PDF enabled; the fake Twin copy contains the dated bullet.

**Acceptance**
- On a job with an invented bullet, the red line shows three actions; contesting with a real fact unlocks Download PDF; the Twin Master Resume shows the "added by you" line only when you chose "Not on my Master Resume yet".

---

#### WP A14: Phase A close-out

| | |
|---|---|
| Wave | A-5 |
| Features | Docs and cleanup; removes the extension board (PB-D27: the board lives in the web UI) |
| Depends on | A10, A11 merged |
| Size | ~400 code (deletions mostly) + docs |

**Owns**
- `docs/architecture/adr/0017-…` through `0036-…` (new files, one per ADR in TP §2.6, using `0000-template.md`; content = the ADR text from TP, Status "Accepted"), `docs/architecture/adr/README.md` (add an index table if it has none), `docs/architecture/adr/0002-profile-folder-and-committed-rules.md` (Status line only: "Accepted; amended by 0022"), `docs/architecture/architecture.md` (banner at the top: "v1 architecture. For v2 see docs/plans/product_technical_plan.md §2 and ADRs 0017–0036."), `docs/plans/roadmap-v2.md` (banner: "Superseded where it differs by product_brief_v2.md and the v2 plans."), `docs/plans/product_technical_plan.md` (ADR-0023 group table fix only: `truth_fix`, `autofix` → resume; `audit`, `score` → audit)
- `README.md` (status, how to start the service and open `/app/`, how to build web and extension, links)
- `scripts/smoke/a_core.py` (new: Phase A smoke checks, Section 6.4)
- `extension/src/board/**` (delete), `extension/vite.config.ts` (remove the `board` entry), `extension/src/options/**` (keep port + token only; delete `Models.tsx` and its test), `extension/src/popup/Popup.tsx` (add **Open twin** link → `http://127.0.0.1:<port>/app/today`, opens a new tab), `extension/public/manifest.json` (version `0.2.0`, name "twin")

**Steps**: write the ADR files; update docs; delete the board page and its tests; trim options; add the popup link; run all checks.

**Acceptance**
- `docs/architecture/adr/` contains 0017–0036; README explains `/app/`.
- Rebuilding and reloading the extension: the board page is gone, Options shows only port and token, the popup has **Open twin**.

---

**End of Phase A: what Priya can use.** The web UI at `/app/` for daily work on captured jobs (lists, board with Offer and rejection stages, job page with Decide and Prepare, resume editing, truth view with contest, funnel), settings for six model groups, the Twin read live, ~160 past applications imported with a fast Set status list, and full local traces of every model call and decision.

<a id="53-phase-b"></a>
### 5.3 Phase B

Phase B ends with: twice-daily zero-token scans of tracked companies, Discover grouped into Worth a look / Maybe / Skip with fresh, warm, repost and above-band signals, "Why didn't I see…?", board health with Retry and Update board link, Evaluate (one or all, with an estimate), LinkedIn alert import, and Companies with add-by-name and suggestions. JobRadar can be retired.

---

#### WP B1: Vendor career-ops

| | |
|---|---|
| Wave | A-5 (runs beside A13 and A14, PL-D18) |
| Features | Brief §5 RUN mode, licence (NOTICE) |
| Depends on | Waves A-1…A-4 merged |
| Size | ~300 hand-written + ~11 MB vendored files |

**Owns**: `scripts/vendor_career_ops.py` (new), `vendor/career-ops/**` (new), `vendor/README.md` (new), `NOTICE.md` (new), `.gitattributes` (new or edit), `.gitignore` (add `vendor/career-ops/node_modules/`, `vendor/career-ops-tests/`), `service/tests/bridge/__init__.py`, `service/tests/bridge/test_vendor_manifest.py` (new).

**Reads**: TP ADR-0024, brief §5 and §7.

**Steps**
1. `scripts/vendor_career_ops.py`:

```python
"""Vendor career-ops at a pinned commit (TP ADR-0024). Usage:
    uv run --project service python scripts/vendor_career_ops.py --commit 35b7c53 [--tests]
Downloads the tarball into a fresh temp dir, extracts with tarfile's 'data' filter, copies the kept set into
vendor/career-ops/, writes VENDOR.json. Never runs anything from the archive."""
KEEP_DIRS = ["lib", "providers", "plugins", "modes", "templates", "config", "web/src/lib/apply"]
KEEP_ROOT_GLOBS = ["*.mjs", "LICENSE", "package.json", "package-lock.json", ".nvmrc"]
KEEP_DOCS = "docs/*.md"
URL = "https://codeload.github.com/career-ops-hq/career-ops/tar.gz/{commit}"
```

   - Resolve the short commit to the full sha with `gh api repos/career-ops-hq/career-ops/commits/<short> --jq .sha` (fail with a plain sentence if `gh` is missing).
   - Download with `urllib.request` to `tempfile.mkdtemp()`; `tarfile.open(...).extractall(dest, filter="data")`.
   - Delete `vendor/career-ops/` (except `node_modules/`) before copying; copy the kept set; write `VENDOR.json` (TP ADR-0024 shape; hashes over file bytes; paths with `/`).
   - `--tests`: extract `tests/` into `vendor/career-ops-tests/` (git-ignored).
2. Run it for `35b7c53`. Commit the copy in **one** commit `vendor: add career-ops 1.38.0 @35b7c53` separate from the script commit.
3. `.gitattributes`: `vendor/** -text`.
4. `NOTICE.md`: header, MIT licence text reference (`vendor/career-ops/LICENSE`), copyright line, and a table of every RUN / PORT / ADAPT source from brief §7 with the career-OS file that uses it (fill PORT/ADAPT targets from TP §4 and this plan; mark not-yet-built ones "planned").
5. `vendor/README.md`: how to install (`cd vendor/career-ops; npm ci --omit=dev; npx playwright install chromium`), how to upgrade (re-run the script with a new commit, review the diff, run the bridge tests).
6. `test_vendor_manifest.py`: re-hash every file under `vendor/career-ops/` except `node_modules/`; compare to `VENDOR.json` (missing, extra, changed → list them).

**Acceptance**
- `vendor/career-ops/scan.mjs`, `vendor/career-ops/LICENSE` exist; `VENDOR.json` commit starts `35b7c53`.
- `cd vendor/career-ops; npm ci --omit=dev; node scan.mjs --help` prints the usage block.
- `uv run pytest -q tests/bridge/test_vendor_manifest.py` passes; changing one byte in a vendored file makes it fail.

---

#### WP B2: Phase B contracts

| | |
|---|---|
| Wave | B-1 |
| Features | Contracts for DIS-*, CMP-*, tasks |
| Depends on | Phase A merged |
| Size | ~600 |

**Owns**
- `service/src/career_os/db/migrations/009_discover.sql` (TP §3.5 exact), `service/tests/db/schema.snapshot.sql` (regenerate)
- `service/src/career_os/domain/types.py` (add `TaskKind`, `TaskStatus`, `TriageGroup`, `CompanyTier`, `BoardHealth` per TP §3.7)
- `service/src/career_os/domain/contracts/{discover,companies,tasks}.py` (new; every TP §4.5/§4.6 model; `TaskOut` moves from `contracts/platform.py` to `contracts/tasks.py` with a re-export left in `platform.py`)
- `service/src/career_os/api/{discover,scans,companies,boards,suggestions}.py` (new; every endpoint as a `501 not_implemented` stub with the right request/response models), `service/src/career_os/api/tasks.py` (now real: list/get from `worker_tasks`), `service/src/career_os/app.py` (mount)
- `service/src/career_os/db/repos/tasks.py` (new: `enqueue(kind, args, requested_by) -> int`, `claim_next() -> Row | None` (`UPDATE … SET status='running', started_at=?, attempts=attempts+1 WHERE id = (SELECT id FROM worker_tasks WHERE status='queued' ORDER BY requested_at LIMIT 1) RETURNING *`), `finish(id, status, result, error)`, `get(id)`, `list(kind, status, limit)`, `running_or_queued(kind) -> Row | None`, `fail_orphans()` (running → failed "service restarted"))
- `service/src/career_os/worker/tasks.py` (new: the lane runner), `service/src/career_os/worker/task_handlers/__init__.py` + stub modules `scan.py`, `boards.py`, `companies.py`, `suggestions.py`, `discover.py`, `liveness.py` (each `HANDLERS: dict[str, Handler] = {}` until its WP fills it), `service/src/career_os/worker/loop.py` (add the `tasks` lane; call `TasksRepo.fail_orphans()` at start)
- `service/src/career_os/bridge/__init__.py` (docstring), `bridge/ingest.py` (**contract stub**: signatures below raising `NotImplementedError`), `worker/hooks.py` (new: `after_scan(src, new_result_ids: list[int]) -> None: pass`)
- `shared/types/{discover,companies}.ts` (new, TP §4.5/§4.6 exact), `shared/types/index.ts` (exports), `shared/types/common.ts` (no change unless TaskOut moved: keep it in common)
- `service/tests/factories.py` (append `company`, `scan_run`, `scan_result`, `task`), `service/tests/api/openapi.snapshot.json` (regenerate), `service/tests/worker/test_tasks_lane.py` (new), `service/tests/api/test_tasks_api.py` (new)

**Contracts (new, binding for B4–B6)**

```python
# worker/task_handlers/__init__.py
Handler = Callable[[TaskContext], dict]          # returns the task's `result` JSON


@dataclass(frozen=True)
class TaskContext:
    cfg: Config
    rules: Rules
    repo: Repo
    task_id: int
    args: dict


def all_handlers() -> dict[str, Handler]:
    from career_os.worker.task_handlers import boards, companies, discover, liveness, scan, suggestions
    merged: dict[str, Handler] = {}
    for mod in (scan, boards, companies, suggestions, discover, liveness):
        merged.update(mod.HANDLERS)
    return merged
```

```python
# bridge/ingest.py (stub; implemented by WP B4). B3 creates bridge/paths.py in the same wave, so the stub
# imports RootPaths for type checking only:
from __future__ import annotations
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from career_os.bridge.paths import RootPaths
    from career_os.rules import Rules


def ingest_new_history_rows(src, paths: RootPaths, rules: Rules, settings: dict[str, str], *,
                            scan_run_id: int | None, source_label: str) -> list[int]:
    """Read scan-history.tsv from the stored cursor, insert new scan_results (triaged), advance the cursor,
    call worker.hooks.after_scan, return the new scan_results ids."""
    raise NotImplementedError
```

`worker/tasks.py`:

```python
def run_one(cfg, rules, repo) -> bool:
    """Claim the oldest queued task and run its handler inside obs.events.span('worker', 'task.<kind>').
    Unknown kind → failed 'no handler for <kind>'. Handler exceptions → failed with a plain sentence
    (BridgeUnavailable message as is; others '<Type>: <message>' redacted). Returns False if nothing queued."""
```

**Acceptance**: migrations apply on a copy of the live DB; every new endpoint returns 501 with `code: not_implemented`; `POST` a task row by hand with kind `scan` → the lane marks it `failed` "no handler for scan"; `GET /tasks` lists it.

---

#### WP B3: Bridge core

| | |
|---|---|
| Wave | B-1 |
| Features | DIS-1/2/6/8, CMP-2/3, PPL-4 plumbing |
| Depends on | Phase A merged (vendor lands in parallel; tests use fake node scripts) |
| Size | ~650 |

**Owns**: `service/src/career_os/bridge/{paths,env,runner,scripts,readers,writers}.py` (new), `service/src/career_os/api/health.py` (node + careerOps blocks), `service/tests/bridge/{test_runner,test_env,test_readers,test_writers,test_scripts}.py` (new), `service/tests/fixtures/fake_node/*.mjs` (new), `service/tests/fixtures/bridge/*` (new: hand-made TSV/JSON samples).

**Reads**: TP ADR-0025, TP §4.20; career-ops `lib/scan-history-columns.mjs`, `lib/tsv-formula-escape.mjs`, `templates/portals.example.yml`, `config/profile.example.yml` (from GitHub with `gh api … -H "Accept: application/vnd.github.raw"` since `vendor/` lands in the same wave).

**Instrumentation**: `runner.run` emits `E:bridge.<script-key>` (span: `detail = {exitCode, durationMs, stderrTail}` redacted). Callers pass `task_id`.

**Steps**
1. `paths.py`:

```python
@dataclass(frozen=True)
class RootPaths:
    root: Path

    @classmethod
    def for_cfg(cls, cfg) -> "RootPaths":
        p = cls(cfg.data_dir / "career-ops-root")
        for d in (p.root, p.root / "config", p.root / "data", p.root / "imports", p.root / "tmp"):
            d.mkdir(parents=True, exist_ok=True)
        if not (p.root / "data" / "blacklist.md").exists():
            (p.root / "data" / "blacklist.md").write_text("", encoding="utf-8")
        return p

    portals = property(lambda s: s.root / "portals.yml")
    profile = property(lambda s: s.root / "config" / "profile.yml")
    applications = property(lambda s: s.root / "data" / "applications.md")
    scan_history = property(lambda s: s.root / "data" / "scan-history.tsv")
    pipeline = property(lambda s: s.root / "data" / "pipeline.md")
    portal_health = property(lambda s: s.root / "data" / "portal-health.tsv")
    scan_runs = property(lambda s: s.root / "data" / "scan-runs.tsv")

    def tmp_file(self, stem: str, suffix: str) -> Path:
        return self.root / "tmp" / f"{stem}-{uuid.uuid4().hex[:8]}{suffix}"
```

2. `env.py` per TP ADR-0025 (+ `vendor_dir(cfg) -> Path = cfg.repo / "vendor" / "career-ops"`, `node_path() -> str` raising `BridgeUnavailable("Node.js 22 or newer is not installed or not on PATH.")`, `check() -> dict` for health: node version via `node --version` (≥ 22.13), `VENDOR.json` commit, `node_modules` present, Playwright Chromium present: `PLAYWRIGHT_BROWSERS_PATH` or `%LOCALAPPDATA%\ms-playwright\chromium-*`).
3. `runner.py` per TP ADR-0025 (Windows tree kill with `taskkill /T /F /PID`). Signature `run(cfg, src, script_key, args, *, timeout_s, stdin=None, task_id=None) -> BridgeResult`; looks the script up in `scripts.SCRIPTS[script_key].file`; refuses anything else.
4. `scripts.py`: one dataclass per TP §4.20.2 row with `file`, `timeout_s`, `build_args(**kw) -> list[str]`; plus the high-level functions of TP §4.20.1 (`run_scan`, `fetch_jd`, `discover_ats`, `discover_new_companies`, `company_funded`, `linkedin_join`, `linkedin_import`, `check_liveness`) that write inputs, call `runner.run`, and parse outputs with `readers`.
5. `readers.py`:

```python
SCAN_HISTORY_COLUMNS = ("url", "first_seen", "portal", "title", "company", "status", "location", "fingerprint",
                        "posted_at", "trust_score", "trust_flags", "normalized_company", "requisition_id",
                        "language", "listing_key")
_FORMULA = re.compile(r"^'*[=+\-@]")


def unescape_cell(cell: str) -> str:
    """Port of career-ops lib/tsv-formula-escape.mjs unescapeFormulaCell."""
    return cell[1:] if cell.startswith("'") and _FORMULA.match(cell[1:]) else cell


def read_scan_history(path: Path, from_line: int = 0) -> tuple[list[ScanHistoryRow], int]:
    if not path.exists():
        return [], 0
    lines = path.read_text(encoding="utf-8").replace("\r\n", "\n").split("\n")
    start = 1 if lines and lines[0].startswith("url\t") else 0
    data = [ln for ln in lines[start:] if ln.strip()]
    rows = []
    for ln in data[from_line:]:
        cells = [unescape_cell(c) for c in ln.split("\t")]
        cells += [""] * (len(SCAN_HISTORY_COLUMNS) - len(cells))
        rows.append(ScanHistoryRow(*cells[: len(SCAN_HISTORY_COLUMNS)]))
    return rows, len(data)


def parse_receipt(stdout: str) -> ScanReceipt:
    line = stdout.strip().splitlines()[-1]
    data = json.loads(line)
    if data.get("version") != "careerops.scan.receipt@1":
        raise ValueError("career-ops receipt version changed")
    return ScanReceipt(**{k: data.get(k) for k in ScanReceipt.__dataclass_fields__})
```

   Plus `read_portal_health` (latest per company), `parse_liveness(stdout)` (TP §4.20.2 regex), `parse_discover_ats(stdout)`, `parse_linkedin_join(stdout)`, `parse_linkedin_import(stdout)`.
6. `writers.py`: `write_portals(paths, companies: list[CompanyForScan], s: ScanSettings, lane_titles: list[str])`, `write_profile(paths, name, location, years, lane_labels)`, `write_applications(paths, rows)`. JSON text with the `#` header (TP §4.20.3). `location_filter` keys: copy them from `templates/portals.example.yml` lines ~196–230 at `35b7c53`; if the example's keys don't map cleanly from `scan.locations`, **STOP and report** with the excerpt.
7. `api/health.py`: fill `node` and `careerOps` from `env.check()`.

**Tests**
- `test_env.py`: the child env contains only allowlisted keys + `CAREER_OPS_ROOT`, `NO_COLOR`, `FORCE_COLOR`; with `ANTHROPIC_API_KEY`/`SERVICE_TOKEN` set in `os.environ`, they are absent from the child env.
- `test_runner.py` (skip if no `node`): fake scripts in `fixtures/fake_node/`: `ok.mjs` prints JSON and exits 0; `partial.mjs` exits 2; `fatal.mjs` writes to stderr and exits 1; `sleep.mjs` sleeps 10 s with a 1 s timeout → `exit_code == -1` and the process is gone; `env.mjs` prints `process.env` → no secrets; cwd is the data root; stderr tail is redacted (`sk-ant-…` in stderr → masked).
- `test_readers.py`: header present / absent / shorter than rows; formula-escaped cells (`'=SUM(1)` → `=SUM(1)`, `''=x` → `'=x`); CRLF; receipt ok / wrong version; liveness text sample.
- `test_writers.py`: golden files for portals (two companies, one with api), profile, applications (status mapping table TP §4.20.3); no `.env` written to the root.

**Acceptance**: `GET /health` shows `node.ok: true` with your version and `careerOps.ok` false until B1 merges and `npm ci` runs (then true).

---

#### WP B4: Tasks lane, scheduled scans, ingest, triage

| | |
|---|---|
| Wave | B-2 |
| Features | DIS-1, DIS-2 (via `--verify`), DIS-3, DIS-4 (fresh, repost, above band), DIS-5 data, SET-2 keys |
| Depends on | B1, B2, B3 merged |
| Size | ~700 |

**Owns**: `service/src/career_os/worker/task_handlers/scan.py`, `worker/task_handlers/liveness.py`, `worker/schedule.py` (scan slots), `worker/housekeeping.py` (add the liveness re-check), `bridge/ingest.py` (implement), `domain/triage.py` (new), `domain/lanes.py` (add `lane_points()` only), `domain/reposts.py` (new), `db/repos/scans.py` (new), `api/scans.py` (implement), `api/status.py` (scan block), `domain/settings.py` + `api/settings.py` + `db/repo.py` (`ensure_default_settings`) for the `scan.*` keys (TP §3.6), `service/tests/domain/{test_triage,test_reposts}.py`, `service/tests/bridge/{test_ingest,test_scan_live}.py`, `service/tests/worker/test_schedule.py`, `service/tests/fixtures/bridge/live/*` (captured).

**Contracts**: TP §4.5 (`ScanStatus`, `ScanRunOut`), triage rules (TP §4.5), ingest signature (B2), settings (TP §3.6 scan rows).

**Instrumentation**: scan task inside `span(src, "scan", "run", task_id=…)` with `detail = receipt counts`; status `partial` on exit 2; `D:triage` per inserted row (`subject_type="scan_result"`, `rule_ref = rule_ref(rules, "lanes.json")`, inputs `{title, location, postedAt, settings: {titlesExclude, locations, aboveBand}}`, `result_key` = group); board health changes `E:board_health.changed` (`detail={company, from, to, reason}`).

**Steps**
1. **Live verification first.** With the vendored copy installed (`npm ci --omit=dev`), create a temp root with `RootPaths`, write a 2-company `portals.yml` (Anthropic and one Lever board) and `profile.yml`, run `scan.mjs --since 3 --json --quiet --dry-run` through `runner.run`; save stdout and the files it wrote to `tests/fixtures/bridge/live/` (redact nothing personal: these are public postings). Compare with TP §4.20.4. Any difference (receipt keys, history columns, health format, above-band marker) → **STOP and report** with the captured files.
2. `domain/lanes.py lane_points(lanes, title) -> dict[str, int]` (same rule evaluation `classify_lane` uses; refactor `classify_lane` to call it).
3. `domain/triage.py` per TP §4.5 with explicit thresholds: `worth` if max lane points ≥ 3 and `location_ok is True` and not (above band and `aboveBand == "hide"`); `maybe` if max points in 1–2, or `location_ok is None` (unclear), or above band with `label`; else `skip`. Title exclusions (whole-word, case-insensitive, from `scan.titlesExclude`) → `skip` with reason "Senior / Staff title". `location_ok`: `True` if any `scan.locations` entry appears (case-insensitive) or the text contains `remote` together with `us|usa|united states`; `None` if empty or bare "Remote"; else `False`. Reason sentence: `"<lane label> title · <location verdict>"`.
4. `domain/reposts.py` (PL-D16):

```python
def repost_counts(rows: list[ScanHistoryRow], now: date, window_days: int = 90) -> dict[str, int]:
    """url → number of distinct earlier URLs with the same (normalized_company, fingerprint or listing_key)
    first seen within window_days. Port of the detect-reposts.mjs rule."""
```

5. `bridge/ingest.py`: read rows from `settings["bridge.scanHistoryOffset"]` (default 0); skip rows already in `scan_results` (`url_norm` via `domain.dedupe.norm_url`); `co_status == "added"` → triage; `skipped_*` → `triage_group = "filtered"` and no decision; signals: `repostCount`, `aboveBand` (from the marker found in step 1), `warmCount` = 0 (computed at read time by B6), `triggerContactIds` = []; `company_id` by `name_norm` match; insert and advance the offset in one transaction; call `worker.hooks.after_scan`. Returns new ids.
6. `worker/task_handlers/scan.py`: handler `scan`: write portals/profile from `companies` + settings → `run_scan` → insert `scan_runs` (status from exit code) → `ingest_new_history_rows` → update board health from `portal-health.tsv` and receipt `errors` (`health='failing'`, `failing_since` kept from the first failure, `health_reason` = error text; companies not in errors with a scanned board → `ok`) → result `{scanRunId, added, filtered, boardErrors}`. Also handles `retry_board` (`--company <name>`) and `retry_all` (one run with only failing companies enabled in a temporary portals.yml): register all three kinds in `HANDLERS`.
7. `worker/schedule.py`: enable scan slots (TP ADR-0026) reading `scan.times`; `LastRuns.scan_started_at` = latest `scan_runs.started_at`.
8. `worker/task_handlers/liveness.py` + housekeeping: daily, `check_liveness` for saved jobs with a URL, posted within 30 days, in `queue`/`to_apply`; expired → `status_detail = "Posting closed"` (no column change; the UI shows it) and `E:housekeeping.liveness`.
9. `api/scans.py`: `POST /scans` (409 busy with the running task in the body), `GET /scans/latest`. `api/status.py`: scan block (`lastAt`, `nextAt` from `scan.times`, `running`).
10. Settings: add TP §3.6 `scan.*` keys + `bridge.scanHistoryOffset` (not editable) to defaults and validation.

**Tests**: triage table-driven (15 cases), reposts, ingest from the live fixture (rows inserted once; offset advanced; second ingest inserts nothing; filtered rows kept as `filtered`), scan handler with a fake runner (exit 0, 2, 1 → scan run status ok/partial/failed, health updates), schedule slots (07:00/13:00, catch-up once), `POST /scans` busy.

**Acceptance**
- Add two companies by SQL (or wait for B5) and click nothing: at the next slot (or `POST /scans`), a `scan_runs` row appears with counts and `scan_results` rows grouped worth/maybe/skip/filtered.
- `GET /status` shows `scan.running: true` during the run and `lastAt` after.

---

#### WP B5: Companies, board health, suggestions

| | |
|---|---|
| Wave | B-2 |
| Features | CMP-1, CMP-2, CMP-3, DIS-6 (retry, retry all, update link), PB-D25 seed |
| Depends on | B1, B2, B3 merged |
| Size | ~650 |

**Owns**: `service/src/career_os/api/{companies,boards,suggestions}.py` (implement), `db/repos/companies.py` (new), `worker/task_handlers/{companies,suggestions,boards}.py` (`companies.py`: the `discover_ats` handler; `suggestions.py`: `discover_new` and `company_funded`; `boards.py`: no handler, only `board_status(row, last_error, task) -> BoardStatus` used by `api/boards.py`, since B4 updates health inside `scan.py`), `scripts/seed_companies.py` (new), tests `service/tests/api/{test_companies_api,test_boards_api,test_suggestions_api}.py`, `service/tests/scripts/test_seed_companies.py`.

**Contracts**: TP §4.6.

**Instrumentation**: `E:bridge.discover_ats|discover_new|company_funded` via the runner; `E:board_health.retry`/`retry_all` on request.

**Steps**
1. `CompaniesRepo`: CRUD with `name_norm = domain.dedupe.company_key(name)` (use the existing helper; check its name in `domain/dedupe.py`); `open_roles` = count of `scan_results` (not dismissed, last 30 days) + jobs not closed for that company; `people_count` = contacts whose company key matches (Phase A/B contacts table, old schema is fine: count by `company` text).
2. `POST /companies/discover`: queue `discover_ats` with `{names}`; handler writes `tmp/companies-*.yml` (JSON-as-YAML `{"companies":[{"name":…}]}`), runs `discover-ats.mjs --in <file>` (never `--write`), returns `DiscoverBoardsResult` built from `resolved[]` (map provider/careers URL/api URL/open roles from the JSON; the shape is captured in B4's live fixture step; if absent, capture it here and STOP if it differs from TP).
3. `POST /companies/bulk`: insert resolved entries (default tier B), skip duplicates by `name_norm`.
4. Board status for `GET /boards/health`: `retrying` if a `retry_board` task for it is queued/running; `moved` if the last error contains `404` and the company was `ok` at some earlier scan; else `not_responding` for `failing`.
5. Suggestions: `refresh` queues `discover_new` and `company_funded` tasks; handlers upsert `company_suggestions` (`seen` from discover-new-companies output, `funded` from company-funded JSON: name, round, date, source URL); skip names already tracked. `add` → insert company (source `suggested` or `funded`) + status `added`; `dismiss` → status `dismissed`.
6. `scripts/seed_companies.py --csv <file> [--tier B] [--resolve] [--apply]`: CSV columns `name[,careers_url[,tier]]`. Without a URL and with `--resolve`, runs discover-ats in batches of 25. Dry run by default (prints the table). The JobRadar list: Priya exports it to CSV (Section 7 runbook says how to find it); the script does not read JobRadar's database.

**Tests**: CRUD + duplicate 409; discover task with a fake runner returning a captured JSON → result shape; bulk; health statuses; suggestions refresh/add/dismiss; seed dry-run and apply.

**Acceptance**: `uv run --project service python scripts/seed_companies.py --csv companies.csv --resolve` previews boards; `--apply` adds them; `GET /companies` lists them with tiers.

---

#### WP B6: Discover backend

| | |
|---|---|
| Wave | B-2 |
| Features | DIS-4 (warm path count), DIS-5, DIS-7, DIS-8, PL-D11 |
| Depends on | B1, B2, B3 merged |
| Size | ~600 |

**Owns**: `service/src/career_os/api/discover.py` (implement), `db/repos/discover.py` (new), `worker/task_handlers/discover.py` (`evaluate_batch`), `service/tests/api/test_discover_api.py`.

**Contracts**: TP §4.5.

**Instrumentation**: `O:triage` on skip (chosen `skip`), restore (chosen `restore`), evaluate (chosen `evaluate`); `E:bridge.fetch_jd`, `E:bridge.linkedin_import`.

**Steps**
1. `GET /discover?days=7`: rows from `scan_results` where `job_id IS NULL AND dismissed_at IS NULL AND created_at ≥ now − days` (+ restored rows), grouped; `skip` group = triage `skip` or user-skipped; `fresh` = `posted_at` within 24 h; `companyTier` from companies; `warmCount` = contacts at the same company key (computed here); `sourceLabel` map TP §4.5; `evaluateAll.estimateUsd` = `GET /estimate?action=screen&count=<worth count>` logic (call the estimate function directly).
2. `POST /discover/{id}/evaluate`: duplicate check with `domain.dedupe` against jobs (409 `duplicate` with `jobId`); `bridge.scripts.fetch_jd(url)` (30 s) → `JobDraft(title, company, location, url, jdText, postedAt, source="scan")`; insert job (awaiting_screening); set `scan_results.job_id`; if the JD is empty, or `fetch_jd` raised `BridgeUnavailable` (Node or career-ops missing), the job is still created with `processing_status='needs_review'`, `review_reasons=["Job description could not be read. Paste it in the job page."]` (PL-D11), so Evaluate never fails just because the JD could not be fetched. Return `JobOut` (201).
3. `POST /discover/evaluate-all`: validate ≤ 50 ids → queue `evaluate_batch` → handler evaluates each (same function as step 2), result `{created, duplicates, failed}`.
4. Skip/restore: set `dismissed_at`/`restored_at` + `triage_group` (`skip` / `maybe`) and record overrides.
5. `GET /discover/filtered?runId`: rows with `triage_group='filtered'` for that run; reasons with counts and TP §4.5 labels; restoring a filtered row moves it to `maybe`.
6. `POST /discover/linkedin-alert`: `bridge.scripts.linkedin_import(text)` (writes `data/applications.md` first) → on success `ingest_new_history_rows(..., scan_run_id=None, source_label="LinkedIn alert")` → `AlertImportOut`; career-ops `error` → 422 with its message.

**Tests**: grouping and signals; evaluate with fetch_jd hit/miss (fake runner); duplicate 409; evaluate-all task; skip/restore overrides recorded; filtered reasons; alert import with a fake runner + fake history rows.

**Acceptance**: after a real scan, `GET /discover` returns grouped rows; `POST /discover/<id>/evaluate` creates a job with a JD and screening starts; `GET /jobs/<id>` shows `source: "scan"`.

---

#### WP B7: Discover UI

| | |
|---|---|
| Wave | B-3 |
| Features | DIS-1…8 (UI), UI §4.2 |
| Depends on | B4, B5, B6 merged |
| Size | ~700 |

**Owns**: `web/src/jobs/DiscoverTab.tsx` (replaces the placeholder), `web/src/jobs/discover/{ScanStrip,ResultGroup,ResultRow,WhyPanel,BoardHealthPanel,AlertPanel,EvaluateAllButton}.tsx`, `web/src/jobs/discover/discover.css`, `web/src/jobs/JobsPage.tsx` (Discover count only), fixtures/tests, `web/e2e/discover.spec.ts`, `scripts/e2e_seeds/b1_discover.py`.

**Reads**: UI spec §4.2, demo Discover screen (all copy), TP §4.5–4.6.

**Steps**
1. `ScanStrip`: "Morning scan done 7:04" / "Scan done just now" / "Scanning…" (poll the task); "N companies · M boards"; "S seen → A new → F passed filters"; "D closed postings dropped"; "$0.00"; "Next scan 13:00"; **Scan now** (POST → task → poll every 2 s → reload). Failed run → warning tone with reason + **Retry**.
2. Groups: Worth a look (open), Maybe (open), Skip (collapsed, "kept so you can overrule"). Row: title; company · location · tier · source; freshness chip (green < 24 h); one signal chip by priority warm (pink "You know N") › trigger › repost ("Reposted · 2nd time", orange) › above band ("Asks 3+ yrs", orange); **Evaluate** (the call returns as soon as the job exists; toast "Evaluating… screening costs about $0.01.", then navigate to `/app/jobs/<id>/decide`, which polls until screening finishes); **Skip** / **Restore** (in Skip group).
3. **Evaluate all N worth a look · est. $X** (from `DiscoverOut.evaluateAll`) → task → toast "N jobs moved to In progress".
4. **Paste a LinkedIn job alert** → `AlertPanel` (text box "The alert email, as you received it", **Add jobs to Discover**, Cancel, "No Google account needed · $0.00") → toast "2 jobs added · 1 already tracked".
5. Side: `WhyPanel` ("Why didn't I see…?": filtered count, reason breakdown, **Show filtered** list with Restore); `BoardHealthPanel` (each failing board: name, reason, status chip Not responding / Retrying… / Working / Moved, **Retry**; **Retry all** in the header; **Update board link** when moved → inline URL input → PATCH company + retry).
6. Empty/loading/error states per UI spec.

**Tests/e2e** (seed: one scan run, 3 worth, 2 maybe, 2 skip, 4 filtered with two reasons, one failing board): groups render; skip moves a row; restore from Show filtered; Evaluate creates a job and lands on Decide (the fake service has no Node scan, so `fetch_jd` misses and the job shows the "paste the job description" review reason: assert that text); Retry on a board shows "Retrying…" (the e2e does not wait for the task, because the fake service has no real boards).

**Acceptance**: Jobs › Discover shows today's scan grouped, with board health and "Why didn't I see…?"; Evaluate and Evaluate all work and show costs before spending.

---

#### WP B8: Companies UI and scan settings

| | |
|---|---|
| Wave | B-3 |
| Features | CMP-1…3 (UI), SET-2 |
| Depends on | B4, B5 merged |
| Size | ~500 |

**Owns**: `web/src/jobs/CompaniesTab.tsx`, `web/src/jobs/companies/{CompanyTable,AddCompaniesPanel,SuggestionsPanel}.tsx`, `web/src/settings/ScanPanel.tsx` (replaces the null placeholder), tests, `web/e2e/companies.spec.ts`, `scripts/e2e_seeds/b2_companies.py`, `scripts/smoke/b_discover.py` (Phase B smoke checks, Section 6.4).

**Steps**
1. Table: Company · Tier (A/B/C select → PATCH) · Open roles · People you know · Board (provider + health chip); wide table scrolls inside its panel.
2. Add companies: textarea (one name per line) → **Find job boards** (task, progress) → preview rows (provider + open roles, or "No public job board found" with a careers URL input) → **Add N to tracked companies** (bulk).
3. Suggestions: "Seen by your scans, not tracked" and "Recently funded", each row **Add** / **Dismiss**; **Refresh suggestions** (task).
4. `ScanPanel` (Settings): scan times, titles include/exclude (comma lists), locations, years of experience, roles above your band (**Label them** / **Hide them**); line "N tracked companies · M job boards · edit them in Jobs › Companies.".

**Acceptance**: paste three company names, find boards, add them; change a tier; Settings › Scan saves times and filters, and the next scan uses them (check `data/career-ops-root/portals.yml`).

<a id="54-phase-c"></a>
### 5.4 Phase C

Phase C ends with: People › To contact (jobs and campaigns together), person pages with Last contacted and timeline, campaigns with "Later" triggers and the relationship-first sequence, Connections.csv warm paths marking jobs and Discover rows, the Reach step (people for this job, LinkedIn search strings, verified-fact drafts with Copy and I sent it), and the extension Person tab.

---

#### WP C1: Phase C contracts

| | |
|---|---|
| Wave | C-1 |
| Features | Contracts for PPL-*, CAM-*, RCH-*, CAP-1/2 |
| Depends on | Phase B merged |
| Size | ~650 |

**Owns**
- `service/src/career_os/db/migrations/010_campaigns_contacts.sql`, `011_people.sql` (TP §3.5 exact), `service/tests/db/schema.snapshot.sql`
- `service/src/career_os/domain/types.py` (`ContactStatus` new values, `ContactSource`, `StepKind`, `StepStatus`, `TriggerType`), `domain/likelihood.py` (`access_from_contacts` mapping below), `domain/models.py` (`Contact`/`ContactIn`/`ContactPatch` removed; `JobDetail.contacts: list[ContactSummary]`), `domain/card.py` (only if it compares old status strings)
- `service/src/career_os/domain/contracts/{people,campaigns,capture,reach}.py` (new; TP §4.7–4.10 exact)
- `service/src/career_os/api/contacts.py` (rewritten as stubs for TP §4.8 endpoints; old endpoints removed), `api/{people,steps,campaigns,triggers,imports,reach,capture}.py` (new stubs), `service/src/career_os/app.py` (mount)
- `service/src/career_os/worker/task_handlers/__init__.py` (add `connections` to `all_handlers()`), `worker/task_handlers/connections.py` (new, `HANDLERS = {}`)
- `service/src/career_os/db/repo.py` (contacts methods: delete the old ones; `contacts_for_job` returns `ContactSummary`-shaped rows with the new columns)
- `shared/types/{people,campaigns,capture}.ts` (new; TP §4.7–4.10, `ReachOut` etc. go in `people.ts`), `shared/types/core.ts` (`JobDetail.contacts: ContactSummary[]`, remove `Contact`, `ContactIn`, `ContactList`, `LegacyContactStatus`), `shared/types/index.ts`
- `web/src/test/fixtures/job_detail.json` (contacts shape), any web/extension file that referenced the removed types (list them in the report)
- `service/tests/factories.py` (append `contact`, `campaign`, `member`, `step`, `trigger`), `service/tests/api/openapi.snapshot.json`, existing tests that used old contact statuses (update values)

`access_from_contacts` (statuses are now the PPL-3 set):

```python
def access_from_contacts(statuses: Iterable[str]) -> Access:
    s = set(statuses)
    if "referred" in s:
        return "referral_committed"
    if s & {"replied", "warm", "referral_asked"}:
        return "conversation_active"
    if s:
        return "contact_identified"
    return "cold"
```

**Acceptance**: migrating a copy of the live DB keeps all jobs; the stubs return 501; the web UI and extension still build; all tests green.

---

#### WP C2: People domain (pure)

| | |
|---|---|
| Wave | C-1 |
| Features | PPL-1 (rank), PPL-3 (state machine), CAM-4 (trigger firing rules), CAM-5 (sequence scheduling), CAM-6 (daily cap rule) |
| Depends on | Phase B merged |
| Size | ~550 |

**Owns**: `service/src/career_os/domain/{contacts,contact_queue,triggers,sequences,linkedin_url}.py` (new), `rules/networking.json` (`defaultSequence`, `limits`), `service/src/career_os/rules.py` (`NetworkingRules.defaultSequence: list[SequenceStepRule]`, `limits: NetworkingLimits`), tests `service/tests/domain/test_{contacts,contact_queue,triggers,sequences,linkedin_url}.py`.

**Contracts**: TP §4.8 status machine and queue rank, §4.10 default sequence and trigger rules. `rules/networking.json` additions:

```json
"defaultSequence": [ "…exactly TP §4.10…" ],
"limits": { "connectionNoteChars": 300, "messageChars": 1000, "referralAskChars": 1000 }
```

**Steps**
1. `contacts.py`:

```python
TRANSITIONS: dict[str, set[str]] = {
    "later": {"ready"},
    "ready": {"note_sent", "later"},
    "note_sent": {"connected", "replied", "later"},
    "connected": {"replied", "referral_asked", "later"},
    "replied": {"warm", "referral_asked"},
    "warm": {"referral_asked"},
    "referral_asked": {"referred", "warm"},
    "referred": set(),
}
STEP_SENT_TO_STATUS = {"connection_note": "note_sent", "referral_ask": "referral_asked"}


def can_change(src: str, dst: str) -> bool: return dst in TRANSITIONS[src]


def after_step_sent(status: str, kind: str) -> str:
    """Status after the user marks a step sent. Other step kinds keep the status."""
    target = STEP_SENT_TO_STATUS.get(kind)
    return target if target and (status == target or can_change(status, target)) else status
```

2. `contact_queue.py`: `rank(rows: list[QueueCandidate], now, cap_used, cap) -> tuple[list[QueueRowOut], list[Decision]]` implementing TP §4.8 weights; candidates are plain dataclasses built by the API from SQL; one `Decision(kind="contact_queue_rank", subject_type="contact", …, result_key=f"rank:{n}")` per row.
3. `triggers.py`: `due_date_triggers(triggers, today)`, `job_opens_matches(triggers, contacts_by_id, company_id, company_key)`, `funded_matches(...)`, `fire(trigger, contact, cause) -> FireResult(new_status, woke_reason, step_kind, decision)`; woke reasons exactly "Job opened: <title>", "Raised <round>", "Date reached", "Marked ready".
4. `sequences.py`: `first_step(seq, start: datetime) -> PlannedStep`, `next_step(seq, sent: SentStep, status, job_open: bool) -> PlannedStep | None` honouring `after` (`start`, `sent`, `connected`, `job_opens`), `offsetDays`, `stopIfNoReply` (a nudge is the last step; after it, `None`).
5. `linkedin_url.py`: port of career-ops `lib/linkedin-url.mjs` (read it with `gh api …?ref=35b7c53` or from `vendor/career-ops/lib/linkedin-url.mjs`): `normalize(url) -> str | None` returning `https://www.linkedin.com/in/<slug>` (lower-case slug, no query, no trailing slash) or `None` for non-profile URLs; header comment credits the source; port its test cases from `vendor/career-ops-tests/` (run `scripts/vendor_career_ops.py --commit 35b7c53 --tests` locally to get them) into `test_linkedin_url.py`.

**Acceptance**: `uv run pytest -q tests/domain/test_contacts.py tests/domain/test_sequences.py …` pass; the default sequence in `rules/networking.json` matches CAM-5.

---

#### WP C3: Outreach drafting service and prompts

| | |
|---|---|
| Wave | C-1 |
| Features | RCH-2 (draft with verified facts and character limit), CAM-5 messages; brief principle 2 |
| Depends on | Phase B merged |
| Size | ~550 |

**Owns**: `service/src/career_os/prompts/outreach_note.py` (new; ADAPT `modes/contacto.md`, `modes/_writing.md`, `voice-dna.template.md` @35b7c53), `prompts/registry.lock.json`, `service/src/career_os/llm/schemas.py` (append `OutreachDraft`), `service/src/career_os/domain/facts.py` (new, pure: pick verified facts), `service/src/career_os/worker/drafting.py` (new), `service/tests/fixtures/fake_llm/OutreachDraft.json`, tests `service/tests/worker/test_drafting.py`, `service/tests/domain/test_facts.py`.

**Contracts**

```python
class OutreachDraft(BaseModel):
    text: str
    factsUsed: list[str]          # each must be one of the supplied fact lines, verbatim


@dataclass(frozen=True)
class DraftRequest:
    kind: StepKind
    contact_name: str
    contact_title: str
    company: str
    why_them: str
    job_title: str | None
    frame: str                    # from rules/networking.json firstMoves / Outreach_Message_Frames.md section
    char_limit: int
    facts: list[str]              # verified lines chosen by domain.facts
    instructions: str | None      # "Ask for a change" text, optional


@dataclass(frozen=True)
class DraftResult:
    text: str
    char_count: int
    over_limit: bool
    problems: list[str]
    llm_call_id: int
    run_uid: str


def draft_message(llm: Llm, profile: Profile, req: DraftRequest, subject: Subject) -> DraftResult: ...
```

**Steps**
1. `domain/facts.py`: `pick_facts(master_text, lane_texts, keywords, n=6) -> list[str]`: bullet lines from the Master Resume and lane files scored by keyword overlap with the company/job/JD keywords; ties by Master first; verbatim lines only.
2. Prompt `outreach_note` (version 1): system = ground-truth system text (same as screening: archetype + Master + lanes) + a "writing rules" block adapted from `modes/_writing.md` and the banned phrases of `voice-dna.template.md` (copy only the rules, not career-ops' persona text); user = the `DraftRequest` rendered with the frame text from Twin `06_Networking/Outreach_Message_Frames.md` (read the section whose heading matches `frame`, via the profile) and the limit; required output `OutreachDraft`. Rules in the prompt: no ask in `connection_note` and `question`; ≤ char limit; only the supplied facts; no numbers that are not in a fact.
3. `drafting.py`: call with group `outreach`; checks in code: every `factsUsed` item ∈ `req.facts`; `verify.numbers_preserved(text, " ".join(req.facts))` empty; `len(text) ≤ char_limit`. On a failed check, one retry with the problems appended to the user message (same `run_uid`). Second failure → return the draft with `problems` set and `over_limit` as computed (never truncate).
4. Fake fixture: a valid draft under 300 chars using one fixture fact.

**Tests**: facts picking; check failures trigger exactly one retry (stub queue); unknown fact → problem; numbers rule; over-limit flagged not truncated; trace rows carry `prompt_id="outreach_note"` and the subject.

**Acceptance**: with the fake provider, `draft_message` returns a ≤ 300-char note and `llm_calls` shows `outreach_note`.

---

#### WP C4: Contacts API

| | |
|---|---|
| Wave | C-2 |
| Features | PPL-1, PPL-2, PPL-3, CAP-2 save (`POST /contacts` with Add to / Contact when), CAP-1 instant check |
| Depends on | C1, C2, C3 merged |
| Size | ~650 |

**Owns**: `service/src/career_os/api/{contacts,people,capture}.py` (implement), `db/repos/contacts.py` (new), tests `service/tests/api/{test_contacts_api,test_people_queue,test_capture_api}.py`.

**Contracts**: TP §4.7, §4.8 (contacts, queue, status, tags, timeline).

**Instrumentation**: `D:contact_queue_rank` (deduped) on `GET /people/queue`; `F:outcome` (`detail.stage="reply"`) when status changes to `replied`; contact events for every change (`saved`, `status_changed`, `tagged`, `job_linked`, `campaign_added`).

**Steps**
1. `ContactsRepo`: create (normalise `linkedinUrl` via `domain.linkedin_url.normalize`; 409 duplicate on the unique index with `existing`), get detail (campaigns, jobs, steps, triggers, events ordered newest first), list with filters, patch, delete, set status (validate with `domain.contacts.can_change` → 422 "<from> → <to> is not a status change twin knows."), set tags (replace set; trim; ≤ 30 chars each; max 20).
2. `POST /contacts` with `addTo`/`contactWhen` (TP §4.8 defaults): job → `job_contacts` (role) + if `contactWhen=now` a `connection_note` step due now (`seq_job_id` set if free); campaign → `campaign_members` + sequence first step per `contactWhen` (`job_opens`/`date`/`ready` → status `later` + armed trigger, no step yet; `now` → status `ready` + first step due now, only if the contact has no active sequence, else member added without steps and the response lists the conflict in `contact.seq*`); later → status `later` + trigger per `contactWhen`.
3. `GET /people/queue`: candidates = due steps (status `scheduled|drafted`, `due_at ≤ end of today`), fired triggers whose step isn't sent, replied contacts without a sent step since the reply, plus job rows for jobs in `to_apply` with no linked contact (row with `action: "find_and_draft"`, `name` = "Hiring manager"); rank via `domain.contact_queue.rank`; `capToday.used` = connection notes sent today.
4. `POST /jobs/check`: run the code-only gates (`domain/gates.seniority_title_gate`, location/work-authorization code checks that need no model; reuse what `worker/screen.py` runs before the model call), `capabilityHint` from `lane_points`, `peopleCount`, duplicates from `domain.dedupe`.

**Tests**: create variants (job/campaign/later × now/job_opens/date/ready); duplicate; status machine 422; tags; queue order and cap; instant check.

**Acceptance**: save a person "for later, when a job opens at their company" via `POST /contacts`: they show as Later with an armed trigger; `GET /people/queue` ranks a due referral ask above a campaign note.

---

#### WP C5: Steps, campaigns, triggers API and hooks

| | |
|---|---|
| Wave | C-2 |
| Features | CAM-1…6, RCH-2 (I sent it), CAM-4 firing on scans and funding, JOB-1 reach state |
| Depends on | C1, C2, C3 merged |
| Size | ~650 |

**Owns**: `service/src/career_os/api/{steps,campaigns,triggers}.py` (implement), `db/repos/{steps,campaigns}.py` (new), `worker/hooks.py` (implement `after_scan`), `worker/housekeeping.py` (date triggers), `api/suggestions.py` (fire funded triggers on add), `db/repo.py` (`StepFacts.reach_sent` in the job summary), tests `service/tests/api/{test_steps_api,test_campaigns_api,test_triggers}.py`, `service/tests/worker/test_hooks.py`.

**Contracts**: TP §4.8 step endpoints, §4.10.

**Instrumentation**: `L` via `worker.drafting` on `/contact-steps/{id}/draft` (`F:regenerated` when a draft existed); `/sent` → `F:accepted` (sent == draft) or `F:edited` (`before` = draft, `after` = sent), `D:followup_timing` for the next planned step (`inputs` = sequence step + sent time, `result_key` = due date); `PATCH /contact-steps/{id}` → `O:followup_timing`; trigger fire → `D:trigger_fire`.

**Steps**
1. `/contact-steps/{id}/draft`: build `DraftRequest` (frame from `rules.networking.firstMoves` by the job's company type for job steps; `Referrer`/"Greeting" frames for campaign steps), call `draft_message`, store `draft_text`, `draft_llm_call_id`, status `drafted`. Daily cap: connection notes beyond `caps.newNotesPerDay` today → 409 `cap_daily_notes` "Daily cap of 5 new notes reached. This one is due tomorrow." and set `due_at` to tomorrow 09:00 local.
2. `/sent`: set `sent_text`, `sent_at`, status `sent`; contact `last_contacted_at = now`, status via `after_step_sent`; plan the next step with `domain.sequences` (campaign steps) or none (job steps: one note, then the referral ask after `connected`); contact event `step_sent`; release `seq_*` when the sequence ends.
3. Campaigns: CRUD (default `sequence` = `rules.networking.defaultSequence`), members add/remove (409 with `conflicts` for contacts in another active sequence when `startSequence`), detail with `when` text per member (TP §4.10).
4. Triggers: create/delete; `POST /contacts/{id}/ready`.
5. `worker/hooks.after_scan(src, ids)`: for each new `scan_results` row in `worth|maybe`, find armed `job_opens` triggers for contacts at that company (by `company_id` or company key) → fire (status ready, `woke_reason`, a `referral_ask` step due now linked to the campaign, `signals.triggerContactIds` updated on the scan result). Same for jobs created by Evaluate (call from `api/discover.py`? **No**: B6 owns it. Instead `after_scan` also runs when a job is created with `source="scan"` because Evaluate keeps the `scan_result_id`; firing on the scan result already covers it.)
6. `api/suggestions.py` add (funded) → fire armed `funded` triggers for that company.
7. Housekeeping: fire due `date` triggers daily.
8. `db/repo.py`: compute `reach_sent` for the job summary (`EXISTS (SELECT 1 FROM contact_steps WHERE job_id = j.id AND status = 'sent')`).

**Tests**: draft → sent → next step dates for the default sequence; cap; feedback rows; campaign conflicts; trigger firing on a synthetic scan ingest and on funded add; date trigger in housekeeping; job steps flip Reach to done.

**Acceptance**: mark a campaign note "I sent it": Last contacted becomes today, status Note sent, the next step (D+2 question after connected) is planned; a scan that finds a job at a saved person's company wakes them (status ready, "Job opened: …").

---

#### WP C6: Imports and Reach API

| | |
|---|---|
| Wave | C-2 |
| Features | PPL-4 (Connections.csv), CAM-2 (CSV, links), RCH-1 (people for this job, LinkedIn search strings) |
| Depends on | C1, C2, C3 merged |
| Size | ~650 |

**Owns**: `service/src/career_os/api/{imports,reach}.py` (implement), `worker/task_handlers/connections.py` (fill the stub C1 created; C6 does not edit `task_handlers/__init__.py`), `db/repos/imports.py` (new), tests `service/tests/api/{test_imports_api,test_reach_api}.py`, `service/tests/fixtures/connections/Connections.csv` (synthetic).

**Contracts**: TP §4.8 imports, §4.9.

**Instrumentation**: `E:bridge.linkedin_join`, `E:import.connections` (`detail={read, matched}`), `E:import.csv`.

**Steps**
1. `POST /contacts/import/connections` (multipart): save as `imports/Connections-<sha12>.csv`; record `connections_imports` row; queue `linkedin_join` task; handler: write `data/applications.md` and `portals.yml` (from companies), run `linkedin-join.mjs --csv … --portals-only`, map each matched connection (name, position, company, connected_on, profile URL if present) to a contact: upsert by `linkedin_url_norm` or (name + company key); set `in_connections=1`, `source="connections"`, `company_id`; **only matches are kept** (PPL-4); result `ConnectionsImportResult`. Re-importing the same file sha → the same result without duplicates.
2. CSV import: preview stores the upload in `data/tmp/csv-<token>.csv` (1 h), suggests a mapping by header names (`name|full name`, `title|position|headline`, `company|organization`, `linkedin|profile|url`, `email`, `notes`, `tags`); commit maps rows, skips duplicates, collects row errors.
3. Links import: normalise each URL; invalid → `invalid`; existing → `duplicates`; else create a contact with `name` = slug words title-cased ("jane-doe-12ab" → "Jane Doe"), `source="pasted_link"`, optional campaign.
4. `GET /jobs/{id}/reach`: `firstMove` from the job's card (`first_move`, company type labels); `suggested` = contacts at the company: `in_connections` first, then saved, then tags `alumni`/`ex-deloitte` (case-insensitive), with `why`; `rolesToFind` = `rules.networking.targetOrder` with search strings (TP §4.9); `charLimit` from `limits.connectionNoteChars`.
5. `POST /jobs/{id}/reach/people` (link existing or create + link with role); `POST /jobs/{id}/reach/draft` → create a job `connection_note` step for that contact (if none open) and draft it through the same function as C5 (**import C5's function**: it lands in the same wave; agree on the name `api.steps.draft_step(src, step_id, instructions) -> ContactStep` from C5 and call it lazily inside the handler; tests monkeypatch it. If C5's name differs at merge time, the later merge fixes the call: Section 7 makes C6 merge after C5).

**Tests**: connections import with a fake runner returning a captured `linkedin-join` JSON (captured in this WP by running the real script on the synthetic CSV against a temp root; save to `tests/fixtures/bridge/live/linkedin_join.json`); only matches kept; idempotent; CSV preview/commit; links; reach ordering and search URLs.

**Acceptance**: upload your real Connections.csv in People: a toast "N connections read · M work at companies you track · warm paths added"; a job at one of those companies shows "You know 1" in Discover and Decide.

---

#### WP C7: People UI

| | |
|---|---|
| Wave | C-3 |
| Features | PPL-1…4, UI §4.6, phone usability (UX-D19) |
| Depends on | C4, C5, C6 merged |
| Size | ~700 |

**Owns**: `web/src/people/{PeoplePage,EveryonePage,PersonPage}.tsx` (replace placeholders), `web/src/people/{PeopleNav,ToContactTable,PersonHeader,Timeline,ConnectionsImport,StatusMenu,TagEditor}.tsx`, `web/src/people/people.css`, tests, `web/e2e/people.spec.ts`, `scripts/e2e_seeds/c1_people.py`.

**Reads**: UI spec §4.6, demo People screens and copy; TP §4.8.

**Steps**
1. Left column (desktop; a top selector on phone): **To contact · N** (primary when active), Campaigns list (name · N due) linking to `/app/people/campaigns/<id>`, Everyone list (name · company), "Your LinkedIn connections" panel with **Import Connections.csv** (file input → task → toast; after import "Imported · N matches", disabled).
2. To contact: title + "jobs and campaigns together · most urgent first"; table Person · For (chip "Job · <title>" blue or purple "Campaign · <name>") · What's due · Last contacted ("Never" muted) · action (**Find & draft** → `/app/jobs/<id>/reach`; **Open** → person). Footnote: the daily cap applies to new connection notes only. Phone: rows stack.
3. Person page: name, title · company; chips (status, campaign, source, "In your connections"); primary action by state (**Contact now** → draft the next step; **Copy reply**; **Copy referral ask**); tiles Your notes (editable) · Last contacted (date + `ago`) · Next; `DraftBox` when a step is drafted (char count vs limit, "only verified facts", **Copy** → `POST /signals/copy`, **I sent it** → `/sent` with the box text, toast "Marked sent. Next: <step> on <date>."); `StatusMenu` for manual marks (Connected, Replied, Warm, Referred); `TagEditor`; Timeline (one row per event, newest first).
4. Everyone page: searchable list with status filter.

**Tests/e2e** (seed: 1 campaign with 3 members, 1 job with no contact, 1 replied contact, a due referral ask): queue order; draft → copy → I sent it updates Last contacted to "today"; phone project: the person page is fully usable at 400 px (draft box, Copy, I sent it reachable without horizontal scroll).

**Acceptance**: People opens on To contact with job and campaign rows; on a phone-width window, open a person, copy the drafted note and mark it sent.

---

#### WP C8: Campaign UI and Reach step UI

| | |
|---|---|
| Wave | C-3 |
| Features | CAM-1…6 (UI §4.7), RCH-1, RCH-2 (UI §4.5 Reach) |
| Depends on | C4, C5, C6 merged |
| Size | ~700 |

**Owns**: `web/src/people/{CampaignsPage,CampaignPage}.tsx` (replace placeholders), `web/src/people/campaign/{AddPeoplePanel,CsvMapper,MembersTable,SequencePanel,TriggersPanel}.tsx`, `web/src/jobs/job/ReachStep.tsx` (replace placeholder), `web/src/jobs/job/reach/{PeopleForJob,SearchLinkedIn}.tsx`, tests, `web/e2e/campaign.spec.ts`, `web/e2e/reach.spec.ts`, `scripts/e2e_seeds/c2_campaigns.py`, `scripts/smoke/c_people.py` (Phase C smoke checks).

**Steps**
1. Campaigns list + **New campaign** (name, goal, daily cap).
2. Campaign page: header ("‹ People", tag "CAMPAIGN · NO JOB", name, goal); Add people panel with four tiles: Upload a list (CSV or Connections.csv → `CsvMapper` preview → import), Paste profile links (textarea → links import), Save from LinkedIn (explains the extension Person tab), Add by hand (inline form → `POST /contacts` with `addTo` campaign); members table Person (+company) · Why them · Status · Last contacted · When · Source · Tags with status and tag filters; side panels "“Later” wakes up when…", Sequence (editable list of steps: offset days and kind; Save), Guardrails (daily cap 5, you send every message, only what you can see is saved).
3. Reach step: "People for this job" with the company-type advice line; each suggested person: name/role, why (warm first), **Draft note** → `DraftBox` ("212 / 300 characters · only verified facts", **Copy**, **I sent it** primary); roles to find with **Search LinkedIn** (opens `searchUrl` in a new tab; note "Opens a LinkedIn search in a new tab. Nothing is scraped."); "Add a person" (link existing or add by hand with role).

**Acceptance**: create a campaign, upload a 5-row CSV, map columns, import; on a job's Reach step, draft a note for a suggested contact, copy it, mark it sent: the stepper shows Reach done.

---

#### WP C9: Extension popup v2

| | |
|---|---|
| Wave | C-3 |
| Features | CAP-1 (instant check, every field editable), CAP-2 (Person tab), CAP-3 (Add by hand), UX-D1/D2, theme in the popup |
| Depends on | C4 merged |
| Size | ~650 |

**Owns**: `extension/src/popup/**`, `extension/src/content/linkedin-profile.ts` (new), `extension/src/content/index.ts` (route `detect` messages), `extension/src/content/linkedinUrl.ts` (TS port of `lib/linkedin-url.mjs`), `extension/src/content/fetchJd.ts` (TS port of `fetch-jd.mjs` API dispatch for Greenhouse/Lever/Ashby, used when the DOM gives < 200 chars of JD), `extension/public/manifest.json` (content script match for `https://www.linkedin.com/in/*`; host permissions for the ATS public APIs used by `fetchJd`: `https://boards-api.greenhouse.io/*`, `https://api.lever.co/*`, `https://api.ashbyhq.com/*`), `extension/src/messages.ts` (`PageDetect`, `DetectReply`), tests `extension/src/popup/*.test.tsx`, `extension/src/content/*.test.ts` (+ a LinkedIn profile HTML fixture with synthetic data).

**Reads**: UI spec §4.11, demo popup; TP §4.7, §4.21; career-ops `lib/linkedin-url.mjs`, `fetch-jd.mjs`, `liveness-api.mjs` JD dispatch (read-only reference; port only the three ATS cases).

**Steps**
1. Popup shell: logo sticker, Job | Person segmented control (opens on the tab matching `DetectReply.kind`), header line "Greenhouse posting detected" / "LinkedIn profile detected" / "No page · adding by hand"; Close link and Escape; imports `@shared/theme.css` and the fonts; System/Light/Dark follows `localStorage["twin.theme"]` of the extension origin (default System).
2. Job tab: editable Role title, Company, Location, Posted (date), Job description; collapsible "More" with salary min/max, work mode, posted time, URL (UX-D1); instant check line from `POST /jobs/check` (debounced 600 ms): "Gates pass · Lane: Agentic AI · You know 2 · Already saved" (duplicate → link to the job); **Save to Jobs**.
3. Person tab: Name, Title, Company (prefilled from `linkedin-profile.ts`), **Add to** (Campaign: [select] · A job: [select of in-progress jobs] · Just save for later), **Contact when** (When a job opens at their company · Now · On a date… · When I mark ready), **Why them / where you met**, **Save person** (pink), "Saves only what is visible on this page".
4. **Add by hand (no page)** clears fields on both tabs; **Use the page instead** returns.
5. `linkedin-profile.ts`: visible DOM only (TP §4.21); no scrolling, clicking or fetching; unit-tested on the fixture.

**Acceptance**: on a LinkedIn profile, the popup opens on Person with name/title/company filled; saving "for later, when a job opens" creates a Later person; on a Greenhouse posting, the Job tab shows the instant check before saving.

<a id="55-phase-d"></a>
### 5.5 Phase D

Phase D ends with: Today as the home page (one ranked queue with minutes, weekly targets, status strip), follow-ups scheduled on Applied with drafted emails, and Paste a reply that matches, classifies and, after confirmation, moves the job, creates the interview process, adds a to-do or saves the recruiter.

---

#### WP D1: Phase D contracts

| | |
|---|---|
| Wave | D-1 |
| Features | Contracts for TOD-*, FUP-* |
| Depends on | Phase C merged |
| Size | ~500 |

**Owns**: `db/migrations/012_followups_replies.sql` (TP §3.5 012 + the interview tables, PL-D14), `tests/db/schema.snapshot.sql`, `domain/types.py` (`ReplyClass`, `RoundStage`, `ProcessStage`), `domain/contracts/{today,replies}.py`, `api/{today,followups,replies,todo}.py` (stubs), `app.py` (mount), `db/repos/followups.py` (**implemented**: `create_pair`, `stop_open(job_id, reason) -> int`, `get`, `for_job`, `due(before)`), `shared/types/{today,replies}.ts`, `shared/types/index.ts`, `tests/factories.py` (append `followup`, `reply`, `todo`, `process`, `round`), `openapi.snapshot.json`, `tests/db/test_followups_repo.py`, `web/src/today/PasteReplyHost.tsx` (placeholder returning `null`; D8 fills it).

**Acceptance**: migrations apply; stubs 501; `stop_open` tested.

---

#### WP D2: Reply domain ports (pure)

| | |
|---|---|
| Wave | D-1 |
| Features | FUP-2 (match, classify, ICS, contact capture), INT-2 base (ICS fills date, zone, link) |
| Depends on | Phase C merged |
| Size | ~700 |

**Owns**: `service/src/career_os/domain/replies/{__init__,matcher,classify,ics,contact_extract}.py` (new), `service/tests/domain/replies/**` (new), `service/tests/fixtures/replies/**` (ported fixtures).

**Reads**: career-ops @35b7c53 `reply-matcher.mjs`, `invite-match.mjs`, `ics-interview.mjs`, `contact-extract.mjs`, `paste-reply.mjs`, `modes/reply-watch.md`, and their tests under `vendor/career-ops-tests/` (fetch with `scripts/vendor_career_ops.py --commit 35b7c53 --tests`). Header comment in each port names the source file and commit.

**Contracts**

```python
@dataclass(frozen=True)
class OpenJob:
    id: int
    company: str
    title: str
    url: str
    applied: bool


@dataclass(frozen=True)
class Match:
    job_id: int | None
    score: float
    reason: str
    candidates: list[int]         # job ids, best first, ≤ 10


@dataclass(frozen=True)
class Classified:
    cls: ReplyClass
    deciding_phrase: str | None   # ≤ 120 chars of context around the matched phrase


def parse_email(raw: str) -> ParsedEmail                     # from_addr, from_name, subject, body, received_at
def match(email: ParsedEmail, jobs: list[OpenJob]) -> tuple[Match, Decision]
def classify(email: ParsedEmail) -> tuple[Classified, Decision]
def parse_ics(text: str) -> Ics | None                         # start/end with TZID → UTC ISO, tz name, first https link (location/description/X-GOOGLE-CONFERENCE), summary
def extract_contact(email: ParsedEmail) -> ExtractedContact | None   # signature block: name, title, company, email
```

- Ports keep career-ops' rule order and phrases exactly (copy the phrase tables as Python tuples). Class names map: career-ops interview/invite → `interview`; responded → `responded`; action needed → `needs_action`; rejection → `rejected`; offer → `offer`; auto-reply/confirmation → `auto_confirmation`; everything else → `noise`. If career-ops has a class that doesn't map, STOP and report.
- Decisions: `reply_match` (`result_key` = job id or `none`), `reply_class` (`result_key` = class), `rule_ref` = `"reply-matcher.mjs@35b7c53"` / `"invite-match.mjs@35b7c53"` (code ports carry the source version as their rule version).

**Tests**: port every career-ops test case for these files whose inputs are emails/ICS (convert to pytest parametrised cases, keep inputs verbatim; synthetic data only, which career-ops tests already use); plus the five demo sample emails (rejection, interview invite, assessment request, auto-confirmation, offer) from `docs/design/career-os-demo.html` as fixtures.

**Acceptance**: `uv run pytest -q tests/domain/replies` passes with ≥ 90% of the ported cases (list any skipped case with the reason; > 10% skipped → STOP).

---

#### WP D3: Follow-up and Today domain (pure)

| | |
|---|---|
| Wave | D-1 |
| Features | FUP-1 rules, TOD-1 ranking, TOD-2 targets |
| Depends on | Phase C merged |
| Size | ~500 |

**Owns**: `service/src/career_os/domain/{followups,today}.py` (new), `rules/today.json` (TP §4.11 exact), `service/src/career_os/rules.py` (`TodayRules` model, loaded as `rules.today`; `today.json` joins `fileVersions` automatically), tests `service/tests/domain/{test_followups,test_today}.py`, `service/tests/test_rules.py` (one assertion that `rules.today` loads). D3 owns these, not D1, because `domain/today.py` needs `TodayRules` in the same wave.

**Reads**: career-ops `followup-cadence.mjs`, `followup-seed.mjs` (port the cadence and stop rules), TP §4.11, §4.12.

**Contracts**

```python
# domain/followups.py
def seed(applied_at: datetime, first_days: int, second_days: int, rule_ref: str, job_id: int) -> tuple[list[datetime], Decision]
STOP_COLUMNS = {"screening", "interview", "offer", "rejected"}
STOP_CLASSES = {"rejected", "interview", "offer", "responded"}
def should_stop(column: str | None, reply_class: str | None, closed: bool) -> str | None   # reason or None

# domain/today.py
@dataclass(frozen=True)
class Candidate:
    tag: TodayTag
    key: str
    title: str
    context: str
    href: str
    due_at: datetime | None
    subject: tuple[str, int | None]
    facts: Mapping[str, Any]        # fresh_hours, tier, warm, overdue_days …


def rank(cands: list[Candidate], rules: TodayRules, now: datetime, rule_ref: str) -> tuple[list[TodayItemOut], list[Decision]]
def week_start(now_local: datetime) -> date                                         # Monday
def targets(counts: Mapping[str, float], settings: Mapping[str, str]) -> list[TargetRowOut]
```

`rank`: `score = typeWeight[tag] + boosts` (TP §4.11; overdue boost = `min(dueOverdueDay * days_overdue, dueOverdueMax)`), sort by score desc, due asc, key; `minutes` from `rules.minutes`; one `Decision(kind="today_rank", subject_type="today_item", subject_id=None, inputs={key, tag, facts}, result={"rank": n, "score": s}, result_key=f"rank:{n}")` per item.

**Tests**: seeding dates; stop rules; rank order for the TP §4.1 type order with ties; boosts; targets labels and week boundaries (Sunday 23:59 vs Monday 00:00 local).

**Acceptance**: tests pass.

---

#### WP D4: Today API

| | |
|---|---|
| Wave | D-2 |
| Features | TOD-1, TOD-2, TOD-4 (already), NEEDS ACTION to-dos, prep hours |
| Depends on | D1, D2, D3 merged |
| Size | ~550 |

**Owns**: `service/src/career_os/api/{today,todo}.py` (implement), `db/repos/today.py` (new), tests `service/tests/api/test_today_api.py`.

**Instrumentation**: `D:today_rank` per item (deduped); `POST /today/items/{key}/opened` → `O:today_rank` (chosen `opened_before:<rank>`) only when rank > 1.

**Steps**
1. `TodayRepo.candidates(now)` gathers, with one query each:
   - INTERVIEW: `interview_rounds` scheduled within `windows.interviewHours` → title "Interview · <company>", context "<stage> · <time>", href `/app/interviews`.
   - INVITE: `replies` pending with class `interview` → href opens Paste a reply review (`/app/today?reply=<id>`).
   - NEEDS_ACTION: `todo_items` not done → **Done** action handled by the UI (href `#todo-<id>`).
   - REPLY: contacts `replied` with no sent step since → `/app/people/<id>`.
   - LATER_NOW: fired triggers in the last 7 days whose step isn't sent → `/app/people/<id>`.
   - APPLY: jobs `to_apply` with a ready resume (or tier B base) posted ≤ `applyMaxPostedHours` ago → `/app/jobs/<id>/<nextStep>`.
   - SCAN: latest scan run today with `worth` rows not evaluated/skipped → "Morning scan: N worth a look" → `/app/jobs/discover`.
   - CAMPAIGN: per campaign, count of due connection notes → "N connection notes due" → `/app/people/campaigns/<id>`.
   - FOLLOW_UP: `followups` due ≤ today, status scheduled/drafted → `/app/jobs/<id>/followup`.
   - DECIDE: jobs `needs_review` or `awaiting_tier` → `/app/jobs/<id>/decide`.
2. `GET /today`: rank, targets (counts per TP §4.11 from SQL), `dayNumber` (days since the earliest `jobs.captured_at` excluding `twin_import`, + 1), `nextScanAt` from settings, `insight: null` (F7 fills).
3. `POST /prep-logs`, `POST /todo/{id}/done`.

**Tests**: one candidate of each type in a fixture DB → order matches TP §4.11; minutes sum; targets counts exclude imports; opened override recorded only for non-top items.

**Acceptance**: `GET /today` returns your real queue with the header "N things, about M minutes" data.

---

#### WP D5: Follow-ups API and seeding

| | |
|---|---|
| Wave | D-2 |
| Features | FUP-1, JOB-1 follow-up state |
| Depends on | D1, D2, D3 merged |
| Size | ~600 |

**Owns**: `service/src/career_os/api/followups.py` (implement), `api/jobs.py` (seed/stop hooks in `move`, `offer`, `import-status`), `db/repo.py` (`followup_closed` in the job summary; stop on closed outcome), `prompts/followup_email.py` (new; ADAPT `modes/followup.md` + `modes/email.md` @35b7c53 and Twin `06_Networking/Application_Follow_Up_Email_Guide.md`), `prompts/registry.lock.json`, `llm/schemas.py` (append `FollowupEmail {subject, body, factsUsed}`), `twin_paths.py` (nothing: `followup_guide` already mapped), tests `service/tests/api/test_followups_api.py`, fake fixture `FollowupEmail.json`.

**Instrumentation**: seeding `D:followup_timing`; draft `L` (`followup_email`, group `outreach`), `F:regenerated` on re-draft; sent `F:accepted|edited`; stop/move `O:followup_timing`.

**Steps**
1. Hooks in `api/jobs.py`: after a successful move into `applied` (from `to_apply`, or an import status Applied with a date) → `followups.seed(...)` → `FollowupsRepo.create_pair` (skip if the pair exists); after a move into a stop column or a close → `stop_open(job_id, reason)`.
2. Draft: recipient = the job's `hiring_manager`/`recruiter` contact if linked (`to_contact_id`), else none (draft addressed "Hi <Hiring team>,"); facts via `domain.facts.pick_facts`; body ≤ 150 words checked in code; same verification rules as outreach (C3: reuse `worker.drafting` checks by calling its internal check function; if it isn't exposed, STOP: C3 must expose `check_draft(text, facts, limit) -> list[str]`).
3. `PATCH /followups/{id}` moves `due_at`; `stop` sets `stopped` with reason.
4. `db/repo.py`: `followup_closed` = any follow-up `sent` or `stopped` for the job.

**Tests**: move to applied seeds day 7 and day 14 (settings), not twice; move to screening stops them; draft/sent/stop flows; feedback rows.

**Acceptance**: mark a job applied → its Follow up step says "If there's no reply, a short email to the hiring manager is due on <date>"; on that date it appears on Today.

---

#### WP D6: Replies API

| | |
|---|---|
| Wave | D-2 |
| Features | FUP-2 (paste, match, classify, confirm), INT-1 base (process + round 1 from an invite), contact capture |
| Depends on | D1, D2, D3 merged |
| Size | ~600 |

**Owns**: `service/src/career_os/api/replies.py` (implement), `db/repos/{replies,interviews}.py` (new; `interviews.py` here covers only `create_process`, `add_round`, `get_by_job`: F3 extends it), tests `service/tests/api/test_replies_api.py`.

**Instrumentation**: `D:reply_match`, `D:reply_class` on classify; on confirm `O:reply_match` (chosen job id ≠ matched), `O:reply_class` (when a default-on change is deselected: chosen `deselected:<key>`), `F:outcome` (`detail.stage` = `reply` | `screen` | `rejected` | `offer`); contact saved → contact event `reply_saved`.

**Steps**
1. `POST /replies/classify`: `raw_sha` = sha256 of normalised text; duplicate → 409 with the existing reply; parse, match against open jobs (not closed; applied first), classify, ICS if given, extract contact; build `suggested` per UI spec §4.11a (keys: `move`, `stop_followups`, `create_process`, `todo`, `mark_applied`, `offer`, `timeline`) with `defaultOn` true except `timeline`; store.
2. `POST /replies/{id}/confirm`: in one transaction apply each chosen key:
   - `move`: rejected → `move_job(... 'rejected', rejection_outcome derived or from params)`; interview → `screening`; offer → `offer` (pending, deadline in params → `notes` append).
   - `stop_followups`: `stop_open`.
   - `create_process`: process (`created_from='reply'`) + round 1 (`recruiter_screen` unless the email says technical/onsite) with ICS date/tz/link, status `scheduled` if dated else `to_schedule`.
   - `todo`: `todo_items` with the deadline found in the email (`deadline` param) or none.
   - `mark_applied`: move to `applied` if still `to_apply` (and seed follow-ups via D5's function: same wave → call `career_os.api.followups.seed_for_job` lazily; Section 7 merges D5 before D6).
   - `saveContact`: create/merge contact (source `reply`), link to the job as `recruiter`.
   - Mark reply `confirmed`; return `landed` (`interviews` when a process was created, `today` for a to-do, else `applied`) and a toast sentence.
3. `POST /replies/{id}/discard`.

**Tests**: each sample email → suggested keys; confirm each path (job column, stage events, process + round with ICS times, to-do, contact link); deselecting a default records an override; duplicate paste.

**Acceptance**: paste a real rejection email: it matches the job, says "because it says …", and after Confirm the job is in Rejected with follow-ups stopped.

---

#### WP D7: Today UI

| | |
|---|---|
| Wave | D-3 |
| Features | TOD-1…4 (UI §4.1); Today becomes the home page |
| Depends on | D4, D5, D6 merged |
| Size | ~600 |

**Owns**: `web/src/today/TodayPage.tsx` (replace), `web/src/today/{TodayQueue,TargetsRow,InsightBanner,PrepLogDialog}.tsx`, `web/src/today/today.css`, tests, `web/e2e/today.spec.ts`, `scripts/e2e_seeds/d1_today.py`.

**Steps**
1. Eyebrow "Day N"; title "N things, about M minutes" (highlighter stroke); buttons **Paste a reply** (a link to `/app/today?paste=1`) and **+ Save job or person** (explains the extension; links to Discover). `TodayPage` mounts `<PasteReplyHost/>` imported from `web/src/today/PasteReplyHost.tsx`, a placeholder (`export function PasteReplyHost() { return null }`) created by D1; D8 replaces its body in the same wave, so D7 and D8 never edit the same file.
2. Targets row: Applications, Messages, Referral asks, New people, Prep hours as "n/target" in mono; **Log prep** opens `PrepLogDialog`.
3. Insight banner (hidden when `insight` is null).
4. Queue: `QueueRow` per item: tag sticker (colour by type per UI spec §3), title + context, minutes, one button (yellow primary for the top 3); clicking calls `/today/items/{key}/opened` then navigates; NEEDS ACTION rows show the due date and **Done**.
5. Footnote explaining the ranking (copy from the demo). Empty: "Nothing due. Next scan at 13:00." with links to Discover and To contact. Loading: skeleton rows.
6. Default route `/app/` → Today (already); the popup's **Open twin** goes to Today.

**Acceptance**: `/app/today` shows your ranked queue with minutes and weekly targets; clicking a FOLLOW UP row opens that job's Follow up step.

---

#### WP D8: Paste a reply UI and Follow up step UI

| | |
|---|---|
| Wave | D-3 |
| Features | FUP-2 (UI §4.11a), FUP-1 (UI §4.5 Follow up) |
| Depends on | D4, D5, D6 merged |
| Size | ~600 |

**Owns**: `web/src/today/PasteReplyHost.tsx` (replace the placeholder), `web/src/replies/{PasteReplyDialog,ClassifyResult,SuggestedChanges,JobPicker}.tsx`, `web/src/jobs/job/FollowupStep.tsx` (replace), `web/src/jobs/job/followup/FollowupCard.tsx`, tests, `web/e2e/replies.spec.ts`, `scripts/e2e_seeds/d2_replies.py`, `scripts/smoke/d_today.py` (Phase D smoke checks).

**Steps**
1. `PasteReplyHost`: opens the dialog when the URL has `?paste=1` or `?reply=<id>` (review an INVITE).
2. Dialog: big text box ("include From and Subject if you have them"), checkbox "Attached calendar invite (.ics)" revealing a second box, **Classify** ("runs locally · $0.00"); result tiles **Matched to** (or "Which application is this?" + `JobPicker`) and **Classified as** (class + "because it says …"); **Suggested changes** as a checklist (default-on ticked); contact capture checkbox "Save <name> (<title>) to People, linked to <company>"; **Confirm changes** (primary) · Back · "Nothing changes until you confirm". After confirm: toast + navigate to `landed`.
3. Follow up step: before Apply "Available after you apply."; after: "Applied on day N. If there's no reply, a short email to the hiring manager is due on day N+7." + the follow-up cards (draft → `DraftBox` with word count, **Copy**, **I sent it**; **Move date**; **Stop follow-ups**); **Paste a reply** button (`?paste=1`).

**Acceptance**: from Today, paste the sample interview invite with its .ics text: after Confirm the toast names round 1 and its time, and Jobs › Applied shows the job as "Screen". (The Interviews page itself arrives in F6; until then the redirect lands on its placeholder.)

<a id="56-phase-e"></a>
### 5.6 Phase E

Phase E ends with: Decide suggests Tier A or Tier B with the reason (the build starts only on Tier A), Tier B attaches a chosen general resume at $0, application questions get truth-checked answers with "Ask for a change" and an answer bank, cover letters on request, and the extension fills Greenhouse/Lever/Ashby forms in your own Chrome, flags what only you should answer, and never clicks Submit.

---

#### WP E1: Phase E contracts

| | |
|---|---|
| Wave | E-1 |
| Features | Contracts for DEC-2, PRE-5, PRE-6, APP-1 |
| Depends on | Phase D merged |
| Size | ~450 |

**Owns**: `db/migrations/013_apply_answers_tier.sql`, `tests/db/schema.snapshot.sql`, `domain/types.py` (`Tier`; `ProcessingStatus` + `"awaiting_tier"`, PL-D15), `domain/contracts/{decide,answers,apply}.py`, `api/{decide,answers,cover,apply}.py` (stubs), `app.py`, `profile.py` + `rules/profile-settings.template.json` (`contact`, `yearsOfExperience`, `highestDegree`, all optional with defaults so existing `profile/settings.json` still loads), `domain/settings.py` + `db/repo.py ensure_default_settings` (`tier.*` keys, TP §3.6), `shared/types/{decide,answers,apply}.ts`, `shared/types/index.ts`, `shared/types/core.ts` (`ProcessingStatus` + `awaiting_tier`), `tests/factories.py`, `openapi.snapshot.json`.

**Acceptance**: migrations apply; stubs 501; `profile/settings.json` without the new keys still loads.

---

#### WP E2: Apply library ports (TypeScript, pure)

| | |
|---|---|
| Wave | E-1 |
| Features | APP-1 rules: ATS detection and prefill, option matching, submit guard, resume field, upload name, URL guard, Greenhouse questions, diagnose |
| Depends on | Phase D merged |
| Size | ~750 |

**Owns**: `extension/src/content/apply/lib/{detect,prefill,optionMatch,submitGuard,resumeLabel,uploadName,urlGuard,greenhouse,diagnose}.ts` (new), `extension/src/content/apply/lib/*.test.ts`, `extension/src/content/apply/fixtures/**` (forms HTML from career-ops tests).

**Reads**: career-ops @35b7c53 `prepare-application.mjs`, `web/src/lib/apply/{option-match,submit-guard,resume-label,upload-name,url-guard}.mjs`, `web/src/lib/apply/{greenhouse,diagnose}.ts`, `docs/APPLY_AUTOFILL.md`, and their tests (from `vendor/career-ops-tests/` and `vendor/career-ops/web/src/lib/apply/*.test.*` if present). Each port keeps the source's function names (camelCase) and edge cases; header comment cites the source path and commit.

**Rules that must hold (tests for each)**
- `submitGuard.isSubmitControl(el)` is the **one** definition of a submit control; the filler never calls `.click()` or `.submit()` on anything, and never dispatches `submit`/`click` events on a control for which `isSubmitControl` is true.
- Demographic, EEO, disability, veteran, gender, race, ethnicity and self-identification fields are always `needs_you`.
- Lever: checkboxes, radios and captcha are left to the user. Ashby: the duplicate-email warning is surfaced, not dismissed. Workable re-renders: detect and stop with `blocked`.
- `diagnose` returns `captcha | login_wall | expired | ok`; anything but `ok` → `blocked` with a plain sentence.
- `urlGuard` refuses non-https and non-ATS hosts for the resume upload source.

**Acceptance**: `cd extension; npm test` runs the ported suites green; ≥ 90% of applicable career-ops cases ported (list skipped ones).

---

#### WP E3: Tier, base resume and answer-bank domain (pure)

| | |
|---|---|
| Wave | E-1 |
| Features | DEC-2 rule, PRE-5 bank matching, STAR matching |
| Depends on | Phase D merged |
| Size | ~450 |

**Owns**: `service/src/career_os/domain/{tier,answers,star}.py` (new), `service/src/career_os/twin_paths.py` (`list_general_resumes(root) -> list[BaseResumeFile]`: PDFs in `General_Resume/`, label = file name without date prefix and underscores → spaces), tests `service/tests/domain/{test_tier,test_answers,test_star}.py`.

**Contracts**

```python
def suggest_tier(*, fit_total: int | None, posted_at: datetime | None, warm: int, now: datetime,
                 settings: Mapping[str, str], rule_ref: str, job_id: int) -> tuple[Literal["A", "B"], str, Decision]:
    """TP §4.13. reason examples: 'Fit 72–80, posted 20 h ago, no contact there.' /
    'You know 2 people there.' / 'Fit 58: below your Tier A line of 70.'"""

def question_norm(q: str) -> str          # lower, strip punctuation/extra spaces, drop "please", "briefly"
def bank_match(q: str, bank: list[BankRow]) -> BankRow | None   # exact question_norm match only
def match_star(question: str, stories: list[str]) -> list[tuple[str, float]]   # port of match-star.mjs scoring
def check_answer(text: str, facts: Mapping[str, str], word_limit: int | None) -> list[str]   # TP §4.14 truth rule
```

**Acceptance**: tests cover the rule both ways (`fit70_fresh72_or_warm`, `always_ask`), the reason sentences, bank normalisation, STAR ranking on a fixture, and the truth rule (a sentence with an unsourced number fails).

---

#### WP E4: Decide API

| | |
|---|---|
| Wave | E-2 |
| Features | DEC-2, PL-D15 |
| Depends on | E1, E2, E3 merged |
| Size | ~450 |

**Owns**: `service/src/career_os/api/decide.py` (implement), `worker/screen.py` (routing `generate` → `awaiting_tier`), `db/repo.py` (tier fields in job summary; `set_tier`), `domain/steps.py` (tier B prepare done: already handled; verify), tests `service/tests/api/test_decide_api.py`, `service/tests/worker/test_screening.py` (update expectations).

**Instrumentation**: `D:tier_suggest` on `GET …/tier-suggestion` (dedup 24 h; stored `jobs.tier_suggested`, `tier_decision_id`); `O:tier_suggest` on `POST …/tier` and `/skip`; `O:routing` on skip.

**Steps**
1. Screening: where routing says generate, set `processing_status='awaiting_tier'` (column stays `queue`) instead of `awaiting_generation`. Existing tests asserting `awaiting_generation` after screening change to `awaiting_tier`.
2. `GET /jobs/{id}/tier-suggestion`: 422 unless screened (`awaiting_tier` or later); warm count from contacts; base resumes from `twin_paths.list_general_resumes` with `preselected` per `tier.baseResumeByLane` (lane of the job, else `*`); `estimateTailorUsd` from the estimate function.
3. `POST /jobs/{id}/tier`: A → `awaiting_generation` (the worker builds); B → requires `baseResumePath` (must be one of the listed files) → store path + sha, `processing_status='ready'`, move `queue → to_apply` (stage event reason `tier_b`), resume score null. `GET /jobs/{id}/base-resume` streams that PDF from Twin.
4. `POST /jobs/{id}/skip`: move to `removed` with `removal_reason='manual'`, `removal_detail=reason`.

**Acceptance**: a newly screened job waits in Decide; choosing Tier B with a base resume costs $0 and moves it to Prepare done; choosing Tier A starts the build.

---

#### WP E5: Answers and cover letter backend

| | |
|---|---|
| Wave | E-2 |
| Features | PRE-5, PRE-6, PL-D13 (Answer_Bank.md in Twin) |
| Depends on | E1, E2, E3 merged |
| Size | ~700 |

**Owns**: `service/src/career_os/api/{answers,cover}.py` (implement), `db/repos/answers.py` (new), `prompts/{answer,cover_letter}.py` (new; ADAPT `modes/apply.md` answer rules and `modes/cover.md` @35b7c53), `prompts/registry.lock.json`, `llm/schemas.py` (append `AnswerDraft {text, factsUsed}`, `CoverLetterDraft {text, factsUsed}`), `twin_render.py` (new: renders `10_twin_app/Answer_Bank.md` from the bank), tests `service/tests/api/{test_answers_api,test_cover_api}.py`, fake fixtures.

**Instrumentation**: `L` (`answer`, `cover_letter`, group `outreach`); `F:change_requested` (detail.request), `F:accepted|edited` on approve, `F:regenerated` on re-draft; `E:twin.write` when the bank file is rewritten.

**Steps**
1. Questions CRUD; draft: bank hit → copy at $0 (`reusedFromBank`); else facts = `pick_facts` + STAR candidates (`match_star`) → prompt → `check_answer` → one retry → 422 with problems after the second failure.
2. Change request: same flow with the request text added to the prompt. The check stays in code: when `check_answer` still fails after the retry and every problem is an unsourced claim or number, respond 422 with `contestHint: true` and the sentence "That needs a fact your Master Resume doesn't have yet. Add it with Contest a gap first." (new experience goes through PRE-3, UX-D7).
3. Approve: save to the job question, upsert the bank (by `question_norm`), re-render `Answer_Bank.md` via `twin_write.write_and_log` (`source="answer_bank"`).
4. Cover letter: ≤ 250 words in code; same truth rule; versioned rows.

**Acceptance**: paste three questions on a job: drafts appear with word counts; "Ask for a change: under 80 words" updates one; approving writes `Twin/10_twin_app/Answer_Bank.md` (committed in Twin's git).

---

#### WP E6: Apply backend and extension apply content script

| | |
|---|---|
| Wave | E-2 |
| Features | APP-1 (never submits), PB-D23 |
| Depends on | E1, E2, E3 merged |
| Size | ~700 |

**Owns**: `service/src/career_os/api/apply.py` (implement), `db/repos/apply.py` (new), `extension/src/content/apply/index.ts` (new: the filler using E2's libs), `extension/src/background.ts` (inject on demand with `chrome.scripting.executeScript` into the active tab; relay `ApplyProgress` to `PATCH /apply-fills/{id}`), `extension/src/messages.ts` (`ApplyStart`, `ApplyProgress`), `extension/vite.content.config.ts` (second IIFE bundle `apply.js`), tests `service/tests/api/test_apply_api.py`, `extension/src/content/apply/index.test.ts` (jsdom with the fixture forms: fills, flags, and asserts no submit).

**Instrumentation**: `E:api.apply_fill_started|done|failed|blocked`; `POST /jobs/{id}/submitted` → move to applied (+ D5 seeding) and `F:outcome` (`applied`).

**Steps**
1. `GET /jobs/{id}/apply/profile` (TP §4.15): person/contact from `profile/settings.json`; knockouts; resume download path (tier A PDF — 409 `truth_blocked` if blocked — or tier B base resume); approved answers; `neverFill` patterns.
2. Fill flow (content script): diagnose → knock-out pre-check against the profile (years, degree, sponsorship) → fill text, selects (`optionMatch`), resume upload (fetch the PDF via background with the token, `DataTransfer` into the file input picked by `resumeLabel`, name from `uploadName`) → flag `needs_you` fields → report progress after each field → final status `done` with "Filled 7 of 8. Review it, answer the flagged field, and click Submit on the site yourself."
3. `POST /jobs/{id}/submitted` moves to `applied` (allowed from `to_apply`), seeds follow-ups, records outcome.

**Acceptance**: on a Greenhouse test posting, "Fill this application" (E8 adds the button; for this WP trigger with the background test page or devtools) fills fields, flags demographics, attaches the resume and leaves Submit untouched; `GET /jobs/<id>/apply/fills/latest` mirrors it.

---

#### WP E7: Decide and Prepare UI additions

| | |
|---|---|
| Wave | E-3 |
| Features | DEC-2 (UI §4.5 suggestion panel), Tier B Prepare panel, PRE-5 (questions + Ask for a change), PRE-6 (cover letter), SET-3 Tier rule |
| Depends on | E4, E5, E6 merged |
| Size | ~700 |

**Owns**: `web/src/jobs/job/DecideStep.tsx`, `web/src/jobs/job/PrepareStep.tsx`, `web/src/jobs/job/decide/{TierPanel,BaseResumeSelect}.tsx`, `web/src/jobs/job/prepare/{TierBPanel,QuestionsPanel,CoverLetterPanel}.tsx`, `web/src/settings/TierPanel.tsx` (replace null), tests, `web/e2e/decide.spec.ts`, `scripts/e2e_seeds/e1_decide.py`.

**Steps**: suggestion panel exactly as UI spec §4.5 (chip "Your Tier A rule", reason sentence, Base resume select, note, three buttons with the suggested one primary and suffixed "· suggested"); Tier B panel ("Base resume attached", chip "Tier B · $0", file + Twin path, "used as it is, no tailoring for this job", **Continue to Reach**, **Tailor instead (Tier A) · est. $0.30**); Questions panel (paste questions → drafts → **Ask for a change** → "What should change?" + **Update answer** + note; approved shows "Updated · every claim checked against your Master Resume"; **Copy** → `/signals/copy`); Cover letter panel ("Only on request. Up to 250 words, same truth check as the resume.", **Write a cover letter · est. $0.02**, draft box "96 / 250 words · every claim traced", **Copy**); Settings › Targets and caps gets the Tier rule select (Fit 70+ and posted under 72 h, or you know someone there / Always ask me) + fit and hours numbers + lane → base resume map.

**Acceptance**: a screened job shows "Suggested: Tier B · quick apply with a base resume" with a reason; choosing Tier A instead starts the build; on a Tier A job, questions and a cover letter can be drafted, changed and copied.

---

#### WP E8: Apply step UI and popup "Fill this application"

| | |
|---|---|
| Wave | E-3 |
| Features | APP-1 (UI §4.5 Apply, UX-D16 mirror) |
| Depends on | E4, E5, E6 merged |
| Size | ~450 |

**Owns**: `web/src/jobs/job/ApplyStep.tsx` (replace), `web/src/jobs/job/apply/FillMirror.tsx`, `extension/src/popup/**` (Job tab: when the page is an application form for a saved job, show **Fill this application** → `POST /jobs/{id}/apply/fills` → `ApplyStart`), tests, `web/e2e/apply.spec.ts` (mirror only, seeded fill rows), `scripts/smoke/e_tier.py` (Phase E smoke checks).

**Steps**: Apply step panel "Fill the application" with chip "Stops before Submit", knock-out line, field grid (filled green border, needs-you warning tint), final sentence, **I submitted it** (→ `/submitted`, toast "Marked applied. Follow-up due in 7 days."); instructions when no fill exists ("Open the application in Chrome and click Fill this application in the twin extension.").

**Acceptance**: after filling a form from the popup, the job's Apply step mirrors the fields; **I submitted it** moves the job to Applied and schedules the follow-up.

<a id="57-phase-f"></a>
### 5.7 Phase F

Phase F ends with: Interviews (processes, rounds, record-a-round, patterns), Insights (funnel, rates by access/lane/source/tier/days, rejections by stage, patterns, calibration) with the Today nudge, Memory (sync, drift, browse, edit with history), and the developer view plus eval replay.

---

#### WP F1: Phase F contracts

| | |
|---|---|
| Wave | F-1 |
| Features | Contracts for INT-*, INS-*, MEM-*, OBS-6/7 |
| Depends on | Phase E merged |
| Size | ~450 |

**Owns**: `db/migrations/014_eval.sql`, `tests/db/schema.snapshot.sql`, `domain/contracts/{interviews,insights,memory,dev}.py`, `api/{interviews,insights,memory,dev}.py` (stubs; `dev.py` stubs already return `403 dev_disabled` when off), `app.py`, `shared/types/{interviews,insights,memory,dev}.ts`, `shared/types/index.ts`, `tests/factories.py` (append `eval_case`), `openapi.snapshot.json`, `.gitignore` (`eval/`).

---

#### WP F2: Insights domain ports (pure)

| | |
|---|---|
| Wave | F-1 |
| Features | INS-1 (cumulative stages), INS-2 (rates with minimum group size), INS-3 (calibration bands, advisory), INS-4 (skip blockers, no-screen commonalities, rough spots), INT-4 (latency flags) |
| Depends on | Phase E merged |
| Size | ~650 |

**Owns**: `service/src/career_os/domain/insights/{__init__,funnel,rates,calibration,patterns}.py` (new), tests `service/tests/domain/insights/**`.

**Reads**: career-ops @35b7c53 `funnel-stages.mjs`, `stats.mjs`, `calibrate.mjs`, `analyze-patterns.mjs` (selectively), `skip-blockers.mjs`, `upskill.mjs` (selectively), `weekly-digest.mjs`, `rejection-latency.mjs`, and their tests. Port the rules, not the CLI/report code.

**Contracts**

```python
@dataclass(frozen=True)
class AppRow:                     # one application, built by the API from SQL
    job_id: int
    applied_at: datetime
    posted_at: datetime | None
    furthest: Literal["applied", "screen", "interview", "offer"]   # cumulative (funnel-stages rule)
    offer_outcome: str | None
    rejection_outcome: str | None
    access: Literal["cold", "contact_replied", "referred"]
    lane: str | None
    source_key: str               # company_board | linkedin_alert | hn | builtin | extension | manual
    tier: str | None
    fit_low: int | None


def funnel(rows: list[AppRow]) -> FunnelOut
def rate_rows(rows: list[AppRow], key: Callable[[AppRow], str], labels: Mapping[str, str], min_n: int) -> list[RateRowOut]
def days_bucket(row: AppRow) -> str               # "0-2" | "3-7" | "8+" | "unknown" (excluded)
def calibration(rows: list[AppRow], min_n: int) -> tuple[list[RateRowOut], str]   # advisory sentence, never a rule change
def skip_blockers(skipped_requirements: list[list[str]]) -> list[PatternRowOut]
def common_in_no_screen(rows: list[AppRow], requirements: Mapping[int, list[str]]) -> list[PatternRowOut]
def reading(f: FunnelOut) -> str                  # one plain sentence, e.g. "3 of 24 applications reached a screen (13%)."
def insight_sentence(by_access: list[RateRowOut]) -> str | None   # TOD-3: only when two groups both have rate != None
```

**Acceptance**: unit tests for each function, including the 20-application threshold (rate `None` below `min_n`).

---

#### WP F3: Interviews API

| | |
|---|---|
| Wave | F-2 |
| Features | INT-1…4 |
| Depends on | F1, F2 merged |
| Size | ~500 |

**Owns**: `service/src/career_os/api/interviews.py` (implement the F1 stub), `db/repos/interviews.py` (extend D6's file), `domain/interviews.py` (new: next-step parsing, patterns), `twin_render.py` (add `render_interview_records`; E5 created the file), tests `service/tests/api/test_interviews_api.py`, `service/tests/domain/test_interviews.py`.

**Instrumentation**: `F:outcome` on stage/outcome changes (`detail.stage` = process stage); `E:twin.write` when `10_twin_app/Interview_Records.md` is re-rendered after recording a round.

**Steps**: TP §4.16 exactly. Recording a round with a next step that names a later stage adds a `to_schedule` round (TP §4.16 keyword list) and moves the process stage forward; reaching `offer` sets the job to `offer` (pending) unless already there; ending with `rejected` moves the job to `rejected` with `rejected_after_interview`. Interview records file: one `## <Company> · <Role>` section per process, one `### Round N · <stage> · <date>` per recorded round with the four answers.

**Acceptance**: add a round "To schedule", record it with next step "technical round next week" → a Technical round appears; `Twin/10_twin_app/Interview_Records.md` contains the record.

---

#### WP F4: Insights API and Memory API

| | |
|---|---|
| Wave | F-2 |
| Features | INS-1…4 (API), TOD-3 (Today insight), MEM-1…3 (API) |
| Depends on | F1, F2 merged |
| Size | ~650 |

**Owns**: `service/src/career_os/api/{insights,memory}.py` (implement), `api/today.py` (fill `insight` with `insight_sentence`), `db/repos/insights.py` (new: builds `AppRow`s with one query), `domain/drift.py` (new, pure), `twin_git.py` (new: `log(root, rel_path, limit)` via `git -C <root> log --format=%H%x09%aI%x09%an%x09%s -n <limit> -- <path>`, 10 s timeout), tests `service/tests/api/{test_insights_api,test_memory_api}.py`, `service/tests/domain/test_drift.py`.

**Steps**
1. Insights: one SQL builds application rows (applied stage event exists; `import_status IS NULL`); access as of the applied date (contacts linked to the job or at the company, statuses then: use `contact_events` to find the status at that time; if that is too complex, use the current status and say so in the report: **this is an allowed simplification**); `bySource` from `jobs.source` mapping (`scan` + scan_result portal → company_board / hn / builtin; `linkedin_alert`; extension sources → extension; manual); patterns from requirements in `fit_breakdown` of skipped (`removed` manual/low_score) and rejected-direct jobs; calibration from `fit_total` bands.
2. Memory: groups (TP §4.18) from `TWIN_FILES`/`TWIN_DIRS`/`APP_FILES` with purpose and `usedBy` (static table in `api/memory.py`, e.g. Master Resume → "Screening, resume writing, truth audit, contest a gap, answers, outreach"); file read (allowlisted paths only; gold resumes and general resumes listed but read as text only for `.md/.tex`); `PUT` via `twin_write.write_and_log(source="edit")` with `base_sha`; history = `twin_changes` + `twin_git.log`; recent = latest `twin_changes`; sync = last profile read (latest `pipeline_runs.profile_hashes` time) + file count + drift.
3. `domain/drift.py`: for each lane-file bullet that fuzzy-matches (≥ 0.85 token ratio, `truth.FUZZY_MIN`) a Master Resume line, report a `DriftRow` when `numbers_preserved(lane_line, master_line)` is non-empty ("number differs: 40% vs 45%"). `POST /memory/drift/review` proposes the lane file with each drifting number replaced by the Master's (the Master wins); applying = `PUT /memory/file`.

**Acceptance**: `GET /insights` returns all panels with rates hidden where a group has < 20 applications; `GET /memory/sync` lists drift between a lane file and the Master Resume (create one by editing a number in a lane file copy).

---

#### WP F5: Developer API, export, golden cases, eval replay

| | |
|---|---|
| Wave | F-2 |
| Features | OBS-6 (API), OBS-7 |
| Depends on | F1, F2 merged |
| Size | ~700 |

**Owns**: `service/src/career_os/api/dev.py` (implement), `db/repos/dev.py` (new), `scripts/eval_replay.py` (new), `service/src/career_os/eval_cases.py` (new: write/read case files), tests `service/tests/api/test_dev_api.py`, `service/tests/scripts/test_eval_replay.py`.

**Steps**
1. `/dev/calls`: keyset pagination on `id < before`; `whatYouDid` summary from feedback kinds (priority: `truth_fail` → "N lines had no source", `edited` → "Edited" + line count from the diff, `copied` with distance 0 → "Copied as-is", `accepted` → "Accepted", `regenerated` → "Regenerated").
2. `/dev/calls/{id}`: payload via `obs.trace.read_payload` (`payloadPurged` when the path is null or the file is gone).
3. `/dev/prompts?promptId`: per version: calls, used-as-is % (outputs with an `accepted` or distance-0 `copied` feedback ÷ outputs with any feedback), edit rate, mean edit distance, truth-fail % (`truth_fail` rows ÷ calls of that version within the same `run_uid`s), mean cost, p50 latency (compute in Python), first used.
4. `/dev/overrides`: `decision_log` rows with `overridden_to` in the last N days grouped by `(kind, rule_ref, result_key, overridden_to)` with counts, up to 5 example subjects, and the code-generated `hint` (TP §4.19).
5. `/dev/errors`: `pipeline_events` failed + `llm_calls` non-ok grouped by `(source, kind, message)` for N days.
6. `/dev/export`: stream JSONL (one row per line, payload not included) or CSV (`csv.DictWriter`, flattened JSON columns) with `content-disposition: attachment; filename="twin-<kind>-<from>-<to>.<ext>"`.
7. `POST /dev/calls/{id}/golden`: write `eval/cases/<prompt_id>/<case_id>.json` (TP ADR-0035) from the payload + `approvedOutput` (default: the latest edited version found in feedback `after`, else the response) + `eval_cases` row; 422 when the payload was purged.
8. `scripts/eval_replay.py` per TP ADR-0035: builds an `Llm` with the service config; a prompt override (`--version`) is only possible for the code version currently checked out (the CLI replays **the prompts in the working tree**; `--version` is a guard: refuse if the working tree's spec version differs); `--model` overrides `model.<group>` for this run only (in-memory settings); estimate = Σ case tokens × target model price (`rules/pricing.json`), refuse above the remaining cap; output table with columns metric · baseline · replay · Δ.

**Acceptance**: with `dev.enabled=true`, `GET /dev/calls?promptId=resume` lists calls; mark one golden; `uv run --project service python scripts/eval_replay.py --prompt resume --model claude-haiku-5-5` prints an estimate and waits for `y`.

---

#### WP F6: Interviews UI

| | |
|---|---|
| Wave | F-3 |
| Features | INT-1…4 (UI §4.8) |
| Depends on | F3 merged |
| Size | ~600 |

**Owns**: `web/src/interviews/InterviewsPage.tsx` (replace), `web/src/interviews/{ProcessPanel,StageBar,RoundCard,AddRoundForm,RecordForm,PastPanel,PatternsPanel}.tsx`, `web/src/interviews/interviews.css`, tests, `web/e2e/interviews.spec.ts`, `scripts/e2e_seeds/f1_interviews.py`.

**Steps**: UI spec §4.8 exactly: no generic prep; active process panel with **+ Add round** and the stage bar; Add round form (stage, date/time, format, interviewers; no date = "To schedule"); round cards with status chips and **Delete** → inline confirm "Delete this round?" Delete / Keep; scheduled round shows the record form (What did they ask? · Insights and details · How it went: Went well / Mixed / Went badly · Next step they mentioned · **Record this round**); recorded round shows four tiles; at Offer record accepted/declined; side panels Past interview processes and Across all your interviews ("Built from what you record after each round"); empty text from UI spec.

**Acceptance**: from the D8 invite, the process shows round 1 scheduled; recording it with "technical next" adds a Technical round "To schedule".

---

#### WP F7: Insights UI and Today insight

| | |
|---|---|
| Wave | F-3 |
| Features | INS-1…4 (UI §4.9), TOD-3 |
| Depends on | F4, F5, F6 merged |
| Size | ~600 |

**Owns**: `web/src/insights/InsightsPage.tsx` (replace A10's temporary page; keep the funnel filters inside the new Funnel panel), `web/src/insights/{BarPanel,RejectionsPanel,PatternsPanel,CalibrationPanel}.tsx`, `web/src/today/InsightBanner.tsx` (already rendered by D7; adjust if needed), tests, `web/e2e/insights.spec.ts`, `scripts/e2e_seeds/f2_insights.py`.

**Steps**: eight panels in the green section colour (UI spec §4.9) using simple CSS bars (no chart library): Funnel last 30 days + reading; Screen rate by access ("Tells you how to split next week's hours"); by lane; Rejections by stage with fixes (No screen → access and timing; After screen → pitch, assessments; After interview → technical depth); by source; Days from posting to apply ("Applying in the first two days is worth protecting"); Patterns and skill gaps; Do scores predict outcomes? (advisory). Tier rates use the same bar panel. Hidden rates show "not enough data yet (n/20)". Date range picker (default 30 days).

**Acceptance**: Insights shows all panels; rates for small groups say "not enough data yet"; the Today banner appears only when the access comparison has enough data.

---

#### WP F8: Memory UI

| | |
|---|---|
| Wave | F-3 |
| Features | MEM-1…3 (UI §4.10) |
| Depends on | F4 merged |
| Size | ~550 |

**Owns**: `web/src/memory/MemoryPage.tsx` (replace), `web/src/memory/{SyncBar,FileTree,FileView,FileEditor,HistoryPanel,RecentChanges,DriftReview}.tsx`, `web/src/memory/memory.css`, tests, `web/e2e/memory.spec.ts`.

**Steps**: sync bar ("In sync with Twin" dot, "Last read 7:04 today · 24 files", drift warning line, **Review drift** → `DriftReview` showing before/after with **Apply** → PUT); left groups (Facts about you · Role lanes · Rules · Proof · Networking · Built by the app); file view (name, Twin path mono, purpose, "Used by: …", contents with added-by-you highlights, **Edit** → monospace editor with Save (PUT with `baseSha`; 409 → "This file changed in Twin since you opened it. Reload." ) and Cancel, **History** → app changes + git commits); recent changes list. The route `/app/memory/<path>` opens a file directly.

**Acceptance**: open the Master Resume in Memory, edit a word, save: Twin's git log shows `twin(app): edit Master_Resume.md`, and History lists it.

---

#### WP F9: Developer UI

| | |
|---|---|
| Wave | F-4 |
| Features | OBS-6 (UI §4.12 Developer: runs and tuning), OBS-7 (replay panel shows the CLI command) |
| Depends on | F5 merged |
| Size | ~600 |

**Owns**: `web/src/settings/DeveloperPage.tsx` (replace), `web/src/settings/dev/{CallsTable,CallDetail,PromptCompare,OverridesPanel,ErrorsPanel,ExportPanel,ReplayPanel}.tsx`, tests, `web/e2e/developer.spec.ts`, `scripts/e2e_seeds/f3_dev.py`, `scripts/smoke/f_obs.py` (Phase F smoke checks).

**Steps**: when `dev.enabled` is false, show the toggle and "Developer view is off. Turn it on to see runs and tuning data." Otherwise: Recent model calls table (Time · Step · Prompt `id@vN` · Model · Tokens in / out with cached · Cost · What you did) with filters (step, prompt version, model, status) and "Load more"; call detail drawer (prompt system/user collapsible, response JSON, cost, latency, retries, Twin hashes, feedback list, **Mark as golden case**); Prompt versions side by side for a chosen prompt (used as-is %, edit rate, truth-check fails %, mean cost, p50 latency); Where you overrode a suggestion (grouped, with the hint); Errors this week; Export (kind, format, range → download); Replay panel listing saved cases per prompt (count from `eval_cases`) and, for each prompt, the exact command to run, `uv run --project service python scripts/eval_replay.py --prompt <id>`, with the note "Replays only when you run it · counts toward the monthly cap". The page shows no estimate: the CLI prints it and asks before spending.

**Acceptance**: turn on the developer view; the calls table shows today's calls with prompt versions and "What you did"; exporting JSONL downloads a file.

---

**End of Phase F: what Priya can use.** Everything in the brief: Today, Jobs (Discover, In progress, Applied, Board, Companies, five-step job page), People and campaigns, Interviews, Insights, Memory, Settings with the developer view, the extension popup with Job/Person tabs and Apply fill, and an eval replay CLI for tuning.

---

## Section 5 summary for review

- **56 work packages** across 6 phases: A 14, B 8, C 9, D 8, E 8, F 9 (incl. contracts WPs: A1/A3 foundations, B2, C1, D1, E1, F1).
- **21 waves**, almost all with 2–3 parallel branches (F-4 has one) (Section 7 will give the file-ownership matrix per wave and the merge order).
- Every WP lists the files it owns, the contracts it implements, the instrumentation it must add, ordered steps, tests and a ≤ 5-minute acceptance check.

---

## 6. Test and verification strategy

### 6.1 Test layers

| Layer | Tool | Where | What it proves | Runs |
|---|---|---|---|---|
| Unit (pure) | pytest | `service/tests/domain/**`, `tests/obs/**`, `tests/prompts/**` | Rules, ranking, triage, provenance, state machines, redaction | every commit |
| DB | pytest | `service/tests/db/**` | Migrations from 004 keep data; fresh schema = `schema.snapshot.sql`; FK-off rollback | every commit |
| API | pytest + `TestClient` | `service/tests/api/**` | Endpoint behaviour, error codes, instrumentation rows | every commit |
| Contract | pytest | `tests/api/test_openapi_contract.py`, `tests/api/test_ts_contract.py` | API shape unchanged unless a WP regenerates it; TypeScript matches the API | every commit |
| Layering / observability gates | pytest | `tests/test_layering.py`, `tests/worker/test_trace_coverage.py`, `tests/prompts/test_registry.py`, `tests/obs/test_no_secrets.py` | No model call bypasses `Llm`; every call traced with prompt version; no silent prompt edits; no secrets in logs or traces | every commit |
| Worker integration | pytest + `GenStub` / fake provider | `service/tests/worker/**` | Screening and generation end to end, retries, spend cap, feedback at finalize | every commit |
| Bridge | pytest + fake node scripts + captured live fixtures | `service/tests/bridge/**` | Env allowlist, timeouts, exit codes, readers/writers byte-exact | every commit (skips without `node`) |
| Ported career-ops cases | pytest / vitest | `tests/domain/replies/**`, `tests/domain/insights/**`, `extension/src/content/apply/lib/*.test.ts`, `tests/domain/test_linkedin_url.py` | Ports keep career-ops' edge cases | every commit |
| Front-end unit | Vitest + jsdom | `web/src/**/*.test.tsx`, `extension/src/**/*.test.ts(x)` | Components render fixtures typed by the shared types; state machines (contest panel, paste reply) | every commit |
| End to end | Playwright (desktop 1280 px + phone 400 px) | `web/e2e/*.spec.ts` against `scripts/run_fake_service.py` | The demo flows work in the real UI with the fake provider | before merge (UI WPs), after every merge |
| Smoke | `scripts/smoke/run.py` | fake service, HTTP only | The merged app works and every model call, decision, feedback signal and event appears with versions and links | after every merge |
| Live check | manual, real keys/network | runbook | One real screening (≈ $0.01) and one real scan dry run behave as the fakes say | end of each phase |

### 6.2 Branch checks (before asking Priya to merge)

`scripts/check.ps1` (A7 creates it; until then run the commands by hand):

```powershell
param([switch]$Quick, [switch]$E2E, [switch]$Smoke)
$ErrorActionPreference = "Stop"
$root = Split-Path $PSScriptRoot -Parent
function Step($name, [scriptblock]$cmd) {
  Write-Host "== $name" -ForegroundColor Cyan
  & $cmd
  if ($LASTEXITCODE -ne 0) { Write-Host "FAILED: $name" -ForegroundColor Red; exit 1 }
}
Push-Location "$root/service"
Step "uv sync" { uv sync --locked }
Step "ruff check" { uv run ruff check . }
Step "ruff format" { uv run ruff format --check . }
if ($Quick) { Step "pytest (quick)" { uv run pytest -q -x --ff } } else { Step "pytest" { uv run pytest -q } }
Pop-Location
foreach ($pkg in @("extension", "web")) {
  if (Test-Path "$root/$pkg/package.json") {
    Push-Location "$root/$pkg"
    Step "$pkg npm ci" { npm ci --no-audit --no-fund }
    Step "$pkg typecheck" { npm run typecheck }
    Step "$pkg test" { npm test }
    Step "$pkg build" { npm run build }
    Pop-Location
  }
}
if ($E2E) { Push-Location "$root/web"; Step "e2e" { npm run e2e }; Pop-Location }
if ($Smoke) { Step "smoke" { uv run --project "$root/service" python "$root/scripts/smoke/run.py" } }
Write-Host "GREEN" -ForegroundColor Green
```

| WP kind | Must pass before merge |
|---|---|
| Backend / domain / contracts | `scripts/check.ps1` |
| UI (web or extension) | `scripts/check.ps1 -E2E` |
| Last WP of a phase | `scripts/check.ps1 -E2E -Smoke` |

First time on a machine: `cd web; npx playwright install chromium` (Phase A); `cd vendor/career-ops; npm ci --omit=dev; npx playwright install chromium` (Phase B).

### 6.3 After every merge into `main`

Run on `main` after each `git merge --no-ff` (not only at the end of the wave), in the main worktree:

```powershell
scripts/check.ps1 -E2E -Smoke
```

Then, once per wave, after the last merge:
1. Start the real service on your real data (`cd service; uv run career-os`) and open `http://127.0.0.1:4317/app/today` (from wave A-3 on): the app loads, the status strip shows your spend, no error toast.
2. Do the wave's acceptance checks (each WP's **Acceptance** section; Section 7 lists them per wave).
3. Give Opus the review prompt (Section 8) for the wave.

**Green** means all of: every command exits 0; no new skipped test without a reason in its `skip` message; no new warning in pytest output other than the pre-existing `SyntaxWarning` in `tests/domain/test_verify.py:121` (fixed in A1 if convenient: escape the `\>`); the smoke run prints `SMOKE GREEN`; the e2e report shows 0 failed and 0 flaky (a flaky test is a failure: rerun once to diagnose, then fix or STOP).

If a post-merge check fails: `git revert -m 1 <merge-commit>` on `main`, push nothing, and run the wave's fix-up prompt (Section 8) on the branch.

### 6.4 Smoke run

`scripts/smoke/run.py` (A7) starts the fake service on a fresh temp data folder (reusing `run_fake_service.py`'s setup as an importable function `start(port) -> (base_url, token, data_dir, stop)`), sets fake secrets in the environment (`ANTHROPIC_API_KEY=sk-ant-SMOKETEST000000000000`, `OPENAI_API_KEY=sk-SMOKETEST00000000000000000`), runs every module in `scripts/smoke/` named `<letter>_*.py` in name order, then runs the **common observability assertions**, prints `SMOKE GREEN` or the list of problems, and exits non-zero on any problem.

```python
# scripts/smoke/run.py (core)
@dataclass
class Ctx:
    base: str
    token: str
    data_dir: Path
    db: Path
    started_at: str
    http: httpx.Client          # base_url=base, Bearer token, 30 s timeout

    def wait_for(self, path: str, pred: Callable[[dict], bool], timeout_s: int = 60) -> dict: ...


def main() -> int:
    base, token, data_dir, stop = start(port=smoke_port())   # SMOKE_PORT, else a free port from the OS
    ctx = Ctx(...)
    problems: list[str] = []
    try:
        for mod in sorted(m for m in pkgutil.iter_modules(smoke.__path__) if re.match(r"^[a-z]_", m.name)):
            problems += [f"{mod.name}: {p}" for p in importlib.import_module(f"scripts.smoke.{mod.name}").check(ctx)]
        problems += common_observability(ctx)
    finally:
        stop()
    print("SMOKE GREEN" if not problems else "\n".join(["SMOKE FAILED", *problems]))
    return 1 if problems else 0
```

`common_observability(ctx)` (A7 writes it; it must hold from Phase A on):

| Check | SQL / action | Problem when |
|---|---|---|
| Every model call traced | `SELECT id, prompt_id, prompt_version, prompt_hash, run_uid, settings_group, status, latency_ms, payload_path FROM llm_calls WHERE at >= :start` | any of those columns NULL (except `latency_ms`/`payload_path` for `cap_blocked`), or `prompt_version = 'legacy'` |
| Prompt versions match the lock | join `llm_calls` (since start) with `registry.lock.json` | a `(prompt_id, prompt_version)` not in the lock, or `prompt_hash` ≠ lock hash |
| `prompt_versions` populated | `SELECT … FROM prompt_versions` | a used `(prompt_id, version)` missing |
| Payload files exist and are redacted | open every `payload_path` | missing file, or the smoke secrets / token appear in it |
| Decisions carry a rule version | `SELECT kind, rule_ref FROM decision_log WHERE at >= :start` | `rule_ref` without `@` |
| Feedback links resolve | `feedback_events` with `llm_call_id`/`decision_id` | a dangling id |
| Spans close | `pipeline_events` grouped by `(source, kind, subject_id, task_id)` | a `started` without a later `ok`/`partial`/`failed` |
| Logs parse and hold no secrets | every line of `data/logs/*.jsonl` | a line that isn't JSON, or a smoke secret / the token appears |
| Nothing sent | grep the service source for `smtplib`, `sendmail`, `linkedin.com/voyager`, `.click()` in `extension/src/content/apply/**` outside `submitGuard` tests | any match |

Phase modules (each WP named in 6.2's table creates its module; each returns a list of problems):

| Module | Owner | Checks |
|---|---|---|
| `a_core.py` | A14 | `POST /jobs` (synthetic posting) → screening completes → generation reaches `ready` (fake) → `GET /jobs/{id}/resume/provenance` has lines → `PUT /jobs/{id}/resume` adding an invented line → provenance shows `no_source`, pdf download 409 `truth_blocked` → contest with `where:"new"` and confirm → download 200; expects `routing` decision, `resume_score` + `truth_fail` + `edited` + `gap_contested` feedback, `worker.screening`/`worker.generation` spans, one `twin.write` event and a `twin_changes` row; `GET /estimate?action=tailor` > 0 basis set; `GET /status` agent idle at the end |
| `b_discover.py` | B8 | copy `service/tests/fixtures/bridge/live/scan-history.tsv` into the temp data root's `career-ops-root/data/`; call `bridge.ingest.ingest_new_history_rows` in-process against `ctx.db` (the module imports the service package; there is no network scan and no smoke-only endpoint); then over HTTP: `GET /discover` groups match the `triage` decisions (one per inserted, non-filtered row); skip + restore record two overrides |
| `c_people.py` | C8 | create a campaign + person (`contactWhen: now`) → draft the step (fake `outreach_note`) → `/sent` with an edited text → `edited` feedback with edit distance > 0, `followup_timing` decision, contact `last_contacted_at` set; `GET /people/queue` records `contact_queue_rank` |
| `d_today.py` | D8 | move a job to applied → two follow-ups seeded with a `followup_timing` decision; `GET /today` returns items and `today_rank` decisions; paste the sample rejection → `reply_match` + `reply_class` decisions; confirm → job rejected, follow-ups stopped, `outcome` feedback |
| `e_tier.py` | E8 | screened job is `awaiting_tier` → `GET …/tier-suggestion` (`tier_suggest` decision) → choose the other tier → override recorded; tier B → Prepare done with $0 spend (no new `llm_calls`); questions draft (fake `answer`) → approve → `accepted` feedback + `twin.write` for `Answer_Bank.md` |
| `f_obs.py` | F9 | `dev.enabled=true` → `/dev/calls` lists the smoke calls with `whatYouDid`; `/dev/prompts?promptId=resume` has version stats; `/dev/overrides` shows the smoke overrides; `/dev/export?kind=calls&format=jsonl` parses; mark one call golden → file under `eval/cases/` in the temp data root (smoke sets `TWIN_ROOT`/data paths so nothing touches the repo's `eval/`) |

### 6.5 Live checks (real keys or network, small cost)

| When | Check | Cost |
|---|---|---|
| End of wave A-2 | Screen one real job on your configured provider; `llm_calls` row has prompt id/version, `run_uid`, latency; trace file opens | ≈ $0.01 |
| End of Phase A | Tailor one real resume end to end; truth view shows sources from your real Twin | ≈ $0.30 |
| End of wave B-2 | `POST /scans` with 3 real companies (one deliberately wrong board URL): receipt counts sensible, board health shows the wrong one failing, `scan_results` grouped | $0.00 |
| End of Phase C | Import your real Connections.csv; spot-check 5 warm paths | $0.00 |
| End of Phase D | Paste 3 real employer emails (one each: rejection, invite with .ics, auto-confirmation) | $0.00 |
| End of Phase E | Fill one real Greenhouse form without submitting; verify Submit untouched and demographics flagged | $0.00 |

### 6.6 Observability gates (tests that fail the build)

| Gate | Test | Added by |
|---|---|---|
| Only `llm/client.py` imports providers; providers called only in `_invoke`; only `bridge/runner.py` spawns `node` | `tests/test_layering.py` rules 5–7 | A5 |
| Every provider call has a traced row with prompt id, version, run uid | `tests/worker/test_trace_coverage.py` | A5 |
| Prompt text changes need a version bump; every prompt module has a spec | `tests/prompts/test_registry.py` | A2 |
| No secrets in logs or traces | `tests/obs/test_no_secrets.py` | A5 (needs the client) |
| Decision helpers dedup and record overrides | `tests/obs/test_decisions.py` | A2 |
| Each feature's instrumentation | the WP's API tests assert the rows named in its **Instrumentation** section | every feature WP |
| No secrets or private data committed | `.githooks/pre-commit` (blocks the commit) and `tests/test_repo_hygiene.py` (fails pytest and CI) | A1 |

`tests/obs/test_no_secrets.py` needs the traced client, so **A5 owns and writes it**; A2 writes only the redaction unit tests.

### 6.7 CI

- GitHub Actions (`.github/workflows/ci.yml`) runs: service (uv sync, ruff, format, pytest), extension (npm ci, build, typecheck, test), web (A3 adds the same job). `pdflatex` tests skip in CI (existing `skipif`); bridge runner tests skip without `node` (Ubuntu runners have Node, so they run).
- Playwright e2e, the smoke run and live checks run **locally only** (PL-D19).
- CI is advisory for local merges: Priya merges locally after the local checks; pushing `main` runs CI as a second opinion.

### 6.8 Windows notes

- Run everything in PowerShell from the worktree root; `uv` and `npm` resolve per worktree (each worktree has its own `.venv` and `node_modules`; first run in a new worktree takes a few minutes).
- Ports: real service 4317. E2E and smoke never use a fixed port, because 2–3 worktrees run checks at the same time: Playwright uses `E2E_PORT` or asks the OS for a free one (A7's `playwright.config.ts`), and the smoke runner uses `SMOKE_PORT` or a free one (`smoke_port()` binds port 0 on 127.0.0.1, reads the port, closes the socket). `run_fake_service.py --port` still defaults to 4399 for manual runs. Stop a stray service before starting another (`career-os` refuses a busy port).
- Line endings: `.gitattributes` keeps `vendor/**` byte-exact; snapshot files are written with `newline="\n"`.
- Long paths: worktrees live next to the repo (`C:\Users\bpriy\PROJECT\career-OS-wp-a1`), short enough for Node.
- Hooks: in each new worktree run `git config core.hooksPath .githooks` (the runbook includes it).

---

## 7. Parallel execution plan

### 7.1 Rules

1. **One owner per file per wave.** Every file a WP creates or edits is in its **Owns** list; two WPs in one wave never own the same file (the only exception: identical empty `__init__.py`).
2. **Contracts first.** Each phase's first wave holds the contracts WP (migrations, stubs, shared types) and pure-domain WPs. APIs come in the second wave, UI in the third.
3. **Merge order** inside a wave is fixed (7.2). The later merger of a wave runs `git merge main` into its branch, re-runs its checks, and regenerates any generated file named in the "Regenerate" column before Priya merges it.
4. **Conflict rule.** A conflict in a file one branch owns: that branch's version wins (the other branch should not have touched it: note it for the review). A conflict in a generated file: take `main`'s version, then regenerate. Anything else: stop and run the wave's fix-up prompt.
5. **Every merge leaves `main` green** (6.3) and the app runnable.

### 7.2 Waves

| Wave | Branches in parallel | Depends on | Merge order | Regenerate on later merge | Usable after the wave |
|---|---|---|---|---|---|
| A-1 | `wp/a1-db-foundation`, `wp/a2-obs-core`, `wp/a3-web-scaffold` | docs commit on `main` | A2 → A1 → A3 | A1: `schema.snapshot.sql` (now includes 005), `openapi.snapshot.json` | Nothing new to click: safer migrations (backups), Offer stage in the API, the observability tables and prompt registry |
| A-2 | `wp/a4-api-platform`, `wp/a5-llm-tracing`, `wp/a6-twin-direct` | A-1 | A5 → A4 → A6 | A4, then A6: `openapi.snapshot.json` | Every model call traced with prompt versions; six model groups; Twin read live (edit Twin → next run uses it); `/status`, `/estimate`; logs in `data/logs/` |
| A-3 | `wp/a7-app-shell`, `wp/a8-jobs-backend`, `wp/a9-provenance` | A-2 | A8 → A9 → A7 | A9: `openapi.snapshot.json` | `/app/` shell with Settings (models, cap, Twin folder); past applications imported (run the script); provenance API |
| A-4 | `wp/a10-jobs-board-ui`, `wp/a11-job-page`, `wp/a12-contest` | A-3 | A12 → A10 → A11 | — | **Daily use moves to `/app/`:** Jobs lists, Board view with Offer/Rejected stages, Set status, Funnel, job page with Decide and Prepare, resume editing |
| A-5 | `wp/a13-truth-ui`, `wp/a14-close-out`, `wp/b1-vendor` | A-4 | B1 → A13 → A14 | — | Truth view with Contest a gap; extension board retired; career-ops vendored |
| B-1 | `wp/b2-discover-contracts`, `wp/b3-bridge-core` | A-5 | B2 → B3 | B3: none (Health shape unchanged) | Bridge can run career-ops scripts; health shows Node and career-ops status |
| B-2 | `wp/b4-scan-ingest`, `wp/b5-companies`, `wp/b6-discover-api` | B-1 | B4 → B5 → B6 | B5, B6: `openapi.snapshot.json` only if their response models differ from B2's (they should not) | Scans run at 07:00/13:00; seed your companies from the JobRadar CSV (`seed_companies.py`) |
| B-3 | `wp/b7-discover-ui`, `wp/b8-companies-ui` | B-2 | B7 → B8 | — | **Discover and Companies in the UI.** Retire JobRadar |
| C-1 | `wp/c1-people-contracts`, `wp/c2-people-domain`, `wp/c3-drafting` | B-3 | C1 → C2 → C3 | C3: `registry.lock.json` (adds `outreach_note`) | — (foundation) |
| C-2 | `wp/c4-contacts-api`, `wp/c5-steps-campaigns`, `wp/c6-imports-reach` | C-1 | C4 → C5 → C6 | — | Import Connections.csv via API; triggers fire on scans |
| C-3 | `wp/c7-people-ui`, `wp/c8-campaign-reach-ui`, `wp/c9-popup-v2` | C-2 | C9 → C7 → C8 | — | **People, campaigns, Reach step, popup Person tab** |
| D-1 | `wp/d1-today-contracts`, `wp/d2-reply-ports`, `wp/d3-today-domain` | C-3 | D1 → D3 → D2 | — | — (foundation) |
| D-2 | `wp/d4-today-api`, `wp/d5-followups`, `wp/d6-replies-api` | D-1 | D4 → D5 → D6 | D5: `registry.lock.json` (adds `followup_email`) | Follow-ups seeded on Applied |
| D-3 | `wp/d7-today-ui`, `wp/d8-replies-ui` | D-2 | D7 → D8 | — | **Today is home; Paste a reply; Follow up step** |
| E-1 | `wp/e1-tier-contracts`, `wp/e2-apply-ports`, `wp/e3-tier-domain` | D-3 | E1 → E3 → E2 | — | — (foundation) |
| E-2 | `wp/e4-decide-api`, `wp/e5-answers`, `wp/e6-apply-backend` | E-1 | E4 → E5 → E6 | E5: `registry.lock.json` | Screened jobs wait for your tier choice (PL-D15) |
| E-3 | `wp/e7-decide-prepare-ui`, `wp/e8-apply-ui` | E-2 | E7 → E8 | — | **Tier A/B, answers, cover letters, Fill this application** |
| F-1 | `wp/f1-insights-contracts`, `wp/f2-insights-domain` | E-3 | F1 → F2 | — | — (foundation) |
| F-2 | `wp/f3-interviews-api`, `wp/f4-insights-memory-api`, `wp/f5-dev-api` | F-1 | F3 → F4 → F5 | — | Eval replay CLI usable |
| F-3 | `wp/f6-interviews-ui`, `wp/f7-insights-ui`, `wp/f8-memory-ui` | F-2 | F6 → F7 → F8 | — | **Interviews, Insights, Memory** |
| F-4 | `wp/f9-developer-ui` | F-3 | F9 | — | **Developer view.** Everything in the brief |

### 7.3 File-ownership matrices (shared or high-traffic files)

Files not listed are owned by exactly one WP via its **Owns** list in Section 5. "—" = nobody in that wave may edit it.

**Wave A-1**

| File | A1 | A2 | A3 |
|---|---|---|---|
| `db/migrate.py`, migrations 006–008, `schema.snapshot.sql` | ✔ | | |
| migration 005, `db/repos/obs.py`, `obs/**`, `domain/decision.py` | | ✔ | |
| `db/repos/__init__.py`, `db/repos/base.py` | ✔ (canonical) | identical copy only if needed | |
| `domain/types.py`, `domain/board.py`, `api/meta.py`, `config.py`, `profile.py`, `worker/{generate,screen,resume_edit}.py` (load_profile lines) | ✔ | | |
| `rules.py`, `prompts/*.py`, `prompts/registry.lock.json`, `pyproject.toml` | | ✔ | |
| `openapi.snapshot.json` | ✔ | | |
| `.githooks/pre-commit`, `tests/test_precommit_guard.py`, `tests/test_repo_hygiene.py` | ✔ | | |
| `web/**`, `shared/**`, `extension/{tsconfig.json,vite.config.ts,src/types.ts}`, `.github/workflows/ci.yml` | | | ✔ |
| `app.py`, `db/repo.py` | — | — | — |

**Wave A-2**

| File | A4 | A5 | A6 |
|---|---|---|---|
| `app.py`, `api/{errors,webapp,auth,status,estimate,signals,tasks}.py`, `domain/contracts/platform.py`, `db/repos/platform.py` | ✔ | | |
| `llm/**`, `worker/{generate,screen,resume_edit,steps}.py`, `domain/settings.py`, `api/{settings,resume}.py`, `db/repo.py`, `rules/pricing.json`, `rules.py` | | ✔ | |
| `tests/test_layering.py`, `tests/worker/**`, `tests/llm/**`, `tests/obs/test_no_secrets.py` | | ✔ | |
| `twin_paths.py`, `twin_write.py`, `profile.py`, `config.py`, `api/health.py`, `worker/{loop,schedule,housekeeping}.py`, `db/repos/twin.py`, `tests/conftest.py`, `tests/fixtures/twin/**` | | | ✔ |
| `openapi.snapshot.json` | ✔ (first) | | ✔ (regenerates after A4) |

**Wave A-3**

| File | A7 | A8 | A9 |
|---|---|---|---|
| `web/src/App.tsx`, `web/src/shell/**`, section page placeholders, `web/src/settings/**`, `web/playwright.config.ts`, `web/e2e/{shell,settings}.spec.ts`, `scripts/{run_fake_service.py,check.ps1}`, `scripts/{e2e_seeds,smoke}/**` (runner + base) | ✔ | | |
| `api/{jobs,funnel}.py`, `domain/{steps,models}.py`, `domain/contracts/jobs.py`, `db/repo.py`, `scripts/import_applications.py` | | ✔ | |
| `app.py`, `api/{truth,artifacts,resume}.py`, `domain/provenance.py`, `domain/contracts/truth.py`, `latex/checks.py`, `db/repos/truth.py`, `worker/{generate,resume_edit}.py` | | | ✔ |
| `openapi.snapshot.json` | | ✔ (first) | ✔ (regenerates after A8) |

**Wave A-4**

| File | A10 | A11 | A12 |
|---|---|---|---|
| `web/src/jobs/*.tsx` (not `job/`), `web/src/insights/**`, `e2e/jobs.spec.ts`, seed `a1_jobs.py` | ✔ | | |
| `web/src/jobs/job/**`, `e2e/job.spec.ts`, seed `a2_job_page.py` | | ✔ | |
| `app.py`, `api/contests.py`, `domain/contest.py`, `domain/contracts/contests.py`, `prompts/contest_*.py`, `prompts/registry.lock.json`, `llm/schemas.py`, `db/repos/contests.py`, `openapi.snapshot.json` | | | ✔ |

**Wave A-5**

| File | A13 | A14 | B1 |
|---|---|---|---|
| `web/src/jobs/job/{TruthView,TruthLine,SourceBox,ContestPanel,GapsPanel,CandidatesPicker}.tsx`, `e2e/truth.spec.ts` | ✔ | | |
| `docs/**`, `README.md`, `extension/**`, `scripts/smoke/a_core.py` | | ✔ | |
| `vendor/**`, `scripts/vendor_career_ops.py`, `NOTICE.md`, `.gitattributes`, `.gitignore`, `tests/bridge/test_vendor_manifest.py` | | | ✔ |

**Wave B-1**

| File | B2 | B3 |
|---|---|---|
| migration 009, `schema.snapshot.sql`, `domain/types.py`, `domain/contracts/{discover,companies,tasks}.py`, `api/{discover,scans,companies,boards,suggestions,tasks}.py`, `app.py`, `db/repos/tasks.py`, `worker/{tasks,loop,hooks}.py`, `worker/task_handlers/**`, `bridge/{__init__,ingest}.py`, `shared/types/**`, `tests/factories.py`, `openapi.snapshot.json` | ✔ | |
| `bridge/{paths,env,runner,scripts,readers,writers}.py`, `api/health.py`, `tests/bridge/**` (except `__init__.py` shared-empty), `tests/fixtures/{fake_node,bridge}/**` | | ✔ |

**Wave B-2**

| File | B4 | B5 | B6 |
|---|---|---|---|
| `worker/task_handlers/{scan,liveness}.py`, `worker/{schedule,housekeeping}.py`, `bridge/ingest.py`, `domain/{triage,reposts,lanes}.py`, `db/repos/scans.py`, `api/{scans,status}.py`, `domain/settings.py`, `api/settings.py`, `db/repo.py` | ✔ | | |
| `api/{companies,boards,suggestions}.py`, `db/repos/companies.py`, `worker/task_handlers/{companies,suggestions,boards}.py`, `scripts/seed_companies.py` | | ✔ | |
| `api/discover.py`, `db/repos/discover.py`, `worker/task_handlers/discover.py` | | | ✔ |

**Wave B-3**: B7 owns `web/src/jobs/DiscoverTab.tsx`, `web/src/jobs/discover/**`, `web/src/jobs/JobsPage.tsx`; B8 owns `web/src/jobs/CompaniesTab.tsx`, `web/src/jobs/companies/**`, `web/src/settings/ScanPanel.tsx`, `scripts/smoke/b_discover.py`.

**Wave C-1**

| File | C1 | C2 | C3 |
|---|---|---|---|
| migrations 010–011, `schema.snapshot.sql`, `domain/{types,models,likelihood,card}.py`, `domain/contracts/{people,campaigns,capture,reach}.py`, `api/{contacts,people,steps,campaigns,triggers,imports,reach,capture}.py`, `app.py`, `db/repo.py`, `worker/task_handlers/{__init__,connections}.py`, `shared/types/**`, `web/src/test/fixtures/job_detail.json`, `tests/factories.py`, `openapi.snapshot.json` | ✔ | | |
| `domain/{contacts,contact_queue,triggers,sequences,linkedin_url}.py`, `rules/networking.json`, `rules.py` | | ✔ | |
| `prompts/outreach_note.py`, `prompts/registry.lock.json`, `llm/schemas.py`, `domain/facts.py`, `worker/drafting.py` | | | ✔ |

**Wave C-2**: C4 owns `api/{contacts,people,capture}.py`, `db/repos/contacts.py`; C5 owns `api/{steps,campaigns,triggers,suggestions}.py`, `db/repos/{steps,campaigns}.py`, `worker/{hooks,housekeeping}.py`, `db/repo.py`; C6 owns `api/{imports,reach}.py`, `worker/task_handlers/connections.py`, `db/repos/imports.py`.

**Wave C-3**: C7 owns `web/src/people/{PeoplePage,EveryonePage,PersonPage}.tsx` + its components; C8 owns `web/src/people/{CampaignsPage,CampaignPage}.tsx`, `web/src/people/campaign/**`, `web/src/jobs/job/{ReachStep.tsx,reach/**}`, `scripts/smoke/c_people.py`; C9 owns `extension/**`.

**Wave D-1**: D1 owns migration 012, `schema.snapshot.sql`, `domain/types.py`, `domain/contracts/{today,replies}.py`, `api/{today,followups,replies,todo}.py`, `app.py`, `db/repos/followups.py`, `shared/types/**`, `web/src/today/PasteReplyHost.tsx`, `tests/factories.py`, `openapi.snapshot.json`; D2 owns `domain/replies/**`; D3 owns `domain/{followups,today}.py`, `rules/today.json`, `rules.py`.

**Wave D-2**: D4 owns `api/{today,todo}.py`, `db/repos/today.py`; D5 owns `api/{followups,jobs}.py`, `db/repo.py`, `prompts/followup_email.py`, `prompts/registry.lock.json`, `llm/schemas.py`; D6 owns `api/replies.py`, `db/repos/{replies,interviews}.py`.

**Wave D-3**: D7 owns `web/src/today/**` except `PasteReplyHost.tsx`; D8 owns `web/src/today/PasteReplyHost.tsx`, `web/src/replies/**`, `web/src/jobs/job/{FollowupStep.tsx,followup/**}`, `scripts/smoke/d_today.py`.

**Wave E-1**: E1 owns migration 013, `schema.snapshot.sql`, `domain/types.py`, `domain/contracts/{decide,answers,apply}.py`, `api/{decide,answers,cover,apply}.py`, `app.py`, `profile.py`, `rules/profile-settings.template.json`, `domain/settings.py`, `db/repo.py`, `shared/types/**`, `tests/factories.py`, `openapi.snapshot.json`; E2 owns `extension/src/content/apply/lib/**`, `extension/src/content/apply/fixtures/**`; E3 owns `domain/{tier,answers,star}.py`, `twin_paths.py`.

**Wave E-2**: E4 owns `api/decide.py`, `worker/screen.py`, `db/repo.py`, `domain/steps.py`; E5 owns `api/{answers,cover}.py`, `db/repos/answers.py`, `prompts/{answer,cover_letter}.py`, `prompts/registry.lock.json`, `llm/schemas.py`, `twin_render.py`; E6 owns `api/apply.py`, `db/repos/apply.py`, `extension/src/{background.ts,messages.ts,content/apply/index.ts}`, `extension/vite.content.config.ts`.

**Wave E-3**: E7 owns `web/src/jobs/job/{DecideStep,PrepareStep}.tsx`, `web/src/jobs/job/{decide,prepare}/**`, `web/src/settings/TierPanel.tsx`; E8 owns `web/src/jobs/job/{ApplyStep.tsx,apply/**}`, `extension/src/popup/**`, `scripts/smoke/e_tier.py`.

**Wave F-1**: F1 owns migration 014, `schema.snapshot.sql`, `domain/contracts/{interviews,insights,memory,dev}.py`, `api/{interviews,insights,memory,dev}.py` (stubs), `app.py`, `shared/types/**`, `tests/factories.py`, `.gitignore`, `openapi.snapshot.json`; F2 owns `domain/insights/**`.

**Wave F-2**: F3 owns `api/interviews.py`, `db/repos/interviews.py`, `domain/interviews.py`, `twin_render.py`; F4 owns `api/{insights,memory,today}.py`, `db/repos/insights.py`, `domain/drift.py`, `twin_git.py`; F5 owns `api/dev.py`, `db/repos/dev.py`, `scripts/eval_replay.py`, `eval_cases.py`.

**Wave F-3**: F6 owns `web/src/interviews/**`; F7 owns `web/src/insights/**`, `web/src/today/InsightBanner.tsx`; F8 owns `web/src/memory/**`.

**Wave F-4**: F9 owns `web/src/settings/{DeveloperPage.tsx,dev/**}`, `scripts/smoke/f_obs.py`.

### 7.4 Calendar estimate

Assumptions: a WP takes one Sonnet session of 2–6 hours; Priya spends about 45 minutes per wave on merges, checks and the Opus review; a wave finishes in about one working day.

| Phase | Waves | WPs | Parallel (2–3 at once) | One at a time |
|---|---|---|---|---|
| A | 5 | 14 (+B1) | 5 days | 8 days |
| B | 3 | 7 | 3 days | 4 days |
| C | 3 | 9 | 3 days | 5 days |
| D | 3 | 8 | 3 days | 4 days |
| E | 3 | 8 | 3 days | 4.5 days |
| F | 4 | 9 | 3.5 days | 5 days |
| **Total** | **21** | **56** | **≈ 20.5 working days** | **≈ 30.5 working days** |

Starting Friday 2026-11-06 with five working days a week: Phase A done ≈ Nov 12, B ≈ Nov 17, C ≈ Nov 20, D ≈ Nov 25, E ≈ Nov 30, F ≈ Dec 4. That leaves December and January for the search with every feature in place, and the most valuable pieces (Discover, People) usable before Thanksgiving.

---

## 8. Prompts

### 8.0 How to use these prompts

- One Sonnet 5.5 session per branch, **effort medium**, started inside that branch's worktree (`C:\Users\bpriy\PROJECT\career-OS-wp-<id>`). Paste the prompt from the WP's fenced block exactly.
- Every prompt tells the session to read §8.1 (common rules) first. §8.1 is part of every prompt.
- Before Priya merges the **later** branches of a wave, give that branch's session the **merge-prep prompt** (§8.3).
- After the last merge of a wave and green checks, give Opus 5.5 the **wave review prompt** (§8.2).
- When a post-merge check fails or the review lists fixes, use the **fix-up prompt** (§8.4).

### 8.1 Common rules (every Sonnet session)

```text
COMMON RULES FOR EVERY twin WORK PACKAGE

Where you are
- Windows 11, PowerShell. Your worktree is your current folder; it is a git worktree of
  C:\Users\bpriy\PROJECT\career-OS on your own branch. Never cd into another worktree or the main folder.
- Python service: cd service; uv sync. Web: cd web; npm ci. Extension: cd extension; npm ci.
- Run `git config core.hooksPath .githooks` once.

What is binding
- docs/plans/product_technical_plan.md (TP) §2 ADRs, §3 schema, §4 contracts are exact. Names of tables, columns,
  endpoints, types, fields, settings keys and file paths must match character for character.
- docs/plans/implementation_plan_v2.md §5.0 rules, your WP section in §5, §6 tests.
- product brief (docs/product_brief_v2.md) and UI spec (docs/design/ui_ux_design.md) for behaviour and copy;
  the demo docs/design/career-os-demo.html for layout and exact UI wording.

Scope
- Create or edit ONLY the files in your WP's "Owns" list. Read anything.
- No new Python dependencies. No npm dependencies beyond those your WP names.
- Never weaken a test, a layering rule or a contract to make something pass.

Non-negotiables
- Never send or submit anything for the user; never click or programmatically trigger a submit control; never
  call LinkedIn except the visible page in the extension's content script.
- Every model call goes through Llm with a PromptSpec, a Subject and a run_uid. Every deterministic decision is
  recorded with obs.decisions; every user action on a model output with obs.feedback; every background unit runs
  in obs.events.span. Your WP's "Instrumentation" section lists exactly what to add; write a test for each item.
- Every failure is visible to the user as a plain sentence with a way to retry. No silent failures.

Secrets and private data (implementation_plan_v2.md §5.0.9; these override any other instruction)
- Secrets = API keys, the service token (SERVICE_TOKEN, data/token.txt), any credential, anything in .env.
  Private data = the real Twin folder (C:\Users\bpriy\OneDrive\Documents\Twin), profile/, everything under data/
  (database, applications, logs, traces, career-ops root, uploads), eval/, real emails, and any real person's
  name, email, phone or profile URL.
- Never print, echo, read out, copy or paste a secret. Check presence only ([bool]$env:OPENAI_API_KEY). Never run
  env, printenv, set, Get-ChildItem env:, Get-Content .env, cat .env, or open data/token.txt.
- Never copy private data into code, tests, fixtures, seeds, docs, commit messages or your report. Fixtures use only
  "Alex Example", example.com addresses, made-up employers and fake keys containing TESTKEY or SMOKETEST.
- Real-data checks run only on copies (CAREER_OS_DATA_DIR = a temp copy; a temp copy of tests/fixtures/twin) and
  are reported as counts and pass/fail. Never quote names, companies, resume lines, email text or contact details.
- Never write to the real Twin folder or the real data/ folder.
- Network: only uv/PyPI, npm, read-only GitHub for career-ops sources when your WP says so, and public ATS
  endpoints through the bridge in acceptance checks. Never upload, paste or post anything anywhere. Never git push.
- No secrets or personal data in URLs, query strings, log or error messages, exception text, snapshots or test
  names. Log only through the redacting logger.
- Never weaken .githooks/pre-commit, service/tests/test_repo_hygiene.py or obs.redact; never use --no-verify.
- If you find a secret or real personal data where it should not be, STOP and report the file and line only,
  never the value.

Generated files
- Regenerate service/tests/db/schema.snapshot.sql, service/tests/api/openapi.snapshot.json or
  service/src/career_os/prompts/registry.lock.json ONLY if your Owns list names the file. Commands:
    uv run python -m career_os.db.dump_schema > tests/db/schema.snapshot.sql      (from service/; write LF)
    (OpenAPI: follow the docstring in service/tests/api/test_openapi_contract.py)
    uv run career-os-prompts lock                                                 (from service/)

Git
- Small commits, each green. Subject "<area>: <imperative summary>", body ends with the line "WP: <ID>".
  Areas: db obs llm api worker bridge domain web ext docs tests scripts.
- Never merge, rebase or push. Never edit main. Never delete branches or worktrees.

Checks before you finish
- scripts/check.ps1 (backend WPs), scripts/check.ps1 -E2E (UI WPs), scripts/check.ps1 -E2E -Smoke (last WP of a
  phase). Before WP A7 creates check.ps1, run the commands in implementation_plan_v2.md §5.0.3.
- Then run your WP's Acceptance steps yourself where possible and record the results.

Stop and report, don't guess
- Stop, commit what is green, and end your report with "STOP: <reason>" when: a contract looks wrong or missing;
  a file outside your Owns list needs a change; career-ops behaves differently from TP §4.20; a test that passed
  before your change fails for a reason outside your files; the change would exceed ~800 lines (excluding
  generated files and fixtures); a non-negotiable is at risk; or anything in your instructions is ambiguous.

Final report (always)
1. What you built (bullets, with file paths).
2. Tests added and the command output summary (counts).
3. Acceptance results, step by step.
4. Anything skipped or simplified, and why.
5. Exact versions of any new npm packages.
6. "STOP: …" if you stopped.
```

### 8.2 Wave review prompt (Opus 5.5)

```text
You are reviewing wave <WAVE> of the twin v2 build in C:\Users\bpriy\PROJECT\career-OS (main, all branches of the
wave merged). Read docs/plans/implementation_plan_v2.md §5.0, §6, §7 (row for <WAVE>, its ownership matrix) and the
§5 sections of these WPs: <WP IDS>. Read docs/plans/product_technical_plan.md sections those WPs cite.

Do this, in order, without editing any file:
1. git log --oneline <previous-wave-tag>..main and git diff --stat <previous-wave-tag>..main. Note every file changed
   that is NOT in the owning WP's Owns list.
2. Run scripts/check.ps1 -E2E -Smoke (Smoke only if scripts/smoke/run.py exists). Report failures verbatim.
3. For each WP: check each Acceptance item you can verify from code, tests or a running service (start it with
   scripts/run_fake_service.py --port 4399 when you need the API). Mark each item PASS / FAIL / NOT VERIFIABLE.
4. Contracts: compare every endpoint, model, TS type, table and column the WPs touched with TP §3–§4. List each
   difference (name, field, type, status code, error code).
5. Instrumentation: for each item in each WP's "Instrumentation" section, find the code and the test that proves it.
   Then query the smoke database (or a fake-service run) for: llm_calls rows missing prompt_id/prompt_version/
   prompt_hash/run_uid/payload_path; decision_log rows without '@' in rule_ref; feedback rows with dangling ids;
   'started' events with no end. Any model call path not going through Llm._invoke is a blocker.
6. Secrets and private data (implementation_plan_v2.md §5.0.9). Any hit is a blocker:
   a. uv run pytest -q tests/test_repo_hygiene.py tests/test_precommit_guard.py (from service/).
   b. git diff <previous-wave-tag>..main: no file under profile/, data/, eval/, vendor/career-ops-tests/, no .env*,
      *.sqlite*, token.txt, *.jsonl, *.json.gz; no added line matching a secret pattern unless it contains
      TESTKEY, SMOKETEST or EXAMPLE.
   c. Fixtures, seeds and test data: synthetic only (no real names, companies Priya applied to, resume lines,
      emails or contact details).
   d. data/logs and data/traces from the smoke/e2e runs (decompress .gz): no 'sk-' key, no 'Bearer ' value, no
      e2e or smoke token.
   e. Commit messages (git log <previous-wave-tag>..main) and the sessions' reports: no secrets, no real personal data.
   f. New network calls in code: only the model provider via Llm, public ATS/career-ops endpoints via the bridge,
      127.0.0.1, and the Remote Rocketship jobs API through career_os.remote_rocketship (key sent only in the Authorization header, never logged or returned). Anything else is a blocker.
   In your own output, never quote a secret or personal value: cite file:line only.
7. Non-negotiables: nothing sends or submits; Twin writes only through twin_write; career-ops never writes SQLite;
   every failure path ends in a visible state with Retry.
8. Code quality only where it risks correctness: missing error handling, unbounded queries, N+1 queries on list
   endpoints, untested branches in rules.

Output:
- Verdict: GREEN (ship) / YELLOW (ship, follow-ups listed) / RED (revert or fix before the next wave).
- Table of findings: severity (blocker / should-fix / nice), file:line, what, why.
- For every blocker and should-fix: a fix-up prompt in the §8.4 format, small (one WP-sized change at most,
  ideally < 150 lines), naming the branch to create (wp/fix-<wave>-<n>), the files it may edit, the test that
  proves the fix, and the commands that must pass.
- Then tag suggestion: git tag wave-<WAVE> (Priya runs it after GREEN/YELLOW).
```

Fill-ins per wave: `<WAVE>` (e.g. `A-2`), `<WP IDS>` (Section 7.2), `<previous-wave-tag>` (`wave-<previous>`; for A-1 use the docs commit).

### 8.3 Merge-prep prompt (later branches of a wave)

```text
Your branch wp/<id>-<slug> is about to be merged after <EARLIER BRANCHES> landed on main.
1. git fetch is not needed (local repo). Run: git merge main   (inside your worktree; do not rebase).
2. Resolve conflicts with implementation_plan_v2.md §7.1 rule 4: in a file your WP owns, keep your version and
   re-apply main's changes only if they are outside your WP's purpose; in a generated file, take main's version
   (git checkout --theirs <file>) and regenerate it (§8.1 Generated files); anything else: STOP and report.
3. Regenerate the files listed for your branch in §7.2 "Regenerate on later merge".
4. Run your WP's checks again (scripts/check.ps1 with the flags for your WP kind).
5. Commit "chore: merge main and regenerate <files>" with body "WP: <ID>". Report conflicts you resolved.
```

### 8.4 Fix-up prompt (template)

```text
Fix-up <wave>-<n> for twin. Read implementation_plan_v2.md §8.1 (common rules) first; they apply.
Branch: wp/fix-<wave>-<n> from main.  Worktree: ../career-OS-fix-<wave>-<n>.
Problem: <one paragraph from the review or the failing check, with the exact error output>.
Files you may edit: <list>. Do not edit anything else.
Contract to respect: <TP section>.
Do: <the smallest change that fixes it>.
Prove it: add or change <test>, which fails before your change and passes after.
Commands that must pass: scripts/check.ps1 <flags>.
Commit: "<area>: <summary>" with body "WP: FIX-<wave>-<n>".
Stop and report instead of guessing if the fix needs a file outside the list or a contract change.
```

### 8.5 Branch prompts: Phase A

#### A1 · `wp/a1-db-foundation` · worktree `career-OS-wp-a1` · Sonnet 5.5 medium

```text
You are implementing WP A1 "DB foundation" of the twin v2 plan. Branch wp/a1-db-foundation (from main).
Read fully, in this order: docs/plans/implementation_plan_v2.md §8.1, §5.0, §5.2 "WP A1"; then
docs/plans/product_technical_plan.md §3.1, §3.2, §3.3, §3.4 (migrations 006, 007, 008 only), §3.7, §4.2 (Meta).
Goal: a safer migration runner (backup + foreign-keys-off rebuild mode), migrations 006–008 (six model groups data
move, jobs rebuild with the Offer stage and import columns, truth and Twin tables), the Offer stage in board rules
and GET /meta, area-repo base class, test factories, Config.twin_root and CAREER_OS_DATA_DIR, and the
load_profile(..., twin_root=) signature. Features: JOB-2 (Offer plumbing), OBS (runner safety), PL-D7 columns.
Edit only WP A1's Owns list. Do NOT touch: migration 005, obs/**, prompts/**, rules.py, pyproject.toml (WP A2);
web/**, shared/**, extension/** (WP A3); app.py and db/repo.py (nobody this wave). In worker/generate.py,
worker/screen.py and worker/resume_edit.py change only the load_profile(...) line.
Contracts: the SQL of migrations 006–008 exactly as TP §3.4; MANUAL_TRANSITIONS/CLOSABLE_FROM as TP §3.3;
Meta additions stageOf, stageLabels, boardColumns, offerOutcomes as TP §4.2.
Instrumentation: none in this WP.
Secrets guard: steps 12–13 add the stricter .githooks/pre-commit and service/tests/test_repo_hygiene.py
(§5.0.9). Build any key-shaped test strings from parts so no test file holds a real-looking key.
Steps: WP A1 steps 1–13, in order. Also fix the SyntaxWarning in service/tests/domain/test_verify.py:121 by
making that string raw (one-character change; allowed).
Tests: tests/db/test_migrations.py (all six tests named in WP A1), updated tests/domain/test_board.py, new
tests/api/test_meta.py; regenerate schema.snapshot.sql and openapi.snapshot.json.
Commands: the §5.0.3 commands (check.ps1 does not exist yet). All 467+ existing tests must pass.
Done when: every WP A1 Acceptance item passes (use a COPY of data/career-os.sqlite under a temp folder with
CAREER_OS_DATA_DIR; never open the real data/ database for writing).
Specific stop triggers: the 004→007 upgrade changes any existing job value; PRAGMA foreign_key_check reports rows.
```

#### A2 · `wp/a2-obs-core` · worktree `career-OS-wp-a2` · Sonnet 5.5 medium

```text
You are implementing WP A2 "Observability core" of the twin v2 plan. Branch wp/a2-obs-core (from main).
Read fully: implementation_plan_v2.md §8.1, §5.0, §5.2 "WP A2"; product_technical_plan.md ADR-0027 to ADR-0034
(§2.6), §3.4 migration 005, §3.7 (DecisionKind, FeedbackKind, EventSource, EventStatus, LlmStatus, SubjectType).
Goal: the obs/ package (redact, JSONL logging, events + span, decisions with dedup and overrides, feedback with
diff/edit distance, trace payload files, prompt registry with lock + CLI, retention purge), migration 005,
ObsRepo, domain/decision.py, Rules.fileVersions + rule_ref(), and PromptSpec constants on every prompts/*.py
module with registry.lock.json. Features: OBS-1 storage, OBS-2, OBS-3, OBS-4, OBS-5, retention.
Edit only WP A2's Owns list. Do NOT touch: db/migrate.py, migrations 006–008, domain/types.py, domain/board.py,
api/**, config.py, profile.py, worker/** (WP A1 / later WPs); web/**, shared/** (WP A3); app.py, db/repo.py,
llm/** (nobody this wave). Prompt modules: append the PROMPT constants only; do not change any prompt text.
db/repos/__init__.py and base.py: WP A1 creates them; create byte-identical copies (§5.0.4 text) only if your
branch needs them to import; STOP if you need any difference.
Contracts: migration 005 SQL exactly (TP §3.4); helper signatures in WP A2 steps 4–13.
Instrumentation: you build the helpers; no feature code calls them yet. Prove each helper with the tests listed.
Steps: WP A2 steps 1–14, in order.
Tests: tests/obs/* and tests/prompts/test_registry.py and tests/test_rules_file_versions.py and
tests/obs/test_migration_005.py as listed in WP A2.
Commands: §5.0.3 commands. Then: uv run career-os-prompts lock must leave the lock unchanged.
Done when: every WP A2 Acceptance item passes (including the deliberate prompt edit that must fail the test;
revert it afterwards).
```

#### A3 · `wp/a3-web-scaffold` · worktree `career-OS-wp-a3` · Sonnet 5.5 medium

```text
You are implementing WP A3 "Web scaffold, shared/, theme, router, Phase A types". Branch wp/a3-web-scaffold.
Read fully: implementation_plan_v2.md §8.1, §5.0 (esp. 5.0.6), §5.2 "WP A3"; product_technical_plan.md ADR-0017,
ADR-0020, ADR-0021, §4.0.2, §4.1, §4.2, §4.3, §4.4; the CSS and markup of docs/design/career-os-demo.html lines
1–400; extension/src/types.ts, messages.ts, board/moves.ts.
Goal: the web/ Vite + React app (served later at /app/), the shared/ folder (types for common/core/platform/jobs/
truth, http, routes, moves, format, theme.css with the demo tokens and component classes), the router, api client,
useApi, toast, UI components, placeholder route pages, the extension re-pointed at @shared types, and a web CI job.
Edit only WP A3's Owns list (web/**, shared/**, the listed extension config files, extension files whose only change
is an import path or the LegacyContactStatus rename, .github/workflows/ci.yml). Do NOT touch service/**.
Contracts: TS types exactly as TP §4.1–4.4 (field names, optionality, null vs optional per TP §4.0.2); routes
exactly as the TP §4.2 route table; theme tokens copied verbatim from the demo.
Dependencies: only those in TP ADR-0017/0021. Pick exact versions published ≥ 14 days ago (npm view <pkg> time
--json) and list them in your report.
Instrumentation: none.
Steps: WP A3 steps 1–12.
Tests: routes round-trip test over every route-table row, format tests, api client tests (204, 409 with code,
network error), a render test per UI component; extension tests unchanged and green.
Commands: §5.0.3 commands for extension and web.
Done when: WP A3 Acceptance passes (build output under /app/assets/, dev server placeholder at
/app/jobs/12/prepare, theme persists, extension builds with 46 tests passing).
```

#### A4 · `wp/a4-api-platform` · worktree `career-OS-wp-a4` · Sonnet 5.5 medium

```text
You are implementing WP A4 "API platform". Branch wp/a4-api-platform (from main after wave A-1).
Read fully: implementation_plan_v2.md §8.1, §5.0, §5.2 "WP A4"; product_technical_plan.md ADR-0018, ADR-0019,
ADR-0027, §4.0 (all), §4.2.
Goal: ApiError + handler, /app/ SPA serving with the twin_session cookie and host check, cookie-or-Bearer auth with
X-Twin on non-GET, GET /status, GET /estimate, POST /signals/copy, GET /tasks(/{id}) tolerant of a missing table,
platform contracts, PlatformRepo, and JSONL logging configured in create_app.
Edit only WP A4's Owns list. Do NOT touch: llm/**, worker/**, domain/settings.py, api/settings.py, api/resume.py,
db/repo.py, rules/** (WP A5); twin_paths.py, twin_write.py, profile.py, config.py, api/health.py, worker/loop.py,
tests/conftest.py (WP A6).
Contracts: TP §4.0.4 ApiError body {detail, code}; §4.2 StatusOut, EstimateOut, EstimateAction (incl.
resume_edit), TaskOut, TaskList, CopySignal; the agent-state first-match rule and EstimateAction → prompt ids map.
Instrumentation: F:copied in POST /signals/copy via obs.feedback.record (test: feedback_events row with kind
'copied', llm_call_id, edit_distance); obs.logging.configure(cfg.data_dir, cfg.token) once in create_app (test: a
logged warning lands in data/logs/<today>.jsonl).
Steps: WP A4 steps 1–8. Regenerate openapi.snapshot.json.
Tests: the six test files listed in WP A4.
Commands: §5.0.3 commands.
Done when: WP A4 Acceptance passes.
```

#### A5 · `wp/a5-llm-tracing` · worktree `career-OS-wp-a5` · Sonnet 5.5 medium

```text
You are implementing WP A5 "LLM tracing, six model groups, fake provider". Branch wp/a5-llm-tracing.
Read fully: implementation_plan_v2.md §8.1, §5.0, §5.2 "WP A5"; product_technical_plan.md ADR-0023, ADR-0029,
ADR-0030, ADR-0034, ADR-0036, §3.6 (Phase A rows), §2.3 layering rules 5–7; then read llm/client.py, both providers,
worker/generate.py, worker/screen.py, worker/resume_edit.py, worker/steps.py, tests/worker/gen_stub.py fully.
Goal: every model call goes through Llm._invoke, which traces it (llm_calls row with every new column, gzip payload,
prompt_versions upsert), retries 429/5xx twice itself (SDK max_retries=0), and records failures; six model groups
in settings; a fake provider for tests/e2e; all call sites moved to the new signature with PromptSpec, Subject and
run_uid; routing decisions, resume_score/truth_fail/regenerated feedback; worker spans; layering rules 5–7; the
no-secrets test.
Edit only WP A5's Owns list. Do NOT touch: app.py, api/{errors,webapp,auth,status,estimate,signals,tasks}.py
(WP A4); twin_paths.py, twin_write.py, profile.py, config.py, api/health.py, worker/loop.py, tests/conftest.py
(WP A6); obs/** (merged in A-1: use it, don't change it; STOP if you need a change).
Contracts: Llm.structured/research signatures, Subject, Traced (ADR-0029); call-site group/prompt table in WP A5
step 8 (it supersedes the ADR-0023 table where they differ); settings keys and fresh-install defaults (TP §3.6).
Instrumentation and the test that proves each: every provider call → llm_calls row (test_client_trace.py,
test_trace_coverage.py); routing decision (test_routing_decision.py); resume_score and truth_fail feedback
(test_feedback_finalize.py); regenerated feedback on POST /jobs/{id}/regenerate (api test); worker spans
(span rows in a generation test); secrets never in logs/traces (tests/obs/test_no_secrets.py).
Steps: WP A5 steps 1–10. Fake fixtures must be static JSON (STOP if outputs must depend on the request).
Commands: §5.0.3 commands; all existing worker tests updated and green.
Done when: WP A5 Acceptance passes with the fake provider. You never use the real API keys: the live screening check is
Priya's; write in your report exactly what she should run and expect.
```

#### A6 · `wp/a6-twin-direct` · worktree `career-OS-wp-a6` · Sonnet 5.5 medium

```text
You are implementing WP A6 "Twin direct read and write-back, housekeeping". Branch wp/a6-twin-direct.
Read fully: implementation_plan_v2.md §8.1, §5.0, §5.2 "WP A6"; product_technical_plan.md ADR-0022 (with PL-D13
paths), ADR-0026, ADR-0034, §4.2 Health; then profile.py, config.py, scripts/import_twin.py, tests/conftest.py,
tests/fixtures/profile/**.
Goal: profile.py reads the Twin folder directly (twin_paths map), twin_write.write/write_and_log with atomic replace,
OneDrive-lock retries and per-change git commits (PL-D5), TwinRepo, effective_twin_root, Health.twin, the daily
housekeeping lane (retention purge) and schedule, a Twin-layout test fixture, conftest using it, and removal of
scripts/import_twin.py.
Edit only WP A6's Owns list. Do NOT touch: app.py (A4); llm/**, worker/{generate,screen,resume_edit,steps}.py,
domain/settings.py, db/repo.py (A5); obs/** (use only).
Contracts: TWIN_FILES/TWIN_DIRS/APP_FILES exactly (ADR-0022); TwinWrite, TwinWriteResult, StaleTwinFile, write();
Health.twin/node/careerOps/web (TP §4.2).
Instrumentation: write_and_log emits E:twin.write and inserts twin_changes (test_write.py); housekeeping runs in
span(housekeeping, daily) with purge counts (test_housekeeping.py).
Steps: WP A6 steps 1–11. If replacing ground_truth/ paths breaks code outside your files, STOP with the locations.
Tests: as listed in WP A6 (git tests use a temp repo created by the test).
Commands: §5.0.3 commands. Regenerate openapi.snapshot.json after merging main (you merge after A4).
Done when: WP A6 Acceptance passes. Never write to Priya's real Twin folder from tests.
```

#### A7 · `wp/a7-app-shell` · worktree `career-OS-wp-a7` · Sonnet 5.5 medium

```text
You are implementing WP A7 "App shell, Settings page, Playwright harness, fake service runner".
Branch wp/a7-app-shell. Read fully: implementation_plan_v2.md §8.1, §5.0.6, §5.2 "WP A7", §6.2, §6.4;
product_technical_plan.md §4.2, §3.6; ui_ux_design.md §2, §3, §4.12, §6, §7; the demo's header, status strip,
tab bar and Settings markup.
Goal: the twin header with six-section nav, status strip (polls /status), theme switch, phone tab bar, section page
placeholder files (all routes), Settings page (models per group, cap, Twin folder, under the hood, developer toggle
and retention) with null placeholder panels for later phases, Hood labels, the fake service runner with seed
modules, Playwright config with desktop and phone projects, scripts/check.ps1, and the smoke runner skeleton with
the common observability assertions of §6.4.
Edit only WP A7's Owns list. Do NOT touch anything under service/ (A8 and A9 own the backend this wave); the fake
service runner, the check script and the smoke runner live in scripts/.
Contracts: StatusOut, SettingsOut, Health; settings keys (TP §3.6); route table.
Instrumentation: none server-side; the smoke runner's common_observability() implements §6.4's table (prove it with
a unit test that feeds it a temp DB containing one bad row per check).
Steps: WP A7 steps 1–10.
Tests: Vitest for StatusStrip, ThemeSwitch, ModelsPanel, Hood; Playwright shell.spec.ts and settings.spec.ts
(both projects).
Commands: scripts/check.ps1 -E2E (create it first, as §6.2 shows).
Done when: WP A7 Acceptance passes.
```

#### A8 · `wp/a8-jobs-backend` · worktree `career-OS-wp-a8` · Sonnet 5.5 medium

```text
You are implementing WP A8 "Jobs backend". Branch wp/a8-jobs-backend.
Read fully: implementation_plan_v2.md §8.1, §5.2 "WP A8"; product_technical_plan.md §3.3, §3.4 (007), §4.3;
api/jobs.py, api/funnel.py, domain/models.py, db/repo.py job and funnel methods.
Goal: job list views, step states and nextStep, Offer endpoint and semantics, rejection outcome choice on moves,
import-status endpoint with the full ImportedStatus mapping, funnel incl. offer and excluding imported unknowns,
outcome feedback and routing overrides, and scripts/import_applications.py (dry run by default).
Edit only WP A8's Owns list. Do NOT touch: app.py, api/{truth,artifacts,resume}.py, worker/**, latex/** (A9);
web/** (A7).
Contracts: TP §4.3 exactly (MoveBody fields, OfferBody, ImportStatusBody, mapping table, step rules).
Instrumentation: F:outcome on the moves/endpoints listed in WP A8; O:routing on approve/rescreen/override/remove
(api tests assert the rows).
Steps: WP A8 steps 1–6. Regenerate openapi.snapshot.json (you merge first in wave A-3).
Tests: as listed in WP A8. The import script test uses a fixture TRACKER.md in tmp_path, never the real Twin.
Commands: scripts/check.ps1 (exists after A7 merges; otherwise §5.0.3).
Done when: WP A8 Acceptance passes on fixtures. Do not run the import script against Priya's real Twin: Priya runs
the dry run herself. Your report gives counts only (rows parsed, kit-file splits vs heuristic splits, statuses).
```

#### A9 · `wp/a9-provenance` · worktree `career-OS-wp-a9` · Sonnet 5.5 medium

```text
You are implementing WP A9 "Provenance backend". Branch wp/a9-provenance.
Read fully: implementation_plan_v2.md §8.1, §5.2 "WP A9"; product_technical_plan.md §3.4 (008), §4.4 (provenance
part), ADR-0022 (effective_twin_root); domain/truth.py, domain/verify.py, latex/checks.py, worker/resume_edit.py,
api/resume.py, api/artifacts.py, worker/generate.py score_and_finalize.
Goal: per-line provenance (traced / reworded with word diff and keywords / no_source) stored in resume_lines at
finalize and after manual edits; GET provenance, remove line, candidates, replace line, gaps; PDF download blocked
(409 truth_blocked) while an unresolved red line exists; API routes load the profile with effective_twin_root.
Edit only WP A9's Owns list. Do NOT touch: api/jobs.py, api/funnel.py, domain/models.py, db/repo.py (A8); web/**.
Contracts: TP §4.4 Provenance, ResumeLine, DiffToken, LineCandidates, ReplaceLineBody, GapList, Gap exactly.
Instrumentation: F:edited on remove/replace and PUT /jobs/{id}/resume; F:truth_fail with line numbers once per
artifact (tests assert rows).
Steps: WP A9 steps 1–8. You merge after A8: merge main and regenerate openapi.snapshot.json (§8.3).
Tests: as listed in WP A9; reuse the compile fakes of tests/worker/test_resume_edit.py.
Commands: scripts/check.ps1.
Done when: WP A9 Acceptance passes on seeded test data. If you also check a copy of Priya's database
(CAREER_OS_DATA_DIR = a temp copy), report counts only (lines per class), never line text.
```

#### A10 · `wp/a10-jobs-board-ui` · worktree `career-OS-wp-a10` · Sonnet 5.5 medium

```text
You are implementing WP A10 "Jobs lists, Board view, Set status, Funnel page". Branch wp/a10-jobs-board-ui.
Read fully: implementation_plan_v2.md §8.1, §5.0.6, §5.2 "WP A10"; ui_ux_design.md §4.2 (sub-tabs), §4.3, §4.3a,
§4.9 funnel panel; product_technical_plan.md §4.3; the demo's Jobs and Board screens; extension/src/board/{Board,
Card,Dialogs,moves,Archive,Funnel}.tsx (port their logic, restyle with theme classes).
Goal: Jobs page with sub-tabs (Discover/Companies placeholders), In progress and Applied lists, the Set status panel
for imported past applications, the Board view with Move to menus and the "Rejected from?" and "Offer outcome?"
dialogs, the closed (Archive) toggle, and a temporary Insights page with the funnel panel.
Edit only WP A10's Owns list. Do NOT touch web/src/jobs/job/** (A11), service/** (A12).
Contracts: GET /jobs?view, GET /meta, POST move/offer, PATCH import-status, GET /funnel (TP §4.3).
Steps: WP A10 steps 1–7.
Tests: Vitest per component with typed fixtures; Playwright jobs.spec.ts (desktop + phone).
Commands: scripts/check.ps1 -E2E.
Done when: WP A10 Acceptance passes.
```

#### A11 · `wp/a11-job-page` · worktree `career-OS-wp-a11` · Sonnet 5.5 medium

```text
You are implementing WP A11 "Job page: stepper, Decide, Prepare (existing review)". Branch wp/a11-job-page.
Read fully: implementation_plan_v2.md §8.1, §5.0.6, §5.2 "WP A11"; ui_ux_design.md §4.5 (header, stepper, Decide,
Prepare build/score panel); the demo's job page; extension/src/board/{Detail,ResumeEditor,actions}.tsx;
product_technical_plan.md §4.3, §4.4 (Provenance fields used by the score panel).
Goal: the job page with header and five-step stepper, Decide with the five decision tiles and today's actions,
Prepare with build progress/failures/retry, kit view, LaTeX editor, regenerate dialog, score panel with page fill,
keyword coverage, truth status and Download PDF (blocked state), plus placeholder Reach/Apply/Followup/TruthView files.
Edit only WP A11's Owns list. Do NOT touch web/src/jobs/*.tsx outside job/ (A10), service/** (A12).
Steps: WP A11 steps 1–4.
Tests: Vitest for tiles, ScorePanel, ResumeEditor 409; Playwright job.spec.ts.
Commands: scripts/check.ps1 -E2E.
Done when: WP A11 Acceptance passes.
```

#### A12 · `wp/a12-contest` · worktree `career-OS-wp-a12` · Sonnet 5.5 medium

```text
You are implementing WP A12 "Contest backend". Branch wp/a12-contest.
Read fully: implementation_plan_v2.md §8.1, §5.2 "WP A12"; product_technical_plan.md §2.7.3, §4.4 (contest part and
algorithm), ADR-0022, ADR-0029, ADR-0030; twin_write.py, domain/verify.py, domain/truth.py; career-ops
story-provenance-check.mjs @35b7c53 (gh api "repos/career-ops-hq/career-ops/contents/story-provenance-check.mjs?
ref=35b7c53" -H "Accept: application/vnd.github.raw"), numeric-claim rule only.
Goal: contest a gap from a red line or a requirement: number check, local section match, cheap-model fallback whose
quotes code verifies verbatim, new-fact proposal, confirm (Master Resume write via twin_write with "added by you
<date>" and git commit, then rewrite the resume line from its source, Stage 0, recompile, new provenance).
Edit only WP A12's Owns list (incl. app.py mount, llm/schemas.py append-only, registry.lock.json). Do NOT touch
web/** (A10, A11).
Contracts: TP §4.4 ContestIn, ContestOut, ContestConfirm, ContestConfirmOut, TwinChangeOut, MasterSections.
Instrumentation: L for contest_match and contest_rewrite with one run_uid stored on gap_contests; F:gap_contested
on create and confirm; E:twin.write through write_and_log (tests assert each, and that a local match makes zero
model calls).
Steps: WP A12 steps 1–5. Bump nothing else in registry.lock.json; run the lock command for your two new prompts.
Tests: test_contest.py, test_contests_api.py as listed.
Commands: scripts/check.ps1.
Done when: WP A12 Acceptance passes on seeded data with a COPY of the Twin fixture, never Priya's real Twin.
```

#### A13 · `wp/a13-truth-ui` · worktree `career-OS-wp-a13` · Sonnet 5.5 medium

```text
You are implementing WP A13 "Truth view, contest panel, honest gaps". Branch wp/a13-truth-ui.
Read fully: implementation_plan_v2.md §8.1, §5.0.6, §5.2 "WP A13"; ui_ux_design.md §4.5 Prepare (truth view,
contest panel, honest gaps; copy is exact); the demo's Prepare screen; product_technical_plan.md §4.4.
Goal: the truth view (legend, green/blue/red lines, source box with word diff, red-line actions with estimates),
candidate picker, contest panel with all states (checking, match, not in Master Resume, rejected, stale, spend cap),
and the Honest gaps panel.
Edit only WP A13's Owns list. Do NOT touch docs/**, extension/** (A14), vendor/** (B1), other web files.
Steps: WP A13 steps 1–4.
Tests: Vitest per component and the ContestPanel state machine; Playwright truth.spec.ts.
Commands: scripts/check.ps1 -E2E.
Done when: WP A13 Acceptance passes.
```

#### A14 · `wp/a14-close-out` · worktree `career-OS-wp-a14` · Sonnet 5.5 medium

```text
You are implementing WP A14 "Phase A close-out". Branch wp/a14-close-out.
Read fully: implementation_plan_v2.md §8.1, §5.2 "WP A14", §6.4 (a_core.py row); product_technical_plan.md §2.6
(ADR texts), §2.5; docs/architecture/adr/0000-template.md and README.md.
Goal: ADR files 0017–0036 (text from TP §2.6, Status Accepted), ADR index, banners on architecture.md and
roadmap-v2.md, the ADR-0023 group-table fix in TP, a new README, retire the extension board page and the Options
Models editor, add "Open twin" to the popup, bump the manifest, and write scripts/smoke/a_core.py.
Edit only WP A14's Owns list. Do NOT touch web/** (A13), vendor/** and NOTICE.md (B1).
Steps: WP A14 steps; then a_core.py implementing §6.4's row.
Commands: scripts/check.ps1 -E2E -Smoke (you are the last WP of Phase A).
Done when: WP A14 Acceptance passes and the smoke run prints SMOKE GREEN.
```

### 8.6 Branch prompts: Phase B

#### B1 · `wp/b1-vendor` · worktree `career-OS-wp-b1` · Sonnet 5.5 medium (runs in wave A-5)

```text
You are implementing WP B1 "Vendor career-ops". Branch wp/b1-vendor.
Read fully: implementation_plan_v2.md §8.1, §5.3 "WP B1"; product_technical_plan.md ADR-0024, brief §5 and §7.
Goal: scripts/vendor_career_ops.py (pinned tarball, safe extraction with tarfile filter="data", kept set, VENDOR.json),
the committed copy at 35b7c53 in vendor/career-ops/ (one commit of its own), .gitattributes, .gitignore entries,
NOTICE.md listing every RUN/PORT/ADAPT source, vendor/README.md, and the manifest test.
Edit only WP B1's Owns list. Do NOT touch service/src/**, web/**, extension/**, docs/** (A13, A14 this wave).
Never run any script from the downloaded archive except as documented (npm ci --omit=dev and node scan.mjs --help in
vendor/career-ops after copying, for the acceptance check).
Tests: service/tests/bridge/test_vendor_manifest.py.
Commands: scripts/check.ps1.
Done when: WP B1 Acceptance passes. Report the full commit sha, file count and total size of vendor/career-ops.
```

#### B2 · `wp/b2-discover-contracts` · worktree `career-OS-wp-b2` · Sonnet 5.5 medium

```text
You are implementing WP B2 "Phase B contracts". Branch wp/b2-discover-contracts.
Read fully: implementation_plan_v2.md §8.1, §5.3 "WP B2", §7.3 wave B-1; product_technical_plan.md §3.5 (009), §3.7,
§4.2 TaskOut, §4.5, §4.6, ADR-0026.
Goal: migration 009; new type literals; Pydantic contracts for discover, companies, tasks; 501 stubs for every Phase B
endpoint (tasks API real); TasksRepo; the worker tasks lane and runner; the task-handler registry with empty handler
modules; bridge/ingest.py contract stub; worker/hooks.py; shared TS types for discover and companies; factories.
Edit only WP B2's Owns list. Do NOT touch bridge/{paths,env,runner,scripts,readers,writers}.py, api/health.py,
tests/bridge/** except an empty __init__.py (B3).
Contracts: TP §3.5 009 SQL exactly; TP §4.5/§4.6 models and TS types exactly; the TaskContext/Handler/all_handlers and
ingest stub signatures in WP B2.
Instrumentation: the lane runs each task in span(worker, task.<kind>) (test_tasks_lane.py asserts the rows).
Commands: scripts/check.ps1. Regenerate schema.snapshot.sql and openapi.snapshot.json.
Done when: WP B2 Acceptance passes.
```

#### B3 · `wp/b3-bridge-core` · worktree `career-OS-wp-b3` · Sonnet 5.5 medium

```text
You are implementing WP B3 "Bridge core". Branch wp/b3-bridge-core.
Read fully: implementation_plan_v2.md §8.1, §5.3 "WP B3"; product_technical_plan.md ADR-0025, §4.20 (all);
vendor/career-ops/lib/scan-history-columns.mjs, lib/tsv-formula-escape.mjs, templates/portals.example.yml,
config/profile.example.yml (vendored in wave A-5).
Goal: RootPaths, the allowlisted child environment (no API keys, ever), the runner (timeouts, Windows tree kill,
redacted stderr tail, span per run), script registry and high-level script functions, readers (positional
scan-history with formula un-escaping, receipt with version check, portal health, liveness text, script JSON),
writers (portals.yml / profile.yml as JSON-with-comment, applications.md export), and Health.node/careerOps.
Edit only WP B3's Owns list. Do NOT touch app.py, migrations, api/{discover,scans,companies,boards,suggestions,
tasks}.py, worker/**, bridge/{__init__,ingest}.py (B2).
Contracts: TP §4.20.1–4.20.4 exactly. If templates/portals.example.yml's location_filter keys can't be filled from
scan.locations cleanly, STOP with the excerpt.
Instrumentation: E:bridge.<script-key> span per run with exitCode, durationMs, redacted stderrTail (test_runner.py).
Tests: as listed in WP B3 (skip runner tests when node is missing).
Commands: scripts/check.ps1.
Done when: WP B3 Acceptance passes.
```

#### B4 · `wp/b4-scan-ingest` · worktree `career-OS-wp-b4` · Sonnet 5.5 medium

```text
You are implementing WP B4 "Tasks lane, scheduled scans, ingest, triage". Branch wp/b4-scan-ingest.
Read fully: implementation_plan_v2.md §8.1, §5.3 "WP B4"; product_technical_plan.md §4.5 (triage, ScanStatus),
§4.20, §3.6 scan keys, ADR-0026, PL-D16; domain/lanes.py, domain/dedupe.py.
FIRST do WP B4 step 1 (live verification with the vendored scan.mjs --dry-run on 2 public companies) and save the
captured files; if anything differs from TP §4.20.4, STOP and report with the files.
Goal: lane_points, triage, repost counts, ingest (cursor, dedupe, filtered rows, decisions, hooks), the scan /
retry_board / retry_all handlers with scan_runs and board health, scan slots in the scheduler, liveness re-check in
housekeeping, POST /scans and GET /scans/latest, the scan block of /status, scan.* settings.
Edit only WP B4's Owns list. Do NOT touch api/{companies,boards,suggestions}.py, db/repos/companies.py (B5);
api/discover.py, db/repos/discover.py (B6).
Instrumentation: span(scan, run) with receipt counts and partial on exit 2; D:triage per inserted row;
E:board_health.changed on health changes (tests assert all three).
Commands: scripts/check.ps1.
Done when: WP B4 Acceptance passes (a real POST /scans against 2 companies is allowed: zero tokens).
```

#### B5 · `wp/b5-companies` · worktree `career-OS-wp-b5` · Sonnet 5.5 medium

```text
You are implementing WP B5 "Companies, board health, suggestions, seed script". Branch wp/b5-companies.
Read fully: implementation_plan_v2.md §8.1, §5.3 "WP B5"; product_technical_plan.md §4.6, §4.20.2, PL-D17.
Goal: companies CRUD with counts, discover-boards task (discover-ats preview only, never --write), bulk add, board
health statuses incl. moved and retrying, retry/retry-all requests, suggestions refresh/add/dismiss from
discover-new-companies and company-funded, and scripts/seed_companies.py (CSV, dry run by default).
Edit only WP B5's Owns list. Do NOT touch worker/task_handlers/{scan,liveness,discover}.py, bridge/ingest.py,
api/{scans,status,discover}.py.
Contracts: TP §4.6 exactly. Capture real discover-ats / discover-new-companies / company-funded outputs as fixtures
(run them against a temp root); STOP if their shape differs from what WP B5 maps.
Instrumentation: E:bridge.* via the runner; E:board_health.retry / retry_all on requests (tests).
Commands: scripts/check.ps1.
Done when: WP B5 Acceptance passes with a 5-row sample CSV of public companies.
```

#### B6 · `wp/b6-discover-api` · worktree `career-OS-wp-b6` · Sonnet 5.5 medium

```text
You are implementing WP B6 "Discover backend". Branch wp/b6-discover-api.
Read fully: implementation_plan_v2.md §8.1, §5.3 "WP B6"; product_technical_plan.md §4.5, §4.20.2 (fetch_jd,
linkedin_import), PL-D11.
Goal: GET /discover grouped with signals (fresh, tier, warm count, repost, above band) and the evaluate-all estimate;
evaluate one (fetch-jd via the bridge; a miss or a missing Node still creates the job as needs review); evaluate-all
as a task; skip/restore with overrides; filtered reasons; LinkedIn alert import through linkedin-import + ingest.
Edit only WP B6's Owns list. Do NOT touch bridge/ingest.py (B4: call ingest_new_history_rows), api/{scans,status,
companies,boards,suggestions}.py.
Contracts: TP §4.5 exactly.
Instrumentation: O:triage on skip/restore/evaluate; E:bridge.fetch_jd and E:bridge.linkedin_import (tests).
Commands: scripts/check.ps1.
Done when: WP B6 Acceptance passes.
```

#### B7 · `wp/b7-discover-ui` · worktree `career-OS-wp-b7` · Sonnet 5.5 medium

```text
You are implementing WP B7 "Discover UI". Branch wp/b7-discover-ui.
Read fully: implementation_plan_v2.md §8.1, §5.0.6, §5.3 "WP B7"; ui_ux_design.md §4.2 (all copy); the demo's
Discover screen; product_technical_plan.md §4.5, §4.6 (board health).
Goal: the Discover tab: scan status strip with Scan now, three groups with row signals, Evaluate and Evaluate all with
estimates, Skip/Restore, Why didn't I see…? with Show filtered and restore, Board health with Retry, Retry all and
Update board link, and the LinkedIn alert panel.
Edit only WP B7's Owns list. Do NOT touch web/src/jobs/CompaniesTab.tsx, web/src/jobs/companies/**,
web/src/settings/** (B8), service/**.
Tests: Vitest per component; Playwright discover.spec.ts with seed b1_discover.py.
Commands: scripts/check.ps1 -E2E.
Done when: WP B7 Acceptance passes.
```

#### B8 · `wp/b8-companies-ui` · worktree `career-OS-wp-b8` · Sonnet 5.5 medium

```text
You are implementing WP B8 "Companies UI and scan settings". Branch wp/b8-companies-ui.
Read fully: implementation_plan_v2.md §8.1, §5.0.6, §5.3 "WP B8", §6.4 (b_discover.py row); ui_ux_design.md §4.4,
§4.12 Scan; the demo's Companies and Settings screens; product_technical_plan.md §4.6, §3.6 scan keys.
Goal: Companies table with tier select, Add companies by name (find boards → preview → add), Suggested companies,
Settings › Scan panel, and scripts/smoke/b_discover.py.
Edit only WP B8's Owns list. Do NOT touch web/src/jobs/{DiscoverTab,JobsPage}.tsx, web/src/jobs/discover/** (B7).
Commands: scripts/check.ps1 -E2E -Smoke (last WP of Phase B).
Done when: WP B8 Acceptance passes and SMOKE GREEN.
```

### 8.7 Branch prompts: Phase C

#### C1 · `wp/c1-people-contracts` · worktree `career-OS-wp-c1` · Sonnet 5.5 medium

```text
You are implementing WP C1 "Phase C contracts". Branch wp/c1-people-contracts.
Read fully: implementation_plan_v2.md §8.1, §5.4 "WP C1", §7.3 wave C-1; product_technical_plan.md §3.5 (010, 011),
§3.7, §4.7–4.10; domain/likelihood.py, domain/card.py, api/contacts.py, db/repo.py contacts methods.
Goal: migrations 010–011 (campaigns + contacts rebuild with the PPL-3 statuses, people tables), new literals,
access_from_contacts mapping, contracts and 501 stubs for every Phase C endpoint, old contact models and endpoints
removed, JobDetail.contacts as ContactSummary, connections task-handler stub, shared TS types, factories.
Edit only WP C1's Owns list. Do NOT touch domain/{contacts,contact_queue,triggers,sequences,linkedin_url}.py,
rules/networking.json, rules.py (C2); prompts/**, llm/schemas.py, domain/facts.py, worker/drafting.py (C3).
Contracts: TP §3.5 SQL exactly; TP §4.7–4.10 models and TS types exactly.
Commands: scripts/check.ps1 (web and extension must still build). Regenerate both snapshots.
Done when: WP C1 Acceptance passes on a COPY of the live DB.
```

#### C2 · `wp/c2-people-domain` · worktree `career-OS-wp-c2` · Sonnet 5.5 medium

```text
You are implementing WP C2 "People domain (pure)". Branch wp/c2-people-domain.
Read fully: implementation_plan_v2.md §8.1, §5.4 "WP C2"; product_technical_plan.md §4.8 (status machine, queue
rank), §4.10 (default sequence, triggers); career-ops lib/linkedin-url.mjs @35b7c53 (vendor/career-ops/lib/) and its
tests (run scripts/vendor_career_ops.py --commit 35b7c53 --tests to get vendor/career-ops-tests/).
Goal: contact state machine, queue ranking with decisions, trigger rules, sequence planning, LinkedIn URL
normalisation port, defaultSequence and limits in rules/networking.json.
Edit only WP C2's Owns list. Pure domain: no SQL, no I/O.
Instrumentation: rank() and fire() return Decision objects (kinds contact_queue_rank, trigger_fire); tests assert
their inputs, rule_ref and result_key.
Commands: scripts/check.ps1.
Done when: WP C2 Acceptance passes.
```

#### C3 · `wp/c3-drafting` · worktree `career-OS-wp-c3` · Sonnet 5.5 medium

```text
You are implementing WP C3 "Outreach drafting service and prompts". Branch wp/c3-drafting.
Read fully: implementation_plan_v2.md §8.1, §5.4 "WP C3"; product_technical_plan.md §4.9 (drafting rule), ADR-0029,
ADR-0030; career-ops modes/contacto.md, modes/_writing.md, voice-dna.template.md (vendor/career-ops/) — adapt the
rules only; Twin 06_Networking/Outreach_Message_Frames.md structure via tests/fixtures/twin.
Goal: domain/facts.pick_facts, the outreach_note prompt (version 1), OutreachDraft schema, worker/drafting.py with
code checks (facts used ⊂ supplied, numbers sourced, char limit) and one retry, fake fixture.
Edit only WP C3's Owns list. Expose check_draft(text, facts, limit) -> list[str] publicly (D5 reuses it).
Instrumentation: one traced call per attempt with prompt_id outreach_note, group outreach, the subject and one run_uid
for both attempts (tests).
Commands: scripts/check.ps1; uv run career-os-prompts lock for the new prompt.
Done when: WP C3 Acceptance passes.
```

#### C4 · `wp/c4-contacts-api` · worktree `career-OS-wp-c4` · Sonnet 5.5 medium

```text
You are implementing WP C4 "Contacts API". Branch wp/c4-contacts-api.
Read fully: implementation_plan_v2.md §8.1, §5.4 "WP C4"; product_technical_plan.md §4.7, §4.8.
Goal: contacts CRUD with LinkedIn URL dedupe, detail with timeline, status changes through the state machine, tags,
POST /contacts with Add to / Contact when (job, campaign, later × now, job opens, date, ready), the To contact queue,
and POST /jobs/check (code-only instant check).
Edit only WP C4's Owns list. Do NOT touch api/{steps,campaigns,triggers,suggestions}.py, worker/**, db/repo.py (C5);
api/{imports,reach}.py (C6).
Instrumentation: D:contact_queue_rank on GET /people/queue (deduped); F:outcome when status → replied; contact events
for every change (tests).
Commands: scripts/check.ps1.
Done when: WP C4 Acceptance passes.
```

#### C5 · `wp/c5-steps-campaigns` · worktree `career-OS-wp-c5` · Sonnet 5.5 medium

```text
You are implementing WP C5 "Steps, campaigns, triggers API and hooks". Branch wp/c5-steps-campaigns.
Read fully: implementation_plan_v2.md §8.1, §5.4 "WP C5"; product_technical_plan.md §4.8 (steps), §4.10.
Goal: draft (via worker.drafting, daily cap) / sent / skip / move steps, campaigns CRUD and members with sequence
conflicts, triggers, mark ready, firing on scans (worker/hooks.after_scan), on funded suggestions and on dates
(housekeeping), and reach_sent in the job summary. Expose api.steps.draft_step(src, step_id, instructions) (C6 uses it).
Edit only WP C5's Owns list. Do NOT touch api/{contacts,people,capture}.py (C4), api/{imports,reach}.py (C6).
Instrumentation: L via drafting; F:regenerated, F:accepted / F:edited on sent; D:followup_timing for the next step;
O:followup_timing on PATCH; D:trigger_fire on firing (tests for each).
Commands: scripts/check.ps1.
Done when: WP C5 Acceptance passes.
```

#### C6 · `wp/c6-imports-reach` · worktree `career-OS-wp-c6` · Sonnet 5.5 medium

```text
You are implementing WP C6 "Imports and Reach API". Branch wp/c6-imports-reach.
Read fully: implementation_plan_v2.md §8.1, §5.4 "WP C6"; product_technical_plan.md §4.8 (imports), §4.9, §4.20.2
(linkedin_join).
Goal: Connections.csv import via linkedin-join (only matches kept, idempotent), CSV preview/commit with column mapping,
profile-link import, GET /jobs/{id}/reach (first move, warm-first people, roles to find with LinkedIn search URLs),
adding people to a job, and drafting a job note via api.steps.draft_step (C5, merged before you).
Edit only WP C6's Owns list. Capture real linkedin-join output on the synthetic CSV as a fixture.
Instrumentation: E:bridge.linkedin_join, E:import.connections, E:import.csv (tests).
Commands: scripts/check.ps1 (after merge-prep: you merge after C5).
Done when: WP C6 Acceptance passes (Priya runs the real Connections.csv import herself).
```

#### C7 · `wp/c7-people-ui` · worktree `career-OS-wp-c7` · Sonnet 5.5 medium

```text
You are implementing WP C7 "People UI". Branch wp/c7-people-ui.
Read fully: implementation_plan_v2.md §8.1, §5.0.6, §5.4 "WP C7"; ui_ux_design.md §4.6, §7 (phone); the demo's People
screens; product_technical_plan.md §4.8.
Goal: People left column (To contact, campaigns, everyone, Connections import), the To contact table, the person page
(chips, primary action by state, tiles, draft box with Copy and I sent it, status menu, tags, timeline), Everyone.
Edit only WP C7's Owns list. Do NOT touch web/src/people/{CampaignsPage,CampaignPage}.tsx, people/campaign/**,
web/src/jobs/job/** (C8); extension/** (C9).
Tests: Vitest; Playwright people.spec.ts incl. the phone project for the person page.
Commands: scripts/check.ps1 -E2E.
Done when: WP C7 Acceptance passes.
```

#### C8 · `wp/c8-campaign-reach-ui` · worktree `career-OS-wp-c8` · Sonnet 5.5 medium

```text
You are implementing WP C8 "Campaign UI and Reach step UI". Branch wp/c8-campaign-reach-ui.
Read fully: implementation_plan_v2.md §8.1, §5.0.6, §5.4 "WP C8", §6.4 (c_people.py row); ui_ux_design.md §4.5 Reach,
§4.7; the demo's campaign and Reach screens; product_technical_plan.md §4.9, §4.10.
Goal: campaigns list and page (add people four ways incl. CSV mapper, members table with filters, sequence editor,
triggers and guardrails panels), the Reach step (people for this job, draft box, search LinkedIn, add a person), and
scripts/smoke/c_people.py.
Edit only WP C8's Owns list. Do NOT touch web/src/people/{PeoplePage,EveryonePage,PersonPage}.tsx (C7),
extension/** (C9).
Commands: scripts/check.ps1 -E2E -Smoke (last WP of Phase C).
Done when: WP C8 Acceptance passes and SMOKE GREEN.
```

#### C9 · `wp/c9-popup-v2` · worktree `career-OS-wp-c9` · Sonnet 5.5 medium

```text
You are implementing WP C9 "Extension popup v2". Branch wp/c9-popup-v2.
Read fully: implementation_plan_v2.md §8.1, §5.4 "WP C9"; ui_ux_design.md §4.11; the demo popup; product_technical_plan.md
§4.7, §4.21; career-ops lib/linkedin-url.mjs, fetch-jd.mjs and the Greenhouse/Lever/Ashby JD dispatch in
liveness-api.mjs (vendor/career-ops/).
Goal: popup with Job | Person tabs opening on the detected page, every job field editable with the instant check,
Person tab with Add to / Contact when / Why them, Add by hand, the visible-DOM-only LinkedIn profile reader, the
LinkedIn URL and fetch-JD ports, theme and fonts in the popup.
Edit only WP C9's Owns list (extension/**). Never read anything on LinkedIn beyond the visible page; no scrolling,
clicking or fetching from linkedin.com.
Tests: popup tests, linkedin-profile fixture test, ports' tests.
Commands: scripts/check.ps1.
Done when: WP C9 Acceptance passes (Priya loads the unpacked extension to check the two pages).
```

### 8.8 Branch prompts: Phase D

#### D1 · `wp/d1-today-contracts` · worktree `career-OS-wp-d1` · Sonnet 5.5 medium

```text
You are implementing WP D1 "Phase D contracts". Branch wp/d1-today-contracts.
Read fully: implementation_plan_v2.md §8.1, §5.5 "WP D1", §7.3 wave D-1; product_technical_plan.md §3.5 (012 and the
interview tables, PL-D14), §3.7, §4.11, §4.12.
Goal: migration 012, literals, contracts and 501 stubs for Today, follow-ups, replies and to-dos, FollowupsRepo
(implemented), shared TS types, factories, and the PasteReplyHost placeholder.
Edit only WP D1's Owns list. Do NOT touch domain/replies/** (D2), domain/{followups,today}.py, rules/today.json,
rules.py (D3).
Commands: scripts/check.ps1; regenerate both snapshots.
Done when: WP D1 Acceptance passes.
```

#### D2 · `wp/d2-reply-ports` · worktree `career-OS-wp-d2` · Sonnet 5.5 medium

```text
You are implementing WP D2 "Reply domain ports". Branch wp/d2-reply-ports.
Read fully: implementation_plan_v2.md §8.1, §5.5 "WP D2"; product_technical_plan.md §4.12; career-ops @35b7c53
reply-matcher.mjs, invite-match.mjs, ics-interview.mjs, contact-extract.mjs, paste-reply.mjs, modes/reply-watch.md and
their tests (vendor/career-ops-tests/ via scripts/vendor_career_ops.py --commit 35b7c53 --tests).
Goal: pure Python ports for parsing pasted emails, matching to open jobs, classifying (seven classes, deciding phrase),
parsing ICS and extracting the sender's contact, each returning Decisions where TP says so.
Edit only WP D2's Owns list. Pure: no SQL, no network. Keep career-ops phrase tables and rule order verbatim.
Tests: ported cases (≥ 90%; list skips) + the five demo sample emails.
Commands: scripts/check.ps1.
Done when: WP D2 Acceptance passes.
```

#### D3 · `wp/d3-today-domain` · worktree `career-OS-wp-d3` · Sonnet 5.5 medium

```text
You are implementing WP D3 "Follow-up and Today domain". Branch wp/d3-today-domain.
Read fully: implementation_plan_v2.md §8.1, §5.5 "WP D3"; product_technical_plan.md §4.11, §4.12; career-ops
followup-cadence.mjs and followup-seed.mjs (rules only).
Goal: follow-up seeding and stop rules, Today candidate ranking with decisions, week start and targets, the
TodayRules model and rules/today.json.
Edit only WP D3's Owns list. Pure domain plus rules files.
Commands: scripts/check.ps1.
Done when: WP D3 Acceptance passes.
```

#### D4 · `wp/d4-today-api` · worktree `career-OS-wp-d4` · Sonnet 5.5 medium

```text
You are implementing WP D4 "Today API". Branch wp/d4-today-api.
Read fully: implementation_plan_v2.md §8.1, §5.5 "WP D4"; product_technical_plan.md §4.11; ui_ux_design.md §4.1.
Goal: TodayRepo candidate queries for all ten tags, GET /today (ranked items, minutes, targets, day number, next scan),
opened overrides, prep logs, to-do done.
Edit only WP D4's Owns list. Do NOT touch api/{followups,jobs}.py, db/repo.py (D5), api/replies.py (D6).
Instrumentation: D:today_rank per item (deduped); O:today_rank on opened when rank > 1 (tests).
Commands: scripts/check.ps1.
Done when: WP D4 Acceptance passes.
```

#### D5 · `wp/d5-followups` · worktree `career-OS-wp-d5` · Sonnet 5.5 medium

```text
You are implementing WP D5 "Follow-ups API and seeding". Branch wp/d5-followups.
Read fully: implementation_plan_v2.md §8.1, §5.5 "WP D5"; product_technical_plan.md §4.12; career-ops modes/followup.md
and modes/email.md (adapt rules); Twin 06_Networking/Application_Follow_Up_Email_Guide.md structure (test fixture).
Goal: seed two follow-ups on Applied and stop them on screen/interview/offer/rejected/close; draft (followup_email
prompt, ≤ 150 words, C3's check_draft), sent, stop, move date; followup_closed in the job summary. Expose
api.followups.seed_for_job(src, job_id) (D6 and E6 use it).
Edit only WP D5's Owns list. Do NOT touch api/today.py (D4), api/replies.py, db/repos/{replies,interviews}.py (D6).
Instrumentation: D:followup_timing on seed; L followup_email; F:regenerated, F:accepted/edited; O:followup_timing on
stop and move (tests).
Commands: scripts/check.ps1; lock the new prompt.
Done when: WP D5 Acceptance passes.
```

#### D6 · `wp/d6-replies-api` · worktree `career-OS-wp-d6` · Sonnet 5.5 medium

```text
You are implementing WP D6 "Replies API". Branch wp/d6-replies-api.
Read fully: implementation_plan_v2.md §8.1, §5.5 "WP D6"; product_technical_plan.md §4.12; ui_ux_design.md §4.11a.
Goal: classify (duplicate-safe), suggested changes per class, confirm applying chosen changes in one transaction (move,
stop follow-ups, create interview process + round 1 from the ICS, to-do with deadline, mark applied with
seed_for_job, save the sender as a recruiter contact), discard.
Edit only WP D6's Owns list. Do NOT touch api/{followups,jobs,today}.py, db/repo.py.
Instrumentation: D:reply_match and D:reply_class on classify; O:reply_match / O:reply_class on confirm when you differ;
F:outcome; contact event reply_saved (tests).
Commands: scripts/check.ps1 (after merge-prep: you merge after D5).
Done when: WP D6 Acceptance passes.
```

#### D7 · `wp/d7-today-ui` · worktree `career-OS-wp-d7` · Sonnet 5.5 medium

```text
You are implementing WP D7 "Today UI". Branch wp/d7-today-ui.
Read fully: implementation_plan_v2.md §8.1, §5.0.6, §5.5 "WP D7"; ui_ux_design.md §4.1 and §3 (queue row, tags);
the demo's Today screen.
Goal: Today page with Day N, "N things, about M minutes", Paste a reply link, targets row with Log prep, insight banner,
ranked queue rows with opened tracking and to-do Done, footnote, empty/loading states; mounts PasteReplyHost.
Edit only WP D7's Owns list. Do NOT touch web/src/today/PasteReplyHost.tsx, web/src/replies/**,
web/src/jobs/job/FollowupStep.tsx (D8).
Commands: scripts/check.ps1 -E2E.
Done when: WP D7 Acceptance passes.
```

#### D8 · `wp/d8-replies-ui` · worktree `career-OS-wp-d8` · Sonnet 5.5 medium

```text
You are implementing WP D8 "Paste a reply UI and Follow up step UI". Branch wp/d8-replies-ui.
Read fully: implementation_plan_v2.md §8.1, §5.0.6, §5.5 "WP D8", §6.4 (d_today.py row); ui_ux_design.md §4.11a,
§4.5 Follow up; the demo's paste-reply flow with its sample emails.
Goal: PasteReplyHost with the dialog (classify, matched/classified tiles, job picker, suggested-changes checklist,
contact capture, confirm and land), the Follow up step (cards with draft, Copy, I sent it, move date, stop), and
scripts/smoke/d_today.py.
Edit only WP D8's Owns list. Do NOT touch web/src/today/** other than PasteReplyHost.tsx (D7).
Commands: scripts/check.ps1 -E2E -Smoke (last WP of Phase D).
Done when: WP D8 Acceptance passes and SMOKE GREEN.
```

### 8.9 Branch prompts: Phase E

#### E1 · `wp/e1-tier-contracts` · worktree `career-OS-wp-e1` · Sonnet 5.5 medium

```text
You are implementing WP E1 "Phase E contracts". Branch wp/e1-tier-contracts.
Read fully: implementation_plan_v2.md §8.1, §5.6 "WP E1", §7.3 wave E-1; product_technical_plan.md §3.5 (013), §3.6
tier keys, §3.7 (awaiting_tier, PL-D15), §4.13–4.15.
Goal: migration 013, literals incl. awaiting_tier, contracts and 501 stubs for decide/answers/cover/apply, the optional
contact/yearsOfExperience/highestDegree profile settings (old settings.json must still load), tier.* settings,
shared TS types, factories.
Edit only WP E1's Owns list. Do NOT touch extension/src/content/apply/** (E2), domain/{tier,answers,star}.py,
twin_paths.py (E3).
Commands: scripts/check.ps1; regenerate both snapshots.
Done when: WP E1 Acceptance passes.
```

#### E2 · `wp/e2-apply-ports` · worktree `career-OS-wp-e2` · Sonnet 5.5 medium

```text
You are implementing WP E2 "Apply library ports (TypeScript, pure)". Branch wp/e2-apply-ports.
Read fully: implementation_plan_v2.md §8.1, §5.6 "WP E2"; career-ops @35b7c53 prepare-application.mjs,
web/src/lib/apply/{option-match,submit-guard,resume-label,upload-name,url-guard}.mjs, web/src/lib/apply/{greenhouse,
diagnose}.ts, docs/APPLY_AUTOFILL.md and their tests (vendor/career-ops and vendor/career-ops-tests).
Goal: TypeScript ports in extension/src/content/apply/lib/ with the same function names and edge cases, and their
tests, with the five "rules that must hold" in WP E2 each proven by a test.
Edit only WP E2's Owns list. Pure functions plus DOM helpers; no network; never call click() or submit().
Commands: scripts/check.ps1.
Done when: WP E2 Acceptance passes (≥ 90% of applicable cases; list skips).
```

#### E3 · `wp/e3-tier-domain` · worktree `career-OS-wp-e3` · Sonnet 5.5 medium

```text
You are implementing WP E3 "Tier, base resume and answer-bank domain". Branch wp/e3-tier-domain.
Read fully: implementation_plan_v2.md §8.1, §5.6 "WP E3"; product_technical_plan.md §4.13, §4.14; career-ops
match-star.mjs (scoring rule only).
Goal: suggest_tier with reason sentences and Decision, question normalisation and exact bank match, STAR matching port,
the answer truth check, and twin_paths.list_general_resumes.
Edit only WP E3's Owns list. Pure functions (list_general_resumes only lists files).
Commands: scripts/check.ps1.
Done when: WP E3 Acceptance passes.
```

#### E4 · `wp/e4-decide-api` · worktree `career-OS-wp-e4` · Sonnet 5.5 medium

```text
You are implementing WP E4 "Decide API". Branch wp/e4-decide-api.
Read fully: implementation_plan_v2.md §8.1, §5.6 "WP E4"; product_technical_plan.md §4.13, PL-D15; worker/screen.py.
Goal: screening routes passing jobs to awaiting_tier; tier suggestion (with base resumes and tailor estimate); choosing
Tier A (build) or Tier B (base resume attached, $0, to_apply); skip with reason; base-resume download.
Edit only WP E4's Owns list. Do NOT touch api/{answers,cover}.py, prompts/**, llm/schemas.py (E5); api/apply.py,
extension/** (E6).
Instrumentation: D:tier_suggest; O:tier_suggest on tier/skip; O:routing on skip (tests).
Commands: scripts/check.ps1; update existing screening tests from awaiting_generation to awaiting_tier.
Done when: WP E4 Acceptance passes.
```

#### E5 · `wp/e5-answers` · worktree `career-OS-wp-e5` · Sonnet 5.5 medium

```text
You are implementing WP E5 "Answers and cover letter backend". Branch wp/e5-answers.
Read fully: implementation_plan_v2.md §8.1, §5.6 "WP E5"; product_technical_plan.md §4.14, PL-D13; career-ops
modes/apply.md and modes/cover.md (adapt rules only).
Goal: job questions CRUD, drafts with bank reuse at $0, Ask for a change with the contest hint, approve → bank upsert →
Twin 10_twin_app/Answer_Bank.md re-rendered via twin_write, cover letter ≤ 250 words with the same truth rule.
Edit only WP E5's Owns list. Do NOT touch api/decide.py, worker/screen.py, db/repo.py (E4); api/apply.py,
extension/** (E6).
Instrumentation: L answer / cover_letter; F:change_requested, F:accepted/edited, F:regenerated; E:twin.write (tests).
Commands: scripts/check.ps1; lock the two new prompts.
Done when: WP E5 Acceptance passes on the Twin fixture copy.
```

#### E6 · `wp/e6-apply-backend` · worktree `career-OS-wp-e6` · Sonnet 5.5 medium

```text
You are implementing WP E6 "Apply backend and extension apply content script". Branch wp/e6-apply-backend.
Read fully: implementation_plan_v2.md §8.1, §5.6 "WP E6"; product_technical_plan.md §4.15, §4.21; docs/APPLY_AUTOFILL.md
in vendor/career-ops; E2's libs.
Goal: apply profile endpoint, fill records and progress, I submitted it (applied + follow-ups via seed_for_job), the
on-demand apply content script (diagnose → knock-outs → fill → resume upload → flag needs-you fields → done) that never
submits, background injection and progress relay, the apply.js bundle.
Edit only WP E6's Owns list. Do NOT touch extension/src/popup/** (E8 next wave), extension/src/content/apply/lib/** (E2).
Instrumentation: E:api.apply_fill_* events; F:outcome applied (tests); a jsdom test that asserts no submit control is
clicked, no submit event is dispatched, and demographics stay needs_you.
Commands: scripts/check.ps1.
Done when: WP E6 Acceptance passes (Priya does the real form check without submitting).
```

#### E7 · `wp/e7-decide-prepare-ui` · worktree `career-OS-wp-e7` · Sonnet 5.5 medium

```text
You are implementing WP E7 "Decide and Prepare UI additions". Branch wp/e7-decide-prepare-ui.
Read fully: implementation_plan_v2.md §8.1, §5.0.6, §5.6 "WP E7"; ui_ux_design.md §4.5 Decide and Prepare (Tier B
panel, cover letter, application questions), §4.12 Targets and caps; the demo's Decide and Prepare screens.
Goal: the suggestion panel with base-resume select and three buttons, the Tier B panel, Questions with Ask for a change,
the cover-letter panel, and Settings › Tier rule panel.
Edit only WP E7's Owns list. Do NOT touch web/src/jobs/job/{ApplyStep.tsx,apply/**}, extension/** (E8).
Commands: scripts/check.ps1 -E2E.
Done when: WP E7 Acceptance passes.
```

#### E8 · `wp/e8-apply-ui` · worktree `career-OS-wp-e8` · Sonnet 5.5 medium

```text
You are implementing WP E8 "Apply step UI and popup Fill this application". Branch wp/e8-apply-ui.
Read fully: implementation_plan_v2.md §8.1, §5.0.6, §5.6 "WP E8", §6.4 (e_tier.py row); ui_ux_design.md §4.5 Apply,
UX-D16.
Goal: the Apply step mirroring the latest fill (chip "Stops before Submit", knock-out line, field grid, final sentence,
I submitted it), the popup's Fill this application button for saved jobs, and scripts/smoke/e_tier.py.
Edit only WP E8's Owns list. Do NOT touch web/src/jobs/job/{DecideStep,PrepareStep}.tsx, decide/**, prepare/** (E7).
Commands: scripts/check.ps1 -E2E -Smoke (last WP of Phase E).
Done when: WP E8 Acceptance passes and SMOKE GREEN.
```

### 8.10 Branch prompts: Phase F

#### F1 · `wp/f1-insights-contracts` · worktree `career-OS-wp-f1` · Sonnet 5.5 medium

```text
You are implementing WP F1 "Phase F contracts". Branch wp/f1-insights-contracts.
Read fully: implementation_plan_v2.md §8.1, §5.7 "WP F1"; product_technical_plan.md §3.5 (014), §4.16–4.19, ADR-0035.
Goal: migration 014, contracts and stubs for interviews, insights, memory and dev (dev stubs return 403 dev_disabled when
off), shared TS types, factories, eval/ in .gitignore.
Edit only WP F1's Owns list. Do NOT touch domain/insights/** (F2).
Commands: scripts/check.ps1; regenerate both snapshots.
Done when: WP F1 Acceptance passes.
```

#### F2 · `wp/f2-insights-domain` · worktree `career-OS-wp-f2` · Sonnet 5.5 medium

```text
You are implementing WP F2 "Insights domain ports". Branch wp/f2-insights-domain.
Read fully: implementation_plan_v2.md §8.1, §5.7 "WP F2"; product_technical_plan.md §4.17; career-ops funnel-stages.mjs,
stats.mjs, calibrate.mjs, analyze-patterns.mjs, skip-blockers.mjs, upskill.mjs, weekly-digest.mjs,
rejection-latency.mjs and their tests (rules only, selectively).
Goal: cumulative funnel, rate rows with the minimum group size, days-to-apply buckets, advisory calibration, patterns
(skip blockers, no-screen commonalities), the funnel reading sentence and the Today insight sentence.
Edit only WP F2's Owns list. Pure functions.
Commands: scripts/check.ps1.
Done when: WP F2 Acceptance passes.
```

#### F3 · `wp/f3-interviews-api` · worktree `career-OS-wp-f3` · Sonnet 5.5 medium

```text
You are implementing WP F3 "Interviews API". Branch wp/f3-interviews-api.
Read fully: implementation_plan_v2.md §8.1, §5.7 "WP F3"; product_technical_plan.md §4.16, PL-D13; ui_ux_design.md §4.8.
Goal: processes and rounds CRUD, record a round (next-step parsing adds rounds, stage moves job to offer/rejected),
patterns across interviews, and Twin 10_twin_app/Interview_Records.md re-rendered via twin_write.
Edit only WP F3's Owns list. Do NOT touch api/{insights,memory,today}.py (F4), api/dev.py (F5).
Instrumentation: F:outcome on stage/outcome changes; E:twin.write (tests).
Commands: scripts/check.ps1.
Done when: WP F3 Acceptance passes on the Twin fixture copy.
```

#### F4 · `wp/f4-insights-memory-api` · worktree `career-OS-wp-f4` · Sonnet 5.5 medium

```text
You are implementing WP F4 "Insights API and Memory API". Branch wp/f4-insights-memory-api.
Read fully: implementation_plan_v2.md §8.1, §5.7 "WP F4"; product_technical_plan.md §4.17, §4.18, ADR-0022.
Goal: GET /insights (all panels, imports excluded, min group size), the Today insight sentence, Memory sync with drift,
grouped files, allowlisted read, edit via twin_write with stale protection, history from twin_changes + git log,
recent changes, drift review proposal.
Edit only WP F4's Owns list. Do NOT touch api/interviews.py, twin_render.py (F3), api/dev.py (F5).
Instrumentation: E:twin.write on edits (test).
Commands: scripts/check.ps1.
Done when: WP F4 Acceptance passes on fixtures.
```

#### F5 · `wp/f5-dev-api` · worktree `career-OS-wp-f5` · Sonnet 5.5 medium

```text
You are implementing WP F5 "Developer API, export, golden cases, eval replay". Branch wp/f5-dev-api.
Read fully: implementation_plan_v2.md §8.1, §5.7 "WP F5"; product_technical_plan.md §4.19, ADR-0035.
Goal: dev calls list/detail with "what you did", prompt-version comparison, overrides with code-generated hints, errors,
JSONL/CSV export, mark golden (eval/cases + eval_cases row), and scripts/eval_replay.py (estimate, confirm, cap guard,
replay through Llm, metric deltas).
Edit only WP F5's Owns list. Everything 403 dev_disabled when dev.enabled is not "true".
Tests: as listed; the replay test uses the fake provider and --yes.
Commands: scripts/check.ps1.
Done when: WP F5 Acceptance passes (the estimate prompt is shown; do not spend real money).
```

#### F6 · `wp/f6-interviews-ui` · worktree `career-OS-wp-f6` · Sonnet 5.5 medium

```text
You are implementing WP F6 "Interviews UI". Branch wp/f6-interviews-ui.
Read fully: implementation_plan_v2.md §8.1, §5.0.6, §5.7 "WP F6"; ui_ux_design.md §4.8 (no generic prep); the demo's
Interviews screen.
Goal: active process panels with stage bar, add-round form, round cards with inline delete confirm, record form and
recorded tiles, offer outcome, past processes and patterns panels, empty state.
Edit only WP F6's Owns list (web/src/interviews/**, its e2e and seed).
Commands: scripts/check.ps1 -E2E.
Done when: WP F6 Acceptance passes.
```

#### F7 · `wp/f7-insights-ui` · worktree `career-OS-wp-f7` · Sonnet 5.5 medium

```text
You are implementing WP F7 "Insights UI and Today insight". Branch wp/f7-insights-ui.
Read fully: implementation_plan_v2.md §8.1, §5.0.6, §5.7 "WP F7"; ui_ux_design.md §4.9; the demo's Insights screen.
Goal: the eight Insights panels with CSS bars, "not enough data yet (n/20)", date range, and the Today insight banner.
Edit only WP F7's Owns list. No chart library.
Commands: scripts/check.ps1 -E2E.
Done when: WP F7 Acceptance passes.
```

#### F8 · `wp/f8-memory-ui` · worktree `career-OS-wp-f8` · Sonnet 5.5 medium

```text
You are implementing WP F8 "Memory UI". Branch wp/f8-memory-ui.
Read fully: implementation_plan_v2.md §8.1, §5.0.6, §5.7 "WP F8"; ui_ux_design.md §4.10; the demo's Memory screen.
Goal: sync bar with drift review, grouped file tree, file view with added-by-you highlights, editor with stale handling,
history, recent changes, deep links /app/memory/<path>.
Edit only WP F8's Owns list.
Commands: scripts/check.ps1 -E2E.
Done when: WP F8 Acceptance passes (against the fake service; Priya checks her real Twin afterwards).
```

#### F9 · `wp/f9-developer-ui` · worktree `career-OS-wp-f9` · Sonnet 5.5 medium

```text
You are implementing WP F9 "Developer UI". Branch wp/f9-developer-ui.
Read fully: implementation_plan_v2.md §8.1, §5.0.6, §5.7 "WP F9", §6.4 (f_obs.py row); ui_ux_design.md §4.12
Developer: runs and tuning; the demo's developer panel.
Goal: the developer page (off state with toggle; calls table with filters and load more; call detail drawer with mark
golden; prompt versions side by side; overrides with hints; errors; export; replay panel with the CLI command) and
scripts/smoke/f_obs.py.
Edit only WP F9's Owns list.
Commands: scripts/check.ps1 -E2E -Smoke (last WP of the build).
Done when: WP F9 Acceptance passes and SMOKE GREEN.
```

---

## 9. Runbook

### 9.1 Setup, once

```powershell
cd C:\Users\bpriy\PROJECT\career-OS
git checkout main
git merge --ff-only origin/main                      # main was 4 commits behind (Phase 5 merge)
git add docs/product_brief_v2.md docs/design docs/plans/roadmap-v2.md docs/plans/implementation_planning_prompt.md docs/plans/product_technical_plan.md docs/plans/implementation_plan_v2.md
git commit -m "docs: add v2 brief, UI spec, demo and implementation plans"
git tag wave-0
git push origin main --tags
```

`_to_delete/` stays untracked (or delete it). Install Playwright's browser once after wave A-1: `cd web; npx playwright install chromium`.

### 9.2 Every wave

1. **Create worktrees** (one per branch in the wave, from the main folder):

```powershell
git worktree add ..\career-OS-wp-<id> -b wp/<id>-<slug> main
cd ..\career-OS-wp-<id>; git config core.hooksPath .githooks
```

2. **Run in parallel:** start one Sonnet 5.5 session (effort medium) per worktree and paste that branch's prompt from §8.5–§8.10.
3. **When to merge:** the session's final report has no STOP line, `scripts/check.ps1` (with the WP's flags) is green in that worktree, and you did the WP's acceptance checks that need you.
4. **Merge in the order of §7.2.** Before the second and third merge, give that branch's session the merge-prep prompt (§8.3). Then, from the main folder:

```powershell
git checkout main
git merge --no-ff wp/<id>-<slug> -m "Merge wp/<id>-<slug> (WP <ID>)"
scripts\check.ps1 -E2E -Smoke                         # -Smoke once scripts/smoke has a check module
```

   Conflict: the branch that owns the file wins (§7.1 rule 4); generated files: take main's and regenerate; anything else: `git merge --abort` and run a fix-up prompt (§8.4).
5. **After the last merge:** start the real service (`cd service; uv run career-os`), open `http://127.0.0.1:4317/app/today`, give Opus the wave review prompt (§8.2). On GREEN or YELLOW: `git tag wave-<WAVE>; git push origin main --tags`. On RED: `git revert -m 1 <merge>` and run the fix-ups.
6. **Clean up:** `git worktree remove ..\career-OS-wp-<id>` and `git branch -d wp/<id>-<slug>` for each merged branch.

### 9.3 Wave order

See §7.2 for branches, merge order, regeneration duties and what you can use after each wave. Live checks: §6.5.





