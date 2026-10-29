# Implementation Plan — career-OS Job Application Tracker

> Status: **PROPOSED v1** · Written 2026-10-28 · Implements `docs/product_brief.md` (FR-1 … FR-20, §6–§14)
> Process reference: `docs/reference/resume-build-process.md` (Appendix A of the brief, verbatim)
>
> This document is the build contract. Every phase lists the files to create, the code they contain (literal where the behaviour must be exact), and how to verify it. Where this plan makes a choice the brief left open, it is listed in §2 "Decisions taken by this plan" and must be confirmed before Phase 1 starts. Change a decision by editing §2 and writing an ADR in `docs/architecture/adr/`.

---

## Table of contents

1. Summary
2. Decisions taken by this plan (confirm before building)
3. Architecture
4. Repository layout
5. Personal data: the `profile/` folder and the one-time Twin import
6. Committed rules: `rules/*.json`
7. Shared domain package (`shared/`)
8. Database schema
9. Local service (`service/`)
10. LLM pipeline
11. LaTeX compile and page-fit loop
12. Browser extension (`extension/`)
13. Testing
14. Phases, tasks and acceptance
15. Risks and mitigations
16. Appendix: prompt templates

---

## 1. Summary

Three packages in one pnpm workspace:

| Package | Runs where | Job |
|---|---|---|
| `extension/` | Chrome (Manifest V3) | Capture a job from the page, show the board, detail view, resume editor, funnel report |
| `service/` | Local Node process on `127.0.0.1:4317` | Store data (SQLite), run screening and generation (Claude API), run `pdflatex`, read `profile/`, hold the API key |
| `shared/` | Imported by both | Types, zod schemas, and every deterministic rule: lane classification, gate pre-checks, fit/likelihood arithmetic, routing, stage transitions, rejection-outcome derivation, slug, PAGE METRICS parsing |

The extension never holds the API key and never reads files. The service never runs in the cloud. Nothing is auto-submitted.

---

## 2. Decisions taken by this plan (confirm before building)

These close the brief's open questions (§12, §C.4) with a default. Each becomes ADR `NNNN` when accepted.

| # | Question (brief) | Decision in this plan | ADR |
|---|---|---|---|
| D1 | Stack | TypeScript everywhere. Node 22 LTS. pnpm workspaces. Service: Fastify + better-sqlite3 + zod. Extension: Vite + React, Manifest V3. Tests: Vitest. | 0001 |
| D2 | Where the rules live (§8, C.4 Q11–12) | **Twin is no longer read at run time.** Personal files are copied once into the gitignored `profile/`. Non-personal, machine-readable rules (lane weights, gate keywords, score formulas, thresholds) are committed in `rules/*.json`. Prose rules the model must read (rubric, standards, archetype, template) live in `profile/rules/` because they contain personal facts. | 0002 |
| D3 | Where artifacts live (Q5) | `data/applications/{stem}/` inside the repo, gitignored. Same four-file layout as Twin's `03_Applications/`. | 0003 |
| D4 | LLM billing (Q6) | Anthropic API key (pay per use) in `.env`. | 0004 |
| D5 | Models | Screening: `claude-haiku-5-5` at effort `low` (brief §7.3 "small/cheap model"). Kit, resume, fit loop, scoring, truthfulness audit: `claude-opus-5-5` at effort `high`. Both are settings. | 0004 |
| D6 | Browser (Q9) | Chrome only for v1. | 0005 |
| D7 | Capture sites (Q8) | LinkedIn job view, Greenhouse, Lever, Ashby. Workday and anything else via a generic JSON-LD `JobPosting` extractor, then manual fill. | 0005 |
| D8 | Resume editing UX (Q7) | v1 edits the LaTeX source in a plain code textarea with a "Recompile" button. Structured bullet editing is "Later". | 0006 |
| D9 | Offer / Accepted / Withdrew (Q1) | No new column. A card in Applied, Screening or Interview can be **Closed** with outcome `accepted`, `withdrew` or `closed_business_needs`. A Closed card leaves the board's active columns and shows in an "Archive" drawer and in the funnel. Rejected stays a column (brief §6.1). | 0007 |
| D10 | Google Sheet (Q3) | Not touched. No import in v1. | — |
| D11 | JobRadar (Q4) | Out of scope. `source` enum reserves `jobradar`. | — |
| D12 | Duplicate roles at one company (Q10) | Warn only when URL matches, or company + title + location match after normalisation (FR-5). Similar titles at the same company are allowed and shown as "Also at {company}: N cards" on the card. | — |

---

## 3. Architecture

```
 ┌──────────────── Chrome ────────────────┐            ┌──────────── Local machine ────────────┐
 │                                         │            │                                       │
 │  content script (per site)              │            │  service (Node 22, 127.0.0.1:4317)    │
 │   └─ extracts JobDraft from the DOM ────┼─ message ─▶│   ├─ HTTP API (Fastify)               │
 │                                         │            │   ├─ SQLite  data/career-os.sqlite    │
 │  background service worker              │  fetch +   │   ├─ worker loop (screen → generate)  │
 │   └─ forwards to the service ───────────┼─ bearer ──▶│   ├─ Claude API (Haiku / Opus)        │
 │                                         │   token    │   ├─ pdflatex runner                  │
 │  popup (save job)                       │            │   └─ reads profile/ and rules/        │
 │  board.html (board, detail, editor,     │◀── JSON ───┤                                       │
 │             funnel, settings)           │            │  data/applications/{stem}/  (4 files) │
 └─────────────────────────────────────────┘            └───────────────────────────────────────┘
```

Principles enforced in code:

- **Deterministic first.** Everything in `shared/` is pure and unit-tested. The model is only asked for judgement (gate reading, evidence labels, bullet rewriting, rubric scoring). Arithmetic on its answers is done by `shared/`.
- **Every model claim is verified.** Quoted proving bullets are matched verbatim against the files the run actually loaded (§10.6). A failed match downgrades the label or fails Stage 0.
- **Never lose a job.** Every pipeline step writes its status before it starts and its result or error after. A crashed service resumes from the stored status (§9.5).
- **Local only.** The service binds `127.0.0.1`, requires a bearer token, and has no telemetry.

---

## 4. Repository layout

```
career-OS/
├── LICENSE
├── README.md
├── package.json                 # workspace root (scripts only)
├── pnpm-workspace.yaml
├── tsconfig.base.json
├── .gitignore
├── .editorconfig
├── .env.example
├── docs/
│   ├── product_brief.md
│   ├── reference/resume-build-process.md
│   ├── architecture/adr/        # 0000-template.md + ADRs 0001…0007 from §2
│   └── plans/implementation.md  # this file
├── rules/                       # committed, non-personal, machine-readable
│   ├── lanes.json
│   ├── gates.json
│   ├── scoring.json
│   ├── pricing.json
│   └── README.md
├── profile/                     # GITIGNORED except README.md — personal ground truth
│   ├── README.md
│   ├── IMPORT_MANIFEST.json     # written by the import script
│   ├── settings.json            # personal thresholds and labels
│   ├── ground_truth/
│   │   ├── Master_Resume.md
│   │   ├── role_variants/Role_1_Agentic_AI_Engineer.md … Role_7_Data_Engineer.md
│   │   └── gold_resumes/…       # README + record.md files (+ whatever the folder holds)
│   └── rules/
│       ├── candidate_archetype.md
│       ├── Resume_Standards.md
│       ├── Resume_Scoring_Rubric.md
│       └── Resume_Template.tex
├── data/                        # GITIGNORED — sqlite db + per-job artifacts
├── scripts/
│   └── import-twin.mjs          # one-time copy Twin → profile/
├── shared/
│   ├── package.json
│   ├── tsconfig.json
│   └── src/ …                   # §7
├── service/
│   ├── package.json
│   ├── tsconfig.json
│   └── src/ …                   # §9–§11
└── extension/
    ├── package.json
    ├── tsconfig.json
    ├── vite.config.ts
    ├── public/manifest.json
    └── src/ …                   # §12
```

### 4.1 Root files (literal)

`package.json`

```json
{
  "name": "career-os",
  "private": true,
  "type": "module",
  "packageManager": "pnpm@9.15.9",
  "engines": { "node": ">=22.0.0" },
  "scripts": {
    "build": "pnpm -r build",
    "test": "pnpm -r test",
    "typecheck": "pnpm -r typecheck",
    "dev:service": "pnpm --filter @career-os/service dev",
    "dev:extension": "pnpm --filter @career-os/extension dev",
    "import:twin": "node scripts/import-twin.mjs",
    "check:profile": "pnpm --filter @career-os/service check-profile"
  }
}
```

`pnpm-workspace.yaml`

```yaml
packages:
  - shared
  - service
  - extension
```

`tsconfig.base.json`

```json
{
  "compilerOptions": {
    "target": "ES2022",
    "module": "ESNext",
    "moduleResolution": "Bundler",
    "strict": true,
    "noUncheckedIndexedAccess": true,
    "exactOptionalPropertyTypes": true,
    "esModuleInterop": true,
    "skipLibCheck": true,
    "resolveJsonModule": true,
    "isolatedModules": true,
    "declaration": true,
    "sourceMap": true
  }
}
```

`.gitignore`

```gitignore
# OS / editor
.DS_Store
Thumbs.db
.vscode/
.idea/

# secrets
.env
.env.*
!.env.example
.claude/settings.local.json

# personal ground truth — never commit
profile/*
!profile/README.md

# runtime data, databases, generated resumes
data/
*.sqlite
*.sqlite-*
*.db
output/
artifacts/
*.pdf

# LaTeX build junk
*.aux
*.log
*.out
*.fls
*.fdb_latexmk
*.synctex.gz

# node / build
node_modules/
dist/
build/
coverage/
.venv/
```

`.editorconfig`

```ini
root = true

[*]
charset = utf-8
end_of_line = lf
insert_final_newline = true
indent_style = space
indent_size = 2
trim_trailing_whitespace = true

[*.md]
trim_trailing_whitespace = false
```

`.env.example`

```dotenv
# Anthropic API key (pay per use). Never commit the real value.
ANTHROPIC_API_KEY=
# Absolute path to the Twin folder. Used ONLY by `pnpm import:twin`, never at run time.
TWIN_ROOT=
# Full path to pdflatex.exe (TinyTeX or MiKTeX). Leave empty if it is on PATH.
LATEX_BIN=
# Port for the local service (bound to 127.0.0.1 only).
SERVICE_PORT=4317
# Bearer token shared with the extension. `pnpm dev:service` generates one into data/token.txt if empty.
SERVICE_TOKEN=
```

Thresholds, models and spend cap are **not** env vars. They live in the `settings` table (§8) so the board's Settings page can change them (brief §7.8). Defaults come from `rules/scoring.json`.

### 4.2 Install commands

Run once, in this order. The lockfile pins exact versions; do not hand-edit versions.

```bash
pnpm --filter @career-os/shared add zod
pnpm --filter @career-os/shared add -D typescript vitest
pnpm --filter @career-os/service add fastify @fastify/cors better-sqlite3 @anthropic-ai/sdk zod dotenv
pnpm --filter @career-os/service add -D typescript vitest tsx @types/better-sqlite3 @types/node
pnpm --filter @career-os/extension add react react-dom
pnpm --filter @career-os/extension add -D typescript vite @vitejs/plugin-react @types/react @types/react-dom @types/chrome vitest jsdom
```

Rule: before adding any other dependency, write an ADR (brief: "add dependencies without an ADR" is forbidden). Keep the `zod` major identical in `shared` and `service`, and use the major that `@anthropic-ai/sdk/helpers/zod` supports (check the SDK's `peerDependencies` after install).

### 4.3 Prerequisites (verified 2026-10-28 on this machine)

| Tool | Status | Action |
|---|---|---|
| Node | v22.17.0 | OK |
| pnpm | 9.15.9 | OK |
| `pdflatex` | **not found** on PATH, not in `%APPDATA%\TinyTeX` | Install TinyTeX (user action), then set `LATEX_BIN`. Verify with §11.6 before Phase 3. |
| Chrome | assumed | Load the unpacked extension from `extension/dist/` |
| Anthropic API key | not set | Create one, put it in `.env` |

---

## 5. Personal data: the `profile/` folder and the one-time Twin import

### 5.1 Rules

- `profile/` is gitignored except `profile/README.md`. Nothing in it is ever copied into code, tests, fixtures, logs, commits or screenshots.
- The service reads `profile/` at run time. Editing a file there changes behaviour on the next run (brief §8 consequence, now pointing at `profile/` instead of Twin).
- Twin is read **once**, by `scripts/import-twin.mjs`, which only copies an explicit allowlist. It never writes to Twin.

### 5.2 Allowlist (Twin path → profile path)

| Twin (relative to `TWIN_ROOT`) | `profile/` | Used by |
|---|---|---|
| `02_Resume_System/Master_Resume.md` | `ground_truth/Master_Resume.md` | evidence map, Pass B, truthfulness |
| `02_Resume_System/Role_Variants/Role_1_Agentic_AI_Engineer.md` | `ground_truth/role_variants/` (same name) | lane bullets |
| `…/Role_2_AIML_Engineer.md` | ″ | ″ |
| `…/Role_3_FullStack_AI_Engineer.md` | ″ | ″ |
| `…/Role_4_Applied_GenAI_Engineer.md` | ″ | ″ |
| `…/Role_5_Software_Engineer_FullStack.md` | ″ | ″ |
| `…/Role_6_Research_Engineer.md` | ″ | ″ |
| `…/Role_7_Data_Engineer.md` | ″ | ″ |
| `02_Resume_System/Gold_Resumes/` (whole folder) | `ground_truth/gold_resumes/` | Pass C |
| `01_Profile/candidate_archetype.md` | `rules/candidate_archetype.md` | gates, fit, likelihood |
| `02_Resume_System/Resume_Standards.md` | `rules/Resume_Standards.md` | resume writing |
| `02_Resume_System/Resume_Scoring_Rubric.md` | `rules/Resume_Scoring_Rubric.md` | send gate |
| `02_Resume_System/Resume_Template.tex` | `rules/Resume_Template.tex` | formatting only |

Not imported: `06_Networking/` (outreach is a non-goal), `05_Dashboard/` (its logic is ported into `shared/` and `service/src/prompts/`), `03_Applications/` (history, not needed; may be imported later as examples), `add_new_job.md` and `README.md` (their process is now this plan + the specs), everything listed in brief Appendix C.2.

### 5.3 `scripts/import-twin.mjs` (literal)

```js
// One-time, read-only copy of the allowlisted Twin files into profile/.
// Usage: TWIN_ROOT="C:\Users\...\Twin" pnpm import:twin [--force]
import { createHash } from "node:crypto";
import { cpSync, existsSync, mkdirSync, readFileSync, readdirSync, statSync, writeFileSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import "dotenv/config";

const repo = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const twin = process.env.TWIN_ROOT;
const force = process.argv.includes("--force");
if (!twin || !existsSync(twin)) {
  console.error("TWIN_ROOT is not set or does not exist.");
  process.exit(1);
}

const RV = "02_Resume_System/Role_Variants/";
const LANE_FILES = [
  "Role_1_Agentic_AI_Engineer.md",
  "Role_2_AIML_Engineer.md",
  "Role_3_FullStack_AI_Engineer.md",
  "Role_4_Applied_GenAI_Engineer.md",
  "Role_5_Software_Engineer_FullStack.md",
  "Role_6_Research_Engineer.md",
  "Role_7_Data_Engineer.md",
];
const PLAN = [
  ["02_Resume_System/Master_Resume.md", "ground_truth/Master_Resume.md"],
  ...LANE_FILES.map((f) => [RV + f, "ground_truth/role_variants/" + f]),
  ["02_Resume_System/Gold_Resumes", "ground_truth/gold_resumes"],
  ["01_Profile/candidate_archetype.md", "rules/candidate_archetype.md"],
  ["02_Resume_System/Resume_Standards.md", "rules/Resume_Standards.md"],
  ["02_Resume_System/Resume_Scoring_Rubric.md", "rules/Resume_Scoring_Rubric.md"],
  ["02_Resume_System/Resume_Template.tex", "rules/Resume_Template.tex"],
];

const sha = (p) => createHash("sha256").update(readFileSync(p)).digest("hex");
const walk = (p) =>
  statSync(p).isDirectory() ? readdirSync(p).flatMap((c) => walk(path.join(p, c))) : [p];

const profile = path.join(repo, "profile");
const manifest = { importedAt: new Date().toISOString(), twinRoot: twin, files: [] };
let missing = 0;

for (const [from, to] of PLAN) {
  const src = path.join(twin, ...from.split("/"));
  const dst = path.join(profile, ...to.split("/"));
  if (!existsSync(src)) {
    console.error(`MISSING in Twin: ${from}`);
    missing++;
    continue;
  }
  if (existsSync(dst) && !force) {
    console.log(`skip (exists, use --force): ${to}`);
  } else {
    mkdirSync(path.dirname(dst), { recursive: true });
    cpSync(src, dst, { recursive: true, force: true, preserveTimestamps: true });
    console.log(`copied: ${from} -> profile/${to}`);
  }
  for (const f of walk(src)) {
    manifest.files.push({ from: path.relative(twin, f).replaceAll("\\", "/"), sha256: sha(f) });
  }
}

writeFileSync(path.join(profile, "IMPORT_MANIFEST.json"), JSON.stringify(manifest, null, 2) + "\n");
if (!existsSync(path.join(profile, "settings.json"))) {
  writeFileSync(path.join(profile, "settings.json"), readFileSync(path.join(repo, "rules", "profile-settings.template.json")));
  console.log("created profile/settings.json from template — fill it in.");
}
console.log(missing ? `\n${missing} source(s) missing.` : "\nImport complete.");
console.log("NEXT: update profile/rules/candidate_archetype.md (graduation date and work-authorisation lines are stale).");
process.exit(missing ? 1 : 0);
```

`cpSync` only reads the source. Nothing writes under `TWIN_ROOT`.

### 5.4 `profile/settings.json` (personal values that code needs)

The template is committed as `rules/profile-settings.template.json` with empty/neutral values. The filled copy lives only in `profile/`.

```json
{
  "candidateName": "",
  "salaryFloorUsd": 90000,
  "salaryTargetUsd": 100000,
  "targetMetros": [],
  "workAuthorization": {
    "needsSponsorshipNow": false,
    "needsSponsorshipLater": true,
    "notes": "Free text the screening prompt receives verbatim, e.g. visa type and dates."
  },
  "optionalOldestEntryLabel": "",
  "defaultSoftProofHint": "",
  "proofLinkCandidates": []
}
```

- `optionalOldestEntryLabel` replaces the hard-coded internship name in Prompts.html ("drop first on overflow, add first on underflow").
- `defaultSoftProofHint` replaces the hard-coded usability-testing reference in the 2b-soft and Pass B text.
- `proofLinkCandidates` replaces the hard-coded project list in the Reference block.

### 5.5 Profile loader and check (`service/src/profile/load.ts`)

```ts
import { createHash } from "node:crypto";
import { existsSync, readFileSync, readdirSync, statSync } from "node:fs";
import path from "node:path";
import { LANES, type LaneKey, ProfileSettingsSchema, type ProfileSettings } from "@career-os/shared";

export type LoadedFile = { relPath: string; text: string; sha256: string };

export type Profile = {
  root: string;
  settings: ProfileSettings;
  master: LoadedFile;
  lanes: Record<LaneKey, LoadedFile>;
  gold: LoadedFile[];
  archetype: LoadedFile;
  standards: LoadedFile;
  rubric: LoadedFile;
  template: LoadedFile;
};

const read = (root: string, rel: string): LoadedFile => {
  const abs = path.join(root, ...rel.split("/"));
  if (!existsSync(abs)) throw new ProfileError(`profile/${rel} is missing. Run pnpm import:twin.`);
  const text = readFileSync(abs, "utf8").replace(/\r\n/g, "\n");
  return { relPath: rel, text, sha256: createHash("sha256").update(text).digest("hex") };
};

export class ProfileError extends Error {}

export function loadProfile(root: string): Profile {
  const settings = ProfileSettingsSchema.parse(JSON.parse(read(root, "settings.json").text));
  const lanes = Object.fromEntries(
    LANES.map((l) => [l.key, read(root, `ground_truth/role_variants/${l.file}`)]),
  ) as Record<LaneKey, LoadedFile>;
  const goldDir = path.join(root, "ground_truth", "gold_resumes");
  const gold = existsSync(goldDir)
    ? walk(goldDir)
        .filter((f) => /\.(md|tex|txt)$/i.test(f))
        .map((f) => read(root, path.relative(root, f).replaceAll("\\", "/")))
    : [];
  return {
    root,
    settings,
    master: read(root, "ground_truth/Master_Resume.md"),
    lanes,
    gold,
    archetype: read(root, "rules/candidate_archetype.md"),
    standards: read(root, "rules/Resume_Standards.md"),
    rubric: read(root, "rules/Resume_Scoring_Rubric.md"),
    template: read(root, "rules/Resume_Template.tex"),
  };
}

function walk(p: string): string[] {
  return statSync(p).isDirectory() ? readdirSync(p).flatMap((c) => walk(path.join(p, c))) : [p];
}
```

The profile is loaded **per pipeline run**, not cached across runs, so edits apply on the next run. The `sha256` of every file loaded is stored on the run (`pipeline_runs.profile_hashes`) so a resume can always be traced to the exact ground truth it used.

`pnpm check:profile` runs `loadProfile`, prints which files loaded, and fails on any missing file, on a template without the `PAGE METRICS` `\typeout`, or on a `settings.json` that does not validate.

---

## 6. Committed rules: `rules/*.json`

These hold rule **structure and numbers** that contain no personal facts. They are validated by zod schemas in `shared/src/rules.ts` at service start; an invalid file stops the service with the exact path of the error.

### 6.1 `rules/lanes.json` — exact port of `getRoleType` (Prompts.html)

`order` is the tie-break order. In Prompts.html the scores object is declared in this key order and `Array.prototype.sort` is stable, so equal scores keep this order.

```json
{
  "default": "agentic",
  "order": ["agentic", "aiml", "fullstackai", "applied", "swe", "research", "data"],
  "lanes": {
    "agentic":     { "label": "Agentic AI Engineer",                 "block": 1, "file": "Role_1_Agentic_AI_Engineer.md" },
    "aiml":        { "label": "AI/ML Engineer",                      "block": 2, "file": "Role_2_AIML_Engineer.md" },
    "fullstackai": { "label": "Full Stack AI Engineer",              "block": 3, "file": "Role_3_FullStack_AI_Engineer.md" },
    "applied":     { "label": "Applied AI / Generative AI Engineer", "block": 4, "file": "Role_4_Applied_GenAI_Engineer.md" },
    "swe":         { "label": "Software Engineer (Full Stack)",      "block": 5, "file": "Role_5_Software_Engineer_FullStack.md" },
    "research":    { "label": "Research Engineer",                   "block": 6, "file": "Role_6_Research_Engineer.md" },
    "data":        { "label": "Data Engineer",                       "block": 7, "file": "Role_7_Data_Engineer.md" }
  },
  "rules": [
    { "lane": "research",    "points": 3, "any": ["research scientist", "applied scientist", "research engineer", "research assistant"] },
    { "lane": "research",    "points": 2, "all": ["research"], "anyOf2": ["engineer", "scientist"] },
    { "lane": "research",    "points": 1, "any": ["publication", "paper", "phd"] },
    { "lane": "agentic",     "points": 3, "any": ["agentic", "multi-agent", "multi agent", "langgraph", "autonomous agent"] },
    { "lane": "agentic",     "points": 1, "any": ["ai agent", "rag", "retrieval-augmented", "tool-use", "tool use"] },
    { "lane": "aiml",        "points": 3, "any": ["machine learning engineer", "ml engineer", "ai/ml", "ai / ml", "aiml", "llm engineer"] },
    { "lane": "aiml",        "points": 2, "all": ["machine learning", "engineer"] },
    { "lane": "aiml",        "points": 1, "any": ["deep learning", "pytorch", "tensorflow", "model training", "mlops"] },
    { "lane": "applied",     "points": 3, "any": ["applied ai", "generative ai", "gen ai", "genai"] },
    { "lane": "applied",     "points": 1, "any": ["large language model", "foundation model", "prompt engineering"] },
    { "lane": "fullstackai", "points": 3, "any": ["full stack", "full-stack"], "anyOf2": ["ai", "llm", "genai", "agent", "machine learning"] },
    { "lane": "swe",         "points": 3, "any": ["software engineer", "software developer", "swe", "sde"] },
    { "lane": "swe",         "points": 1, "any": ["full stack", "full-stack", "frontend", "front-end", "backend", "back-end"] },
    { "lane": "data",        "points": 3, "any": ["data engineer", "data pipeline", "etl", "airflow", "data platform", "data warehouse"] }
  ]
}
```

Rule semantics (all lower-cased **substring** matches on `title + " " + signals`, exactly as the original):
- `any`: at least one term present.
- `all`: every term present.
- `anyOf2`: additionally, at least one of these present.
A rule fires when every condition it lists holds.

**Known quirk preserved on purpose:** substring matching gives false hits ("ai" inside "maintain", "rag" inside "storage", "swe" inside "answer"). v1 reproduces the original exactly (brief B.1: "Reproduces A.3 exactly"). Changing to word-boundary matching is a separate ADR.

### 6.2 `rules/gates.json`

```json
{
  "seniorityTitleTerms": ["senior", "sr.", "sr ", "staff", "principal", "lead", "manager", "director", "head of", "vp"],
  "seniorityTitleRegex": "\\b(senior|sr\\.?|staff|principal|lead|manager|director|head of|vp)\\b",
  "maxRequiredYoe": 3,
  "softFlags": {
    "maxPostingAgeDays": 30,
    "salaryFloorFrom": "profile.salaryFloorUsd",
    "employmentTypesFlagged": ["contract", "part-time", "part time", "unpaid", "internship"]
  }
}
```

The seniority gate is the only gate checked deterministically (title text). Location, years-required and work-authorisation are read by the model (they need JD judgement: "preferred" vs "required"), and the model must return the exact JD line. `maxRequiredYoe: 3` encodes the archetype's "4+ years as a hard minimum fails".

### 6.3 `rules/scoring.json`

```json
{
  "fit": {
    "capability":       { "max": 30, "missingCap": 20 },
    "responsibilities": { "max": 15, "buckets": { "building_shipping_ai": 15, "mostly_building": 11, "half_off_target": 6, "mostly_off_target": 2 } },
    "titleLane":        { "max": 15, "buckets": { "exact_target_role": 15, "adjacent_engineering": 11, "generic_engineering": 6, "other": 2 } },
    "seniorityYoe":     { "max": 15, "buckets": { "new_grad_0_2": 15, "yoe_1_3": 13, "yoe_2_4": 8, "yoe_3_5": 4 } },
    "logistics": {
      "max": 15,
      "location": { "remote_us_or_target_metro": 6, "hybrid_us": 5, "onsite_us": 4 },
      "salary": { "at_or_above_target": 5, "between_floor_and_target": 3, "unlisted": 2, "below_floor": 0 },
      "sponsorship": { "available_or_routine": 4, "unstated": 2 }
    },
    "domainDepth":      { "max": 10, "bySignals": [[3, 10], [2, 7], [1, 4], [0, 1]] }
  },
  "likelihood": {
    "directMustHaves": { "max": 30 },
    "atsCoverage": { "max": 25, "bands": [[85, 25], [80, 20], [70, 18], [55, 10], [0, 3]] },
    "seniority": { "in_band": 15, "slight_stretch": 9, "clear_stretch": 3 },
    "warmPath": { "referral_committed": 20, "contact_replied": 14, "identified_not_contacted": 7, "nobody": 0 },
    "competition": { "niche_under_7d": 10, "mid_or_7_21d": 6, "bigtech_or_21d_plus": 2 },
    "bands": [[78, "High"], [55, "Medium"], [32, "Low"], [0, "Long-shot"]]
  },
  "routing": { "passCutoff": 60, "reviewBandFloor": 50 },
  "resume": {
    "sendThreshold": 85,
    "autoFixIfImpactBelow": 14,
    "autoFixIfVerbBelow": 9,
    "maxAutoFixPasses": 1,
    "criteria": [
      { "key": "ats",       "label": "ATS parsability & keywords", "max": 30 },
      { "key": "evidence",  "label": "Evidence & quantification",  "max": 20 },
      { "key": "impact",    "label": "Impact & XYZ structure",     "max": 15 },
      { "key": "relevance", "label": "Relevance ordering",         "max": 15 },
      { "key": "verbs",     "label": "Verb & language quality",    "max": 10 },
      { "key": "format",    "label": "Format discipline",          "max": 10 }
    ]
  },
  "pageFit": {
    "minFill": 0.95,
    "underflowInches": 0.75,
    "minFontPt": 9,
    "minMarginIn": 0.3,
    "minBulletsPerEntry": 2,
    "maxBulletsPerEntry": 5,
    "maxFitIterations": 6
  },
  "keywordMap": { "minKeywords": 15, "maxKeywords": 25, "targetCoveragePct": 80 }
}
```

The numbers mirror `profile/rules/candidate_archetype.md` and `Resume_Scoring_Rubric.md`. `pnpm check:profile` prints both side by side so drift between the prose and the JSON is visible (the prose is what the model reads; the JSON is what the code computes with).

### 6.4 `rules/pricing.json`

Prices per million tokens (cached 2026-10-06; confirm against the Anthropic pricing page before relying on spend numbers).

```json
{
  "claude-haiku-5-5": { "input": 0.10, "output": 0.50, "cacheRead": 0.01, "cacheWrite5m": 0.125 },
  "claude-opus-5-5":  { "input": 4.00, "output": 20.00, "cacheRead": 0.20, "cacheWrite5m": 5.00 },
  "webSearchPer1000": 10.00
}
```

`cacheRead`/`cacheWrite5m` for Haiku are derived with the standard 0.1× / 1.25× multipliers. Verify; if the page differs, change the JSON only.

---

## 7. Shared domain package (`shared/`)

```
shared/src/
├── index.ts            # re-exports
├── types.ts            # Column, ProcessingStatus, RejectionOutcome, … (§7.1)
├── schemas.ts          # zod: JobDraft, Job, Contact, ScreeningResult, KitAnalysis, Scorecard, …
├── rules.ts            # zod schemas for rules/*.json + loader-agnostic types
├── lanes.ts            # classifyLane (§7.3)
├── gates.ts            # seniority pre-check, soft flags (§7.4)
├── fit.ts              # fit score arithmetic (§7.5)
├── likelihood.ts       # likelihood + verdict (§7.6)
├── routing.ts          # routeAfterScreening (§7.7)
├── board.ts            # transitions + rejection derivation (§7.8)
├── keywords.ts         # coverage % with OR-groups (§7.9)
├── pageMetrics.ts      # PAGE METRICS parse + fill arithmetic (§11.3)
├── slug.ts             # stem/slug (§7.10)
├── dedupe.ts           # duplicate key (§7.11)
└── verify.ts           # verbatim quote check (§10.6)
```

### 7.1 Core types (`types.ts`, literal)

```ts
export const COLUMNS = ["queue", "to_apply", "applied", "screening", "interview", "rejected", "removed"] as const;
export type Column = (typeof COLUMNS)[number];

export const COLUMN_LABEL: Record<Column, string> = {
  queue: "Queue", to_apply: "To Apply", applied: "Applied", screening: "Screening",
  interview: "Interview", rejected: "Rejected", removed: "Removed",
};

export const PROCESSING_STATUSES = [
  "awaiting_screening",
  "screening",
  "screening_failed",          // error during screening — retry
  "needs_review_borderline",   // 50–59, waits for Approve / Remove
  "awaiting_generation",
  "generating",                // detail in pipeline_runs.step
  "generation_failed",         // error — retry
  "needs_attention",           // truthfulness FAIL or score < threshold after auto-fix
  "spend_cap_reached",         // paused by the monthly cap — resumes when cap is raised or month rolls
  "ready",
  "none",                      // manual cards after To Apply, removed cards
] as const;
export type ProcessingStatus = (typeof PROCESSING_STATUSES)[number];

export const REJECTION_OUTCOMES = ["rejected_direct", "rejected_after_screen", "rejected_after_interview"] as const;
export type RejectionOutcome = (typeof REJECTION_OUTCOMES)[number];

export const CLOSED_OUTCOMES = ["accepted", "withdrew", "closed_business_needs"] as const;
export type ClosedOutcome = (typeof CLOSED_OUTCOMES)[number];

export const REMOVAL_REASONS = ["gate_failed", "low_score", "manual_borderline", "manual", "duplicate", "stale"] as const;
export type RemovalReason = (typeof REMOVAL_REASONS)[number];

export const SOURCES = ["linkedin", "greenhouse", "lever", "ashby", "workday", "jsonld", "manual", "jobradar"] as const;
export type Source = (typeof SOURCES)[number];

export const WORK_MODES = ["remote", "hybrid", "onsite", "unknown"] as const;
export type WorkMode = (typeof WORK_MODES)[number];

export const EVIDENCE_LABELS = ["Direct", "Transferable", "Unknown", "Missing"] as const;
export type EvidenceLabel = (typeof EVIDENCE_LABELS)[number];

export const VERDICTS = ["Apply now", "Apply after resume fix", "Apply only with referral", "Skip"] as const;
export type Verdict = (typeof VERDICTS)[number];

export const CONTACT_STATUSES = ["not_contacted", "messaged", "replied", "referral_committed"] as const;
export type ContactStatus = (typeof CONTACT_STATUSES)[number];
```

### 7.2 `JobDraft` schema (what capture sends; `schemas.ts`)

```ts
import { z } from "zod";
import { SOURCES, WORK_MODES } from "./types.js";

export const JobDraftSchema = z.object({
  title: z.string().trim().min(1),
  company: z.string().trim().min(1),
  location: z.string().trim().default(""),
  workMode: z.enum(WORK_MODES).default("unknown"),
  url: z.string().url().or(z.literal("")).default(""),
  jdText: z.string().default(""),
  salaryMin: z.number().int().positive().nullable().default(null),
  salaryMax: z.number().int().positive().nullable().default(null),
  salaryCurrency: z.string().length(3).nullable().default(null),
  postedAt: z.string().datetime({ offset: true }).nullable().default(null), // ISO; manual entry allowed (FR-3)
  signals: z.string().default(""),   // "key signals" — free text, feeds lane classification
  source: z.enum(SOURCES),
  employmentType: z.string().default(""),
});
export type JobDraft = z.infer<typeof JobDraftSchema>;
```

`signals` closes a gap between the brief and Prompts.html: lane classification uses title **and** key signals, but FR-2 did not list signals. Capture fills it from the page's skills/tags list when present; the user can edit it.

### 7.3 Lane classification (`lanes.ts`, literal)

```ts
import type { LanesRules } from "./rules.js";

export type LaneKey = "agentic" | "aiml" | "fullstackai" | "applied" | "swe" | "research" | "data";
export type LaneResult = {
  primary: LaneKey;
  secondary: LaneKey | null;
  scores: Record<LaneKey, number>;
  defaulted: boolean;
};

export function classifyLane(rules: LanesRules, title: string, signals: string): LaneResult {
  const all = `${title} ${signals}`.toLowerCase();
  const has = (t: string) => all.includes(t);
  const scores = Object.fromEntries(rules.order.map((k) => [k, 0])) as Record<LaneKey, number>;

  for (const r of rules.rules) {
    const anyOk = r.any ? r.any.some(has) : true;
    const allOk = r.all ? r.all.every(has) : true;
    const any2Ok = r.anyOf2 ? r.anyOf2.some(has) : true;
    if (anyOk && allOk && any2Ok) scores[r.lane] += r.points;
  }

  // Stable sort over the declared order = original Prompts.html tie-break.
  const sorted = [...rules.order].sort((a, b) => scores[b] - scores[a]);
  const top = sorted[0]!;
  const defaulted = scores[top] === 0;
  const primary = defaulted ? rules.default : top;
  const secondary = sorted.find((k) => k !== primary && scores[k] > 0) ?? null;
  return { primary, secondary, scores, defaulted };
}
```

Golden cases (computed by running the original `getRoleType` from Prompts.html on 2026-10-28; these titles are synthetic):

| Title | Signals | Primary | Secondary |
|---|---|---|---|
| Agentic AI Engineer | | Agentic AI Engineer | — |
| Software Engineer, Agents Platform | | Software Engineer (Full Stack) | — |
| Machine Learning Engineer | | AI/ML Engineer | — |
| Generative AI Engineer | | Applied AI / Generative AI Engineer | — |
| Full Stack AI Engineer | | Full Stack AI Engineer | Software Engineer (Full Stack) |
| Full-Stack Software Engineer | | Software Engineer (Full Stack) | — |
| Research Engineer, LLM Evaluation | | Research Engineer | — |
| Data Engineer | | Data Engineer | — |
| Applied Scientist | | Research Engineer | — |
| Member of Technical Staff | | Agentic AI Engineer (default) | — |
| Product Designer | | Agentic AI Engineer (default) | — |
| Backend Engineer | python, rag | Agentic AI Engineer | Software Engineer (Full Stack) |
| Software Engineer, Machine Learning | | Software Engineer (Full Stack) | AI/ML Engineer |
| AI Engineer | langgraph, multi-agent | Agentic AI Engineer | — |
| Platform Engineer | maintain storage systems | Agentic AI Engineer (substring "rag") | — |
| Data Platform Engineer | airflow, etl | Data Engineer | — |
| ML Engineer, Applied AI | | AI/ML Engineer | Applied AI / Generative AI Engineer |
| Frontend Engineer | | Software Engineer (Full Stack) | — |

Copy this table into `shared/test/lanes.test.ts` as a `test.each`.

### 7.4 Gate pre-check and soft flags (`gates.ts`, literal)

```ts
import type { GatesRules } from "./rules.js";
import type { JobDraft } from "./schemas.js";

export type GateName = "location" | "seniority_title" | "experience_required" | "work_authorization";
export type GateResult = { gate: GateName; passed: boolean; evidenceLine: string | null; decidedBy: "code" | "model" };

export function seniorityTitleGate(rules: GatesRules, title: string): GateResult {
  const m = new RegExp(rules.seniorityTitleRegex, "i").exec(title);
  return { gate: "seniority_title", passed: !m, evidenceLine: m ? title : null, decidedBy: "code" };
}

export type SoftFlag =
  | { kind: "salary_below_floor"; detail: string }
  | { kind: "single_person_ai_team"; detail: string }
  | { kind: "research_only"; detail: string }
  | { kind: "contract_part_time_unpaid"; detail: string }
  | { kind: "posting_stale"; detail: string };

export function codeSoftFlags(rules: GatesRules, job: JobDraft, salaryFloorUsd: number, now: Date): SoftFlag[] {
  const flags: SoftFlag[] = [];
  const top = job.salaryMax ?? job.salaryMin;
  if (top !== null && (job.salaryCurrency ?? "USD") === "USD" && top < salaryFloorUsd) {
    flags.push({ kind: "salary_below_floor", detail: `Listed max $${top.toLocaleString("en-US")} < $${salaryFloorUsd.toLocaleString("en-US")}` });
  }
  const type = job.employmentType.toLowerCase();
  const hit = rules.softFlags.employmentTypesFlagged.find((t) => type.includes(t));
  if (hit) flags.push({ kind: "contract_part_time_unpaid", detail: `Employment type: ${job.employmentType}` });
  if (job.postedAt) {
    const days = Math.floor((now.getTime() - new Date(job.postedAt).getTime()) / 86_400_000);
    if (days > rules.softFlags.maxPostingAgeDays) flags.push({ kind: "posting_stale", detail: `Posted ${days} days ago` });
  }
  return flags;
}
```

`single_person_ai_team` and `research_only` come from the screening model (they need JD reading). Soft flags never block.

### 7.5 Fit score arithmetic (`fit.ts`, literal)

```ts
import type { ScoringRules } from "./rules.js";

export type FitInputs = {
  mustHaves: { direct: number; transferable: number; unknown: number; missing: number };
  responsibilities: keyof ScoringRules["fit"]["responsibilities"]["buckets"];
  titleLane: keyof ScoringRules["fit"]["titleLane"]["buckets"];
  seniorityYoe: keyof ScoringRules["fit"]["seniorityYoe"]["buckets"];
  location: keyof ScoringRules["fit"]["logistics"]["location"];
  salary: keyof ScoringRules["fit"]["logistics"]["salary"];
  sponsorship: keyof ScoringRules["fit"]["logistics"]["sponsorship"];
  aiSignalCount: number;
  justifications: Record<"capability" | "responsibilities" | "titleLane" | "seniorityYoe" | "logistics" | "domainDepth", string>;
};

export type FitBreakdown = {
  total: number;
  criteria: { key: string; label: string; points: number; max: number; justification: string }[];
};

export function computeFit(r: ScoringRules["fit"], i: FitInputs): FitBreakdown {
  const { direct, transferable, unknown, missing } = i.mustHaves;
  const n = direct + transferable + unknown + missing;
  let capability = n === 0 ? 0 : Math.round((r.capability.max * (direct + 0.5 * transferable)) / n);
  if (missing > 0) capability = Math.min(capability, r.capability.missingCap);

  const logistics = Math.min(
    r.logistics.max,
    r.logistics.location[i.location] + r.logistics.salary[i.salary] + r.logistics.sponsorship[i.sponsorship],
  );
  const domain = r.domainDepth.bySignals.find(([min]) => i.aiSignalCount >= min)![1];

  const criteria = [
    { key: "capability", label: "Mandatory capability match", points: capability, max: r.capability.max, justification: i.justifications.capability },
    { key: "responsibilities", label: "Responsibilities / day-to-day", points: r.responsibilities.buckets[i.responsibilities], max: r.responsibilities.max, justification: i.justifications.responsibilities },
    { key: "titleLane", label: "Role title / lane", points: r.titleLane.buckets[i.titleLane], max: r.titleLane.max, justification: i.justifications.titleLane },
    { key: "seniorityYoe", label: "Seniority and YOE", points: r.seniorityYoe.buckets[i.seniorityYoe], max: r.seniorityYoe.max, justification: i.justifications.seniorityYoe },
    { key: "logistics", label: "Logistics", points: logistics, max: r.logistics.max, justification: i.justifications.logistics },
    { key: "domainDepth", label: "Domain and AI team depth", points: domain, max: r.domainDepth.max, justification: i.justifications.domainDepth },
  ];
  return { total: criteria.reduce((s, c) => s + c.points, 0), criteria };
}
```

`mustHaves` counts are taken **after** quote verification (§10.6): a label whose quote does not verify is counted as `Unknown`.

### 7.6 Likelihood and verdict (`likelihood.ts`, literal)

```ts
import type { ScoringRules } from "./rules.js";
import type { Verdict } from "./types.js";

export type LikelihoodInputs = {
  directCount: number;
  mustHaveCount: number;
  atsCoveragePct: number;           // must-haves only, OR-groups as one (§7.9)
  seniority: keyof ScoringRules["likelihood"]["seniority"];
  warmPath: keyof ScoringRules["likelihood"]["warmPath"]; // derived from contacts (§9.4), never from the model
  competition: keyof ScoringRules["likelihood"]["competition"];
  missingCount: number;
  coverageGapClosable: boolean;     // model: can swaps from real bullets reach the target?
};

export type Likelihood = {
  total: number;
  band: "High" | "Medium" | "Low" | "Long-shot";
  inputs: { key: string; points: number; max: number }[];
  drags: [string, string];
  verdict: Verdict;
};

export function computeLikelihood(r: ScoringRules["likelihood"], targetPct: number, i: LikelihoodInputs): Likelihood {
  const direct = i.mustHaveCount === 0 ? 0 : Math.round((r.directMustHaves.max * i.directCount) / i.mustHaveCount);
  const ats = r.atsCoverage.bands.find(([min]) => i.atsCoveragePct >= min)![1];
  const inputs = [
    { key: "Direct must-haves", points: direct, max: r.directMustHaves.max },
    { key: "ATS keyword coverage", points: ats, max: r.atsCoverage.max },
    { key: "Seniority alignment", points: r.seniority[i.seniority], max: 15 },
    { key: "Warm path", points: r.warmPath[i.warmPath], max: 20 },
    { key: "Competition", points: r.competition[i.competition], max: 10 },
  ];
  const total = inputs.reduce((s, x) => s + x.points, 0);
  const band = r.bands.find(([min]) => total >= min)![1] as Likelihood["band"];
  const byShortfall = [...inputs].sort((a, b) => b.max - b.points - (a.max - a.points));
  const drags: [string, string] = [byShortfall[0]!.key, byShortfall[1]!.key];

  const warm = r.warmPath[i.warmPath];
  const highCompetition = i.competition === "bigtech_or_21d_plus";
  let verdict: Verdict;
  if (band === "Long-shot" || i.missingCount >= 2) verdict = "Skip";
  else if (warm <= 7 && highCompetition) verdict = "Apply only with referral";
  else if ((band === "High" || band === "Medium") && i.atsCoveragePct >= targetPct) verdict = "Apply now";
  else if (i.coverageGapClosable) verdict = "Apply after resume fix";
  else verdict = band === "Low" ? "Apply only with referral" : "Apply after resume fix";
  return { total, band, inputs, drags, verdict };
}
```

The verdict order (Skip → referral → Apply now → fix) is this plan's reading of the archetype's verdict table, where the rows can overlap. Record it in ADR 0008 and have the user confirm it. Verdict is advice, not a lock (brief §7.4).

### 7.7 Routing (`routing.ts`, literal)

```ts
export type Route =
  | { to: "removed"; reason: "gate_failed"; gate: string; line: string }
  | { to: "removed"; reason: "low_score"; score: number }
  | { to: "queue"; status: "needs_review_borderline"; score: number }
  | { to: "generate"; score: number };

export function routeAfterScreening(
  gates: { gate: string; passed: boolean; evidenceLine: string | null }[],
  fitTotal: number | null,
  t: { passCutoff: number; reviewBandFloor: number },
): Route {
  const failed = gates.find((g) => !g.passed);
  if (failed) return { to: "removed", reason: "gate_failed", gate: failed.gate, line: failed.evidenceLine ?? "" };
  if (fitTotal === null) throw new Error("fit score required when all gates pass");
  if (fitTotal >= t.passCutoff) return { to: "generate", score: fitTotal };
  if (fitTotal >= t.reviewBandFloor) return { to: "queue", status: "needs_review_borderline", score: fitTotal };
  return { to: "removed", reason: "low_score", score: fitTotal };
}
```

Removal text for gate failures is exactly `GATE FAILED: <gate> — <exact JD line>` (brief §7.3).

### 7.8 Board transitions and rejection derivation (`board.ts`, literal)

```ts
import type { Column, RejectionOutcome } from "./types.js";

// Manual moves the UI may offer. System moves (queue→to_apply, queue→removed) go through the pipeline.
export const MANUAL_TRANSITIONS: Record<Column, Column[]> = {
  queue: ["removed"],
  to_apply: ["applied", "removed", "queue"],
  applied: ["screening", "interview", "rejected", "to_apply"],
  screening: ["interview", "rejected", "applied"],
  interview: ["rejected", "screening"],
  rejected: ["applied", "screening", "interview"], // reopen (mistake) — history kept
  removed: ["queue", "to_apply"],                  // FR-18 restore: re-screen or "send anyway"
};

export function canMove(from: Column, to: Column): boolean {
  return MANUAL_TRANSITIONS[from].includes(to);
}

export function deriveRejectionOutcome(from: Column): RejectionOutcome {
  switch (from) {
    case "applied": return "rejected_direct";
    case "screening": return "rejected_after_screen";
    case "interview": return "rejected_after_interview";
    default: throw new Error(`Cannot reject from ${from}`);
  }
}
```

Rules:
- Moving to `rejected` stores `rejection_outcome` and `rejected_from` on the job **and** on the stage event. Neither is overwritten later. Reopening a rejected card clears the job's current `rejection_outcome` but keeps the stage event, so the funnel counts history (brief §6.2).
- Moving `removed → to_apply` ("send anyway") is only allowed when the job already has a resume with status `ready`; otherwise the UI offers "Re-screen" (`removed → queue`, status `awaiting_screening`).
- Every move (manual or system) inserts a `stage_events` row with a timestamp (FR-16).

### 7.9 Keyword coverage (`keywords.ts`, literal)

```ts
export type KeywordItem = {
  keyword: string;            // JD wording, verbatim
  group: string | null;       // OR-group id; members share it
  tier: "must" | "bonus";
  covered: boolean;
  provingQuote: string | null;
};

export function mustHaveCoveragePct(items: KeywordItem[]): number {
  const must = items.filter((k) => k.tier === "must");
  const units = new Map<string, boolean>();
  for (const k of must) {
    const id = k.group ?? `solo:${k.keyword}`;
    units.set(id, (units.get(id) ?? false) || k.covered);
  }
  if (units.size === 0) return 0;
  const covered = [...units.values()].filter(Boolean).length;
  return Math.round((100 * covered) / units.size);
}
```

### 7.10 Stem and slug (`slug.ts`, literal — port of `pSlug`/`pDate`)

```ts
export const slug = (s: string) => String(s ?? "").replace(/[^a-zA-Z0-9]+/g, "_").replace(/^_|_$/g, "");
export const yyyymmdd = (d: Date) => d.toISOString().slice(0, 10).replaceAll("-", "");
export const stemFor = (d: Date, company: string, title: string) => `${yyyymmdd(d)}_${slug(company)}_${slug(title)}`;
```

The date is the generation date (UTC, as in Prompts.html). If `data/applications/{stem}` already exists for another job, append `_2`, `_3`.

### 7.11 Duplicate key (`dedupe.ts`, literal)

```ts
export const normUrl = (u: string) => {
  try {
    const x = new URL(u);
    x.hash = "";
    for (const p of [...x.searchParams.keys()]) if (/^(utm_|ref|trk|refId|trackingId|src)/i.test(p)) x.searchParams.delete(p);
    return `${x.host.replace(/^www\./, "")}${x.pathname.replace(/\/$/, "")}${x.search}`.toLowerCase();
  } catch { return ""; }
};
const norm = (s: string) => s.toLowerCase().replace(/[^a-z0-9]+/g, " ").trim();
export const dupKey = (company: string, title: string, location: string) => `${norm(company)}|${norm(title)}|${norm(location)}`;
```

LinkedIn job URLs normalise to `linkedin.com/jobs/view/<id>`: the LinkedIn extractor rewrites `currentJobId=<id>` search URLs to that form before sending.

---

## 8. Database schema

SQLite file `data/career-os.sqlite`, opened with `journal_mode = WAL`, `foreign_keys = ON`. Migrations are plain SQL files in `service/src/db/migrations/NNN_name.sql`, applied in order and recorded in `schema_migrations`. Timestamps are ISO-8601 UTC strings.

`service/src/db/migrations/001_init.sql` (literal):

```sql
CREATE TABLE schema_migrations (id INTEGER PRIMARY KEY, name TEXT NOT NULL, applied_at TEXT NOT NULL);

CREATE TABLE jobs (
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
  captured_at         TEXT NOT NULL,
  column_key          TEXT NOT NULL DEFAULT 'queue'
                      CHECK (column_key IN ('queue','to_apply','applied','screening','interview','rejected','removed')),
  processing_status   TEXT NOT NULL DEFAULT 'awaiting_screening',
  status_detail       TEXT,                 -- human-readable error / reason
  lane_primary        TEXT,
  lane_secondary      TEXT,
  gate_results        TEXT,                 -- JSON GateResult[]
  soft_flags          TEXT,                 -- JSON SoftFlag[]
  fit_total           INTEGER,
  fit_breakdown       TEXT,                 -- JSON FitBreakdown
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
  stem                TEXT UNIQUE,
  notes               TEXT NOT NULL DEFAULT '',
  updated_at          TEXT NOT NULL
);
CREATE INDEX jobs_column ON jobs(column_key);
CREATE INDEX jobs_status ON jobs(processing_status);
CREATE INDEX jobs_url_norm ON jobs(url_norm);
CREATE INDEX jobs_dup_key ON jobs(dup_key);

CREATE TABLE stage_events (
  id                INTEGER PRIMARY KEY,
  job_id            INTEGER NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
  from_column       TEXT,
  to_column         TEXT NOT NULL,
  at                TEXT NOT NULL,
  actor             TEXT NOT NULL CHECK (actor IN ('user','system')),
  rejection_outcome TEXT,
  closed_outcome    TEXT,
  reason            TEXT,
  note              TEXT
);
CREATE INDEX stage_events_job ON stage_events(job_id, at);

CREATE TABLE contacts (
  id          INTEGER PRIMARY KEY,
  name        TEXT NOT NULL,
  title       TEXT NOT NULL DEFAULT '',
  company     TEXT NOT NULL DEFAULT '',
  profile_url TEXT NOT NULL DEFAULT '',
  notes       TEXT NOT NULL DEFAULT '',
  status      TEXT NOT NULL DEFAULT 'not_contacted'
              CHECK (status IN ('not_contacted','messaged','replied','referral_committed')),
  created_at  TEXT NOT NULL,
  updated_at  TEXT NOT NULL
);
CREATE TABLE job_contacts (
  job_id     INTEGER NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
  contact_id INTEGER NOT NULL REFERENCES contacts(id) ON DELETE CASCADE,
  PRIMARY KEY (job_id, contact_id)
);

CREATE TABLE pipeline_runs (
  id              INTEGER PRIMARY KEY,
  job_id          INTEGER NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
  kind            TEXT NOT NULL CHECK (kind IN ('screening','generation','rescore','regenerate_section')),
  step            TEXT,                  -- research | kit | resume | audit | compile | fit | score | autofix | finalize
  status          TEXT NOT NULL CHECK (status IN ('running','succeeded','failed','paused')),
  error           TEXT,
  profile_hashes  TEXT,                  -- JSON {relPath: sha256} of every file loaded
  started_at      TEXT NOT NULL,
  finished_at     TEXT
);

CREATE TABLE artifacts (
  id          INTEGER PRIMARY KEY,
  job_id      INTEGER NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
  kind        TEXT NOT NULL CHECK (kind IN ('kit','tex','pdf','scorecard','research')),
  version     INTEGER NOT NULL,
  path        TEXT NOT NULL,             -- relative to data/
  origin      TEXT NOT NULL CHECK (origin IN ('generated','manual_edit','regenerated')),
  sha256      TEXT NOT NULL,
  created_at  TEXT NOT NULL,
  UNIQUE (job_id, kind, version)
);

CREATE TABLE llm_calls (
  id                  INTEGER PRIMARY KEY,
  run_id              INTEGER REFERENCES pipeline_runs(id) ON DELETE SET NULL,
  model               TEXT NOT NULL,
  purpose             TEXT NOT NULL,
  input_tokens        INTEGER NOT NULL,
  output_tokens       INTEGER NOT NULL,
  cache_read_tokens   INTEGER NOT NULL DEFAULT 0,
  cache_write_tokens  INTEGER NOT NULL DEFAULT 0,
  web_searches        INTEGER NOT NULL DEFAULT 0,
  cost_usd            REAL NOT NULL,
  stop_reason         TEXT,
  at                  TEXT NOT NULL
);
CREATE INDEX llm_calls_at ON llm_calls(at);

CREATE TABLE settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
```

Default `settings` rows inserted on first run:

| key | default |
|---|---|
| `fit.passCutoff` | `60` |
| `fit.reviewBandFloor` | `50` |
| `resume.sendThreshold` | `85` |
| `spend.monthlyCapUsd` | `40` |
| `model.screening` | `claude-haiku-5-5` |
| `model.generation` | `claude-opus-5-5` |
| `effort.screening` | `low` |
| `effort.generation` | `high` |

Validation on write: `reviewBandFloor < passCutoff`, both in 0–100; `sendThreshold` in 0–100.

Artifacts on disk:

```
data/applications/{stem}/
  {stem}_application_kit.md
  {stem}_Resume.tex
  {stem}_Resume.pdf
  {stem}_Resume_scorecard.md
  .versions/                     # prior versions: {stem}_Resume.v1.tex, …v1.pdf, …v1_scorecard.md
```

The four DoD files are always the **current** version. Prior versions live in `.versions/` (brief §9 "plus prior versions").

---

## 9. Local service (`service/`)

```
service/src/
├── main.ts                 # boot: env, db, rules, server, worker
├── env.ts
├── db/{index.ts, migrate.ts, migrations/001_init.sql, repo.ts}
├── rules/load.ts           # reads + validates rules/*.json
├── profile/load.ts         # §5.5
├── http/
│   ├── server.ts           # Fastify, auth, CORS
│   ├── jobs.ts             # CRUD, moves, approve/remove, retry
│   ├── contacts.ts
│   ├── artifacts.ts        # serve pdf/tex/kit/scorecard, save edit
│   ├── funnel.ts
│   └── settings.ts
├── worker/
│   ├── loop.ts             # picks jobs by status
│   ├── screen.ts           # §10.3
│   └── generate.ts         # §10.4
├── llm/
│   ├── client.ts           # Anthropic client, spend cap, logging (§10.1)
│   ├── context.ts          # cached ground-truth blocks (§10.2)
│   └── verify.ts           # quote verification (§10.6)
├── prompts/                # §16
├── latex/{compile.ts, fit.ts, check.ts}  # §11
└── render/{kit.ts, scorecard.ts}         # markdown rendering from structured results
```

### 9.1 Boot (`main.ts`)

1. Load `.env` (`dotenv/config`). Require `ANTHROPIC_API_KEY` only when the worker starts a model call; the board still works without it (calls fail as `screening_failed` with "API key not set").
2. Ensure `data/` exists. If `SERVICE_TOKEN` is empty and `data/token.txt` does not exist, generate 32 random bytes (hex) into `data/token.txt` and print: `Paste this token into the extension Options page: <token>`.
3. Run migrations. Insert default settings.
4. Load and validate `rules/*.json`. On error: print the zod issue path and exit 1.
5. Run `loadProfile` once as a health check. On error: start anyway, but the worker skips pipeline work and `GET /health` reports `profile: "missing: <file>"`.
6. Reset orphaned runs: any `pipeline_runs.status='running'` → `failed` with error `"service restarted"`, and the matching job → `screening_failed` / `generation_failed`. (Never lose a job silently.)
7. Start Fastify on `127.0.0.1:${SERVICE_PORT}`. Start the worker loop.

### 9.2 HTTP server (`http/server.ts`, literal core)

```ts
import Fastify from "fastify";
import cors from "@fastify/cors";
import { timingSafeEqual } from "node:crypto";

export async function buildServer(token: string) {
  const app = Fastify({ logger: { level: "info", redact: ["req.headers.authorization"] } });

  await app.register(cors, {
    origin: (origin, cb) => cb(null, !origin || origin.startsWith("chrome-extension://")),
    allowedHeaders: ["authorization", "content-type"],
    methods: ["GET", "POST", "PATCH", "PUT", "DELETE"],
  });

  app.addHook("onRequest", async (req, reply) => {
    if (req.url === "/health") return;
    const got = Buffer.from((req.headers.authorization ?? "").replace(/^Bearer /, ""));
    const want = Buffer.from(token);
    if (got.length !== want.length || !timingSafeEqual(got, want)) return reply.code(401).send({ error: "unauthorized" });
  });

  return app;
}
```

Logging rule: request logs contain method, URL and status only. Never log JD text, resume text, contact details or model output (privacy rule). Errors log `err.message` and the job id.

### 9.3 API (all JSON; all require `Authorization: Bearer <token>` except `/health`)

| Method & path | Body / query | Response | Notes |
|---|---|---|---|
| `GET /health` | | `{ ok, profile, latex, apiKey }` | `latex`: path + version or `"not found"` |
| `POST /jobs` | `JobDraft` + `{ force?: boolean }` | `201 { job }` or `409 { duplicates: JobSummary[] }` | FR-1, FR-4, FR-5. `force` creates despite duplicate warning |
| `GET /jobs` | `?column=&q=` | `{ jobs: JobSummary[] }` | Board |
| `GET /jobs/:id` | | `{ job, stageEvents, contacts, artifacts, runs }` | FR-10 |
| `PATCH /jobs/:id` | partial `JobDraft` + `notes` | `{ job }` | FR-3. Editing JD/title/signals of a Queue job re-queues screening |
| `POST /jobs/:id/move` | `{ to: Column, note?: string, closedOutcome?: ClosedOutcome }` | `{ job }` | FR-16/17. Server derives rejection outcome; rejects disallowed moves with 422 |
| `POST /jobs/:id/approve` | | `{ job }` | FR-18a: borderline → `awaiting_generation` |
| `POST /jobs/:id/remove` | `{ reason?: string }` | `{ job }` | Borderline → Removed, reason `manual_borderline`; other columns → `manual` |
| `POST /jobs/:id/retry` | | `{ job }` | From `screening_failed` / `generation_failed` / `spend_cap_reached` |
| `POST /jobs/:id/rescreen` | | `{ job }` | Removed → Queue, `awaiting_screening` (FR-18) |
| `GET /jobs/:id/artifacts/:kind` | `?version=` | file bytes | `kind`: kit, tex, pdf, scorecard |
| `PUT /jobs/:id/resume` | `{ tex: string, baseVersion: number }` | `{ version, compile, scorecard }` | FR-12/14. 409 if `baseVersion` is not current |
| `POST /jobs/:id/regenerate` | `{ scope: "all" \| "section", section?: string, confirmOverwrite: boolean }` | `{ job }` | FR-15. 409 `{ needsConfirm: true }` when the current tex has `origin=manual_edit` and `confirmOverwrite` is false |
| `GET /contacts`, `POST /contacts`, `PATCH /contacts/:id`, `DELETE /contacts/:id` | | | FR-7 |
| `POST /jobs/:id/contacts` | `{ contactId }` or new contact | `{ contacts }` | FR-8 |
| `GET /funnel` | `?from=&to=&source=&lane=&company=` | `FunnelReport` (§9.6) | FR-19/20 |
| `GET /settings`, `PATCH /settings` | | | §7.8 of brief |
| `GET /spend` | | `{ monthUsd, capUsd, calls }` | |

### 9.4 Warm path from contacts (FR-9)

```ts
import type { ContactStatus } from "@career-os/shared";

export function warmPathFor(statuses: ContactStatus[]): "referral_committed" | "contact_replied" | "identified_not_contacted" | "nobody" {
  if (statuses.includes("referral_committed")) return "referral_committed";
  if (statuses.includes("replied")) return "contact_replied";
  if (statuses.length > 0) return "identified_not_contacted"; // not_contacted or messaged
  return "nobody";
}
```

Contacts considered: those linked to the job, plus those whose `company` matches the job's company after `norm()`. When contacts change, recompute likelihood and verdict in code (no model call).

### 9.5 Worker loop (`worker/loop.ts`)

One job at a time per kind (screening and generation run in two independent lanes so a long generation does not block screening). Polls every 2 s.

```ts
export async function tick(ctx: Ctx) {
  if (!ctx.screeningBusy) {
    const job = ctx.repo.nextJob("awaiting_screening");
    if (job) { ctx.screeningBusy = true; runScreening(ctx, job).finally(() => (ctx.screeningBusy = false)); }
  }
  if (!ctx.generationBusy) {
    const job = ctx.repo.nextJob("awaiting_generation");
    if (job) { ctx.generationBusy = true; runGeneration(ctx, job).finally(() => (ctx.generationBusy = false)); }
  }
}
```

`nextJob(status)` = oldest `captured_at` with that status, column `queue` (screening) or `queue` with `awaiting_generation` (generation). Every step:

```ts
async function step<T>(ctx: Ctx, runId: number, name: string, fn: () => Promise<T>): Promise<T> {
  ctx.repo.setRunStep(runId, name);           // persisted before the work starts
  return fn();                                // errors propagate to the run wrapper
}
// run wrapper: try { … ; markSucceeded } catch (e) { markFailed(runId, msg); job → *_failed with status_detail = msg }
```

Status updates are pushed to the board by polling `GET /jobs` every 3 s while the board is open (no websockets in v1).

### 9.6 Funnel report (`http/funnel.ts`)

Counts come from `stage_events`, so reopened or moved cards still count where they have been.

```sql
-- reached_<column>: distinct jobs that ever entered the column in the date range
SELECT to_column, COUNT(DISTINCT job_id) AS n
FROM stage_events se JOIN jobs j ON j.id = se.job_id
WHERE se.at BETWEEN :from AND :to
  AND (:source IS NULL OR j.source = :source)
  AND (:lane IS NULL OR j.lane_primary = :lane)
  AND (:company IS NULL OR j.company = :company)
GROUP BY to_column;

-- rejection outcomes, from the event (never overwritten)
SELECT rejection_outcome, COUNT(*) FROM stage_events
WHERE to_column = 'rejected' AND at BETWEEN :from AND :to GROUP BY rejection_outcome;

-- removed by reason
SELECT reason, COUNT(*) FROM stage_events
WHERE to_column = 'removed' AND at BETWEEN :from AND :to GROUP BY reason;
```

`FunnelReport`:

```ts
type FunnelReport = {
  stages: { column: "queue" | "to_apply" | "applied" | "screening" | "interview"; reached: number; conversionFromPrev: number | null }[];
  rejected: { rejected_direct: number; rejected_after_screen: number; rejected_after_interview: number };
  removed: { gate_failed: number; low_score: number; manual: number; manual_borderline: number; other: number };
  closed: { accepted: number; withdrew: number; closed_business_needs: number };
  borderlineAwaiting: number;   // current count (brief §11)
};
```

---

## 10. LLM pipeline

### 10.1 Client wrapper (`llm/client.ts`, literal core)

```ts
import Anthropic from "@anthropic-ai/sdk";
import { zodOutputFormat } from "@anthropic-ai/sdk/helpers/zod";
import type { z } from "zod";

export class SpendCapReached extends Error {}
export class ModelRefused extends Error {}

export function makeLlm(deps: { repo: Repo; pricing: Pricing; settings: () => Settings }) {
  const client = new Anthropic({ maxRetries: 3, timeout: 10 * 60 * 1000 });

  function guardSpend() {
    const s = deps.settings();
    if (deps.repo.monthSpendUsd() >= s.spendMonthlyCapUsd) throw new SpendCapReached(`Monthly cap $${s.spendMonthlyCapUsd} reached`);
  }

  function record(runId: number | null, purpose: string, model: string, usage: Anthropic.Usage, stopReason: string | null, webSearches = 0) {
    const p = deps.pricing[model]!;
    const cost =
      (usage.input_tokens * p.input +
        usage.output_tokens * p.output +
        (usage.cache_read_input_tokens ?? 0) * p.cacheRead +
        (usage.cache_creation_input_tokens ?? 0) * p.cacheWrite5m) / 1e6 +
      (webSearches * deps.pricing.webSearchPer1000) / 1000;
    deps.repo.insertLlmCall({ runId, model, purpose, usage, cost, stopReason, webSearches });
  }

  async function structured<S extends z.ZodTypeAny>(a: {
    runId: number; purpose: string; model: string; effort: "low" | "medium" | "high";
    system: Anthropic.TextBlockParam[]; user: string; schema: S; maxTokens?: number;
  }): Promise<z.infer<S>> {
    guardSpend();
    const res = await client.messages.parse({
      model: a.model,
      max_tokens: a.maxTokens ?? 16000,
      output_config: { effort: a.effort, format: zodOutputFormat(a.schema) },
      system: a.system,
      messages: [{ role: "user", content: a.user }],
    });
    record(a.runId, a.purpose, a.model, res.usage, res.stop_reason);
    if (res.stop_reason === "refusal") throw new ModelRefused(`${a.purpose}: model declined (${res.stop_details?.category ?? "unspecified"})`);
    if (res.stop_reason === "max_tokens") throw new Error(`${a.purpose}: output truncated (max_tokens)`);
    if (!res.parsed_output) throw new Error(`${a.purpose}: response did not match schema`);
    return res.parsed_output;
  }

  return { client, structured, record, guardSpend };
}
```

Notes for the implementer:
- `thinking` is omitted: on `claude-opus-5-5` and `claude-haiku-5-5` it runs adaptive by default; depth is controlled by `effort`. Do not send `budget_tokens` (400) or `temperature` (400).
- Structured outputs are not compatible with citations; the research step (§10.4 step 1) is a separate plain-text call.
- `SpendCapReached` → job status `spend_cap_reached` with the message shown on the card (brief §10 "stops generation, and says so").
- `ModelRefused` → `generation_failed` with the reason; Retry is offered.
- Refusal fallbacks: the research call (Opus) uses `client.beta.messages.create` with `betas: ["server-side-fallback-2026-07-01"]` and `fallbacks: "default"` so a policy decline is retried server-side on another model. Check whether `client.beta.messages.parse` accepts the same two fields in the installed SDK; if it does, add them to `structured()` for Opus calls too.

### 10.2 Cached ground-truth context (`llm/context.ts`)

Prompt caching is a prefix match. The system prompt is built in a fixed order so the ground truth is cached across the steps of one run and across jobs in the same lane:

```ts
export function groundTruthSystem(p: Profile, lanes: LaneKey[], include: { gold?: boolean; standards?: boolean; rubric?: boolean; template?: boolean }): Anthropic.TextBlockParam[] {
  const file = (f: LoadedFile) => `<file path="${f.relPath}">\n${f.text}\n</file>`;
  const blocks: string[] = [
    ROLE_PREAMBLE,                         // constant text, §16.1
    file(p.archetype),
    file(p.master),
    ...lanes.sort().map((k) => file(p.lanes[k])),  // sorted → stable prefix
  ];
  if (include.standards) blocks.push(file(p.standards));
  if (include.rubric) blocks.push(file(p.rubric));
  if (include.template) blocks.push(file(p.template));
  if (include.gold) blocks.push(...p.gold.map(file));
  return [{ type: "text", text: blocks.join("\n\n"), cache_control: { type: "ephemeral" } }];
}
```

No dates, job ids or JD text in the system blocks (they would break the cache). The JD and the job fields go in the user message. Verify cache hits in tests with recorded `usage.cache_read_input_tokens > 0` on the second call of a run.

The set of files placed in the system prompt **is** the set "actually opened in that run" for provenance (brief A.10). Their `relPath`s and hashes are written to `pipeline_runs.profile_hashes`.

### 10.3 Screening (`worker/screen.ts`) — model `model.screening`

```
1. lane      = classifyLane(rules.lanes, job.title, job.signals)                 [code]
2. seniority = seniorityTitleGate(rules.gates, job.title)                         [code]
   if failed → route removed (gate_failed), stop. No model call, cost $0.
3. flags     = codeSoftFlags(…)                                                   [code]
4. if job.jdText is empty and job.url: status_detail = "No JD text — open the job and paste it";
   screening continues from title/signals and the model is told so (Prompts.html jdBlock rule:
   never invent JD requirements). No web fetch during screening.
5. result    = llm.structured(ScreeningSchema, system = groundTruthSystem(profile, [primary, secondary]),
                              user = screeningPrompt(job, lane, settings))        [model]
6. verify    = verifyQuotes(result.evidence, loadedFiles)                         [code, §10.6]
7. fit       = computeFit(rules.scoring.fit, inputsFrom(result, verify))          [code]
8. route     = routeAfterScreening([seniority, ...result.gates], fit.total, thresholds)  [code]
9. persist gate_results, soft_flags (code + model), fit, lane; apply route:
     removed   → column removed, removal_reason, removal_detail = "GATE FAILED: <gate> — <line>" or "Fit <n>/100 below <floor>"
     queue     → processing_status needs_review_borderline
     generate  → processing_status awaiting_generation
```

`ScreeningSchema` (zod, in `shared/src/schemas.ts`):

```ts
export const ScreeningSchema = z.object({
  gates: z.array(z.object({
    gate: z.enum(["location", "experience_required", "work_authorization"]),
    passed: z.boolean(),
    evidenceLine: z.string().nullable().describe("Exact JD line, verbatim, that decides the gate. Null only if the JD is silent."),
  })).length(3),
  softFlags: z.array(z.object({ kind: z.enum(["single_person_ai_team", "research_only"]), detail: z.string() })),
  mustHaves: z.array(z.object({
    requirement: z.string(),
    label: z.enum(["Direct", "Transferable", "Unknown", "Missing"]),
    provingQuote: z.string().nullable().describe("Verbatim bullet from a <file> in the system prompt"),
    sourceFile: z.string().nullable().describe("The path attribute of that <file>"),
    gapNote: z.string(),
  })),
  responsibilities: z.enum(["building_shipping_ai", "mostly_building", "half_off_target", "mostly_off_target"]),
  titleLane: z.enum(["exact_target_role", "adjacent_engineering", "generic_engineering", "other"]),
  seniorityYoe: z.enum(["new_grad_0_2", "yoe_1_3", "yoe_2_4", "yoe_3_5"]),
  location: z.enum(["remote_us_or_target_metro", "hybrid_us", "onsite_us"]),
  salary: z.enum(["at_or_above_target", "between_floor_and_target", "unlisted", "below_floor"]),
  sponsorship: z.enum(["available_or_routine", "unstated"]),
  aiSignals: z.array(z.string()).describe("Named tools/models/systems in the JD, not the word AI"),
  justifications: z.object({
    capability: z.string(), responsibilities: z.string(), titleLane: z.string(),
    seniorityYoe: z.string(), logistics: z.string(), domainDepth: z.string(),
  }),
});
```

`salary` is overridden by code when the job has structured salary data (compare `salaryMax ?? salaryMin` with `settings.salaryTargetUsd` / `salaryFloorUsd`). Code is authoritative for anything it can compute.

### 10.4 Generation (`worker/generate.ts`) — model `model.generation`

Runs for `awaiting_generation` jobs (score ≥ cutoff, or Approved borderline). Mirrors Appendix A Phases 1–3. Every step persists its output before the next starts, so Retry resumes from the failed step.

| Step | What | Model call | Output persisted |
|---|---|---|---|
| `research` | Company research, 4–6 sentences, cited with links and dates; "could not verify" when true (A.4 step 1) | Opus + `web_search_20260209` (`max_uses: 5`), plain text, handle `pause_turn` by re-sending the assistant turn | `research` artifact (markdown) |
| `kit` | Gates (re-checked), evidence map, 2b-soft table, fit inputs, likelihood inputs, keyword map, reference block (A.4 steps 2–4) | `structured(KitSchema)` with ground truth (lanes, archetype, master) | `kit` JSON in run; kit markdown rendered by `render/kit.ts` |
| gate stop | If any kit gate fails → Removed with `GATE FAILED`, stop (A.2 stop condition) | — | — |
| `resume` | Pass A, Pass B (+ soft sweep), Pass C, Assemble → `.tex` + claim list (A.5) | `structured(ResumeSchema)` with ground truth + standards + template + gold | `.tex` v1; pass tables kept in the run record only (A.5: "chat only", never saved as files) |
| `audit` | Stage 0 truthfulness: code verification (§10.6) then model audit | `structured(AuditSchema)` | truthfulness PASS/FAIL |
| fix-truth | On FAIL: one fix call that removes/rewrites only the failing claims, then re-audit. Second FAIL → `needs_attention` | `structured(ResumeFixSchema)` | `.tex` v(n+1) |
| `compile` + `fit` | Draft compile, PAGE METRICS, overflow/underflow loop (§11) | `structured(FitEditSchema)` per iteration | `.pdf`, `.tex` |
| `score` | Rubric score in exact format; code sets `format` row from PAGE METRICS (§10.5) | `structured(ScorecardSchema)` with rubric + standards | scorecard |
| `autofix` | If total < threshold **or** impact < 14 **or** verbs < 9: one fix pass, recompile (§11), re-audit, re-score; print before and after | `structured(ResumeFixSchema)` + re-score | `.tex`, `.pdf`, scorecard |
| `finalize` | If Stage 0 PASS and total ≥ threshold: column `to_apply`, status `ready`. Else status `needs_attention` (card stays in Queue, shows the scorecard and why). Delete build junk. | — | job row |

`KitSchema` (abridged; full in `shared/src/schemas.ts`):

```ts
export const KitSchema = z.object({
  gates: ScreeningSchema.shape.gates,
  evidence: ScreeningSchema.shape.mustHaves,
  softAsks: z.array(z.object({
    ask: z.string(), label: z.enum(["Direct", "Transferable", "Missing"]),
    provingQuote: z.string().nullable(), sourceFile: z.string().nullable(), resumeSurface: z.string().nullable(),
  })),
  fitInputs: ScreeningSchema.omit({ gates: true, mustHaves: true, softFlags: true }),
  likelihood: z.object({
    seniority: z.enum(["in_band", "slight_stretch", "clear_stretch"]),
    competition: z.enum(["niche_under_7d", "mid_or_7_21d", "bigtech_or_21d_plus"]),
    coverageGapClosable: z.boolean(),
  }),
  keywords: z.array(z.object({
    keyword: z.string(), group: z.string().nullable(), tier: z.enum(["must", "bonus"]),
    covered: z.boolean(), provingQuote: z.string().nullable(), sourceFile: z.string().nullable(),
  })).min(15).max(40),
  phrasingSwaps: z.array(z.object({ keyword: z.string(), before: z.string(), after: z.string(), sourceFile: z.string() })),
  cannotCover: z.array(z.string()),
  proofLinks: z.array(z.object({ claim: z.string(), url: z.string().nullable(), note: z.string() })).length(3),
  outreachHook: z.string(),
  pitch60s: z.string(),
});
```

`warmPath` is **not** asked of the model; it comes from contacts (§9.4). Coverage % is computed by `mustHaveCoveragePct` (§7.9), not taken from the model.

`ResumeSchema`:

```ts
export const ResumeSchema = z.object({
  passA: z.array(z.object({ original: z.string(), rewritten: z.string(), keywordsInjected: z.array(z.string()), sourceFile: z.string() })),
  passB: z.array(z.object({ candidate: z.string(), adds: z.string(), earnsSpace: z.boolean(), sourceFile: z.string() })),
  passC: z.object({ quantDensity: z.string(), outcomeChaining: z.string(), themeLeads: z.string(), adjustments: z.array(z.string()) }),
  sectionOrder: z.array(z.enum(["EDUCATION", "EXPERIENCE", "PROJECTS", "PUBLICATION", "SKILLS"])),
  tex: z.string().describe("Complete .tex document. Preamble copied byte-for-byte from the template."),
  claims: z.array(z.object({
    resumeText: z.string().describe("The bullet / line as it appears in the resume"),
    sourceQuote: z.string().describe("Verbatim text from a ground-truth <file> it is based on"),
    sourceFile: z.string(),
  })),
});
```

### 10.5 Scorecard rendering (`render/scorecard.ts`)

The model returns numbers and lists; code prints the rubric's required format exactly (dot leaders to column 37, as in `Resume_Scoring_Rubric.md`).

```ts
const leader = (label: string) => `${label} ${".".repeat(Math.max(3, 35 - label.length))} `;

export function renderScorecard(company: string, role: string, s: Scorecard, metrics: FillReport, threshold: number): string {
  const row = (label: string, pts: number, max: number, note = "") =>
    `${leader(label)}${pts} / ${max}${note ? `   (${note})` : ""}`;
  const total = s.criteria.reduce((a, c) => a + c.points, 0);
  const action = s.truthfulness !== "PASS" ? "DO NOT SEND" : total >= threshold ? "SEND" : total >= 70 ? "FIX" : "REWORK";
  return [
    `RESUME SCORECARD — ${company} / ${role}`,
    "",
    `${leader("Truthfulness")}${s.truthfulness === "PASS" ? "PASS" : `FAIL — ${s.truthfulnessDetail}`}`,
    row("ATS parsability & keywords", s.ats, 30, `keyword match ${s.keywordMatchPct}%`),
    row("Evidence & quantification", s.evidence, 20),
    row("Impact & XYZ structure", s.impact, 15),
    row("Relevance ordering", s.relevance, 15),
    row("Verb & language quality", s.verbs, 10),
    row("Format discipline", s.format, 10, `${metrics.pages} page, ~${Math.round(metrics.fill * 100)}% via PAGE METRICS`),
    `${" ".repeat(37)}---------`,
    `${leader("TOTAL")}${total} / 100   -> ${action}`,
    "",
    "Still uncovered must-haves from the JD:",
    ...(s.uncovered.length ? s.uncovered.map((u) => `- ${u}  (no verified evidence exists; do not fabricate)`) : ["- none"]),
    "",
    "Transferable soft gaps:",
    ...s.softSurfaced.map((x) => `- ${x}  (surfaced)`),
    ...s.softUnsourced.map((x) => `- ${x}  (still unsourced)`),
    "",
    `Weakest criterion: ${s.weakest}. ${s.weakestNote}`,
  ].join("\n") + "\n";
}
```

The `format` row is computed by code from PAGE METRICS and the compile result, overriding the model:

| Condition | Points |
|---|---|
| pages > 1, or overflow, or font/margins below floor | 1 |
| underflow > 0.75 in, or a broken link | 4 |
| 1 page, fill 85–94% | 7 |
| 1 page, fill ≥ 95%, no overflow, links OK | 10 |

When an auto-fix ran, the saved scorecard contains the "before" scorecard, a line `--- after auto-fix ---`, then the "after" scorecard (A.5 "printing before and after").

### 10.6 Quote verification (`shared/src/verify.ts`, literal)

```ts
const normalise = (s: string) =>
  s.normalize("NFKC")
    .replace(/[\u2018\u2019]/g, "'").replace(/[\u201C\u201D]/g, '"')
    .replace(/[\u2013\u2014]/g, "-")
    .replace(/^\s*[-*•◦]\s*/gm, "")       // list markers
    .replace(/\*\*|__|`/g, "")             // markdown emphasis
    .replace(/\s+/g, " ")
    .trim()
    .toLowerCase();

export type QuoteCheck = { ok: boolean; file: string | null };

export function verifyQuote(quote: string | null, sourceFile: string | null, files: Map<string, string>): QuoteCheck {
  if (!quote || quote.trim().length < 12) return { ok: false, file: null };
  const q = normalise(quote);
  if (sourceFile && files.has(sourceFile) && normalise(files.get(sourceFile)!).includes(q)) return { ok: true, file: sourceFile };
  for (const [path, text] of files) if (normalise(text).includes(q)) return { ok: true, file: path };
  return { ok: false, file: null };
}
```

`files` contains only the ground-truth files loaded into this run (Master + matched lane files). **Gold resumes and the template are excluded** — they are not sources of fact (A.10).

Effects:
- Evidence map / keyword map: a `Direct` or `Transferable` label with a quote that fails → relabelled `Unknown` with gap note `"quote not found in ground truth"`; a COVERED keyword that fails → `MISSING`.
- Resume claims: any claim whose `sourceQuote` fails → truthfulness FAIL with `FAIL — <resumeText> (no matching line in ground truth)`.
- Numbers: every number in a claim's `resumeText` (regex `/~?\d[\d,.]*\s*%?/g`) must appear in its verified `sourceQuote` with the same value and the same `~` prefix. Otherwise FAIL ("rounded up" / "lost its ~", rubric Stage 0).
- Then the model audit (`AuditSchema`) checks the rest of Stage 0 that code cannot: scope inflation, stretched dates, a permanently removed bullet reappearing, PUBLICATION eligibility, GPA rules, skills not in ground truth. Code FAIL and model FAIL are both FAIL (fail closed).

---

## 11. LaTeX compile and page-fit loop

### 11.1 Compile (`latex/compile.ts`, literal)

```ts
import { spawn } from "node:child_process";
import { readFileSync, existsSync } from "node:fs";
import path from "node:path";

export type CompileResult = { ok: boolean; pdfPath: string | null; log: string; errors: string[]; pages: number | null };

export function compileTex(texPath: string, latexBin: string, jobName?: string): Promise<CompileResult> {
  const dir = path.dirname(texPath);
  const name = jobName ?? path.basename(texPath, ".tex");
  const args = ["-interaction=nonstopmode", "-halt-on-error", "-file-line-error", "-no-shell-escape", `-jobname=${name}`, path.basename(texPath)];
  const once = () =>
    new Promise<void>((resolve, reject) => {
      const p = spawn(latexBin, args, { cwd: dir, windowsHide: true });
      const timer = setTimeout(() => { p.kill(); reject(new Error("pdflatex timed out after 60s")); }, 60_000);
      p.on("error", reject);
      p.on("close", () => { clearTimeout(timer); resolve(); });
    });
  return (async () => {
    await once();
    let log = readLog(dir, name);
    if (/Rerun to get|Label\(s\) may have changed/.test(log)) { await once(); log = readLog(dir, name); }
    const errors = [...log.matchAll(/^(.*Undefined control sequence.*|! LaTeX Error:.*|! .*)$/gm)].map((m) => m[1]!.trim());
    const pdf = path.join(dir, `${name}.pdf`);
    const pages = /Output written on .*?\((\d+) pages?/.exec(log)?.[1];
    return { ok: errors.length === 0 && existsSync(pdf), pdfPath: existsSync(pdf) ? pdf : null, log, errors, pages: pages ? Number(pages) : null };
  })();
}

const readLog = (dir: string, name: string) => {
  const p = path.join(dir, `${name}.log`);
  return existsSync(p) ? readFileSync(p, "latin1") : "";
};
```

"A PDF existing is not evidence of success" (A.6): `ok` requires zero error lines.

### 11.2 Static checks before compiling (`latex/check.ts`)

Run on every `.tex` the model or the user produces, before `pdflatex`:

1. The preamble (everything before `\begin{document}`) equals the template's preamble after whitespace normalisation. If not → reject the edit with "preamble changed" (template untouched, A.7/rubric format row). Exception: the user's manual edit may change it only after confirming a warning in the editor.
2. No `\usepackage{enumitem|titlesec|array|tabularx}` (TinyTeX-safe).
3. Contains the `PAGE METRICS` `\typeout` line.
4. No `---` outside comments (em-dash rule, A.5).
5. No `\fontsize` other than the template's `9pt`, no `geometry` margins below `0.3in`.
6. Every `\itemize` block under an entry has 2–5 `\item`s (floor rule).

### 11.3 PAGE METRICS (`shared/src/pageMetrics.ts`, literal)

```ts
export type FillReport = {
  pagetotalPt: number; pagegoalPt: number; pages: number;
  overflow: boolean; fill: number; bottomWhitespaceIn: number; underflow: boolean;
};

const MAXDIMEN_PT = 16383.99;

export function parsePageMetrics(log: string, pages: number | null, underflowInches = 0.75): FillReport | null {
  const m = /=== PAGE METRICS: pagetotal=([\d.]+)pt, pagegoal=([\d.]+)pt ===/.exec(log);
  if (!m) return null;
  const total = Number(m[1]);
  let goal = Number(m[2]);
  const p = pages ?? 1;
  // \pagegoal is \maxdimen when the last page is empty at \AtEndDocument; treat as overflow onto that page.
  if (goal >= MAXDIMEN_PT) goal = total;
  const overflow = total > goal || p > 1;
  const fill = Math.min(total, goal) / goal;
  const bottomWhitespaceIn = Math.max(0, goal - total) / 72;
  return { pagetotalPt: total, pagegoalPt: goal, pages: p, overflow, fill, bottomWhitespaceIn, underflow: !overflow && bottomWhitespaceIn > underflowInches };
}
```

Formulas are exactly A.6: overflow = `pagetotal > pagegoal` (even if the PDF reports 1 page); fill% = `min(pagetotal, pagegoal) / pagegoal`; whitespace = `max(0, pagegoal − pagetotal) / 72`. Note: TeX `pt` is 1/72.27 in; A.6 divides by 72 and this code keeps that to match the existing scorecards.

### 11.4 Fit loop (`latex/fit.ts`)

```
draft:  compile current tex as {stem}_Resume_draft → record FillReport (pages, fill%, overflow, whitespace)
loop i = 1..maxFitIterations (6):
  if compile errors: ask model for a syntax-only fix (FitEditSchema.kind = "syntax"); verify that the
                     text content (tex with commands stripped) is unchanged; recompile; continue
  if overflow:   action order —
                   1. drop settings.optionalOldestEntryLabel entry if present
                   2. remove the lowest-relevance bullet (per keyword map / evidence map)
                   3. tighten the wordiest bullet
                 floor rule: an entry left with 1 bullet is removed entirely
  else if underflow (> 0.75in):
                   1. add the optional oldest entry if absent
                   2. add the next most relevant verified bullet from the lane file(s)
                   3. lengthen a thin bullet (from the same source line)
                   4. expand the skills line
                   5. add the certifications line
  else if fill >= 0.95 and not overflow: stop — success
  model returns FitEditSchema { action, tex, addedOrRemoved: [{ text, sourceQuote, sourceFile }] }
  code: static checks (§11.2); every added line passes verifyQuote; recompile
if not success after 6 iterations → needs_attention ("could not reach 95–100% fill: <last report>")
final: compile as {stem}_Resume → {stem}_Resume.pdf
cleanup: delete *.aux, *.log, *.out, *_draft.pdf, *_tailoring_passes.md in the job folder
if content changed during fitting: re-run audit (code part) and re-score the format row
```

The model is never allowed to change fonts, margins, or the preamble to fit (checked in §11.2), and never adds a line that does not verify against ground truth.

### 11.5 Manual edit flow (FR-12, FR-14)

`PUT /jobs/:id/resume { tex, baseVersion }`:
1. 409 if `baseVersion` ≠ current tex version.
2. Static checks (§11.2). Return warnings; preamble change requires `confirmPreamble: true`.
3. Save as tex v(n+1), `origin = manual_edit`. Move the previous four files to `.versions/`.
4. Compile; parse metrics.
5. Re-run Stage 0: code verification needs claims; for manual edits, code extracts every `\item` and entry line from the tex, and for each line runs `verifyQuote` against ground truth with a fuzzy fallback (≥ 0.85 token overlap with one ground-truth line), then the model audit runs on the whole tex. Lines that fail are listed on the scorecard.
6. Re-score (model) + format row (code). Save scorecard v(n+1).
7. If the new score < threshold or truthfulness FAIL: the card stays in To Apply but shows a red banner "Edited resume: 82/100 — below 85" / "Truthfulness FAIL — <claim>". (The user is in control; the card is not demoted.)

### 11.6 Verifying the toolchain (do this before Phase 3)

```bash
pnpm --filter @career-os/service exec tsx src/latex/verify-toolchain.ts
```

The script copies `profile/rules/Resume_Template.tex` into a temp folder, compiles it with `LATEX_BIN`, prints the `pdflatex --version` first line, page count and the parsed `FillReport`, and exits non-zero if the `PAGE METRICS` line is missing or compile errors exist (brief B.3).

---

## 12. Browser extension (`extension/`)

### 12.1 Layout

```
extension/
├── public/manifest.json
├── vite.config.ts
├── src/
│   ├── background.ts             # service worker: message router → service API
│   ├── api.ts                    # fetch wrapper with token from chrome.storage.local
│   ├── content/
│   │   ├── index.ts              # picks the extractor by hostname, answers "extract" messages
│   │   ├── linkedin.ts
│   │   ├── greenhouse.ts
│   │   ├── lever.ts
│   │   ├── ashby.ts
│   │   └── jsonld.ts             # generic JobPosting extractor (Workday and fallback)
│   ├── popup/{index.html, main.tsx, Popup.tsx}
│   ├── board/{index.html, main.tsx, App.tsx, Board.tsx, Card.tsx, Detail.tsx, ResumeEditor.tsx, Funnel.tsx, Settings.tsx}
│   └── options/{index.html, main.tsx}   # paste service token, service port
```

### 12.2 `public/manifest.json` (literal)

```json
{
  "manifest_version": 3,
  "name": "career-OS Job Tracker",
  "version": "0.1.0",
  "description": "Capture job postings into a local board. Data stays on this machine.",
  "action": { "default_popup": "src/popup/index.html", "default_title": "Save job" },
  "background": { "service_worker": "background.js", "type": "module" },
  "options_page": "src/options/index.html",
  "permissions": ["storage", "activeTab", "scripting"],
  "host_permissions": ["http://127.0.0.1:4317/*"],
  "content_scripts": [
    {
      "matches": [
        "https://www.linkedin.com/jobs/*",
        "https://boards.greenhouse.io/*",
        "https://job-boards.greenhouse.io/*",
        "https://jobs.lever.co/*",
        "https://jobs.ashbyhq.com/*"
      ],
      "js": ["content.js"],
      "run_at": "document_idle"
    }
  ],
  "content_security_policy": {
    "extension_pages": "script-src 'self'; object-src 'self'; connect-src http://127.0.0.1:4317; frame-src blob:"
  }
}
```

Other sites (Workday, company career pages): the popup injects `content.js` on demand via `chrome.scripting.executeScript` using `activeTab` (user-initiated, one page; no bulk scraping — brief §10). The JSON-LD extractor then runs.

### 12.3 `vite.config.ts` (literal)

```ts
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import { resolve } from "node:path";

export default defineConfig({
  plugins: [react()],
  build: {
    outDir: "dist",
    emptyOutDir: true,
    rollupOptions: {
      input: {
        popup: resolve(__dirname, "src/popup/index.html"),
        board: resolve(__dirname, "src/board/index.html"),
        options: resolve(__dirname, "src/options/index.html"),
        background: resolve(__dirname, "src/background.ts"),
        content: resolve(__dirname, "src/content/index.ts"),
      },
      output: {
        entryFileNames: (c) => (c.name === "background" || c.name === "content" ? "[name].js" : "assets/[name]-[hash].js"),
        // content scripts cannot import chunks: keep content self-contained
        manualChunks: (id) => (id.includes("src/content/") ? "content" : undefined),
      },
    },
  },
});
```

`vite.config.ts` is evaluated by Node as CommonJS-compatible config, where `__dirname` is defined by Vite's config loader. If the build reports `__dirname is not defined`, replace it with `fileURLToPath(new URL(".", import.meta.url))`.

Content scripts must not import code chunks. If Rollup still splits shared code into `content`, build the content script in a second Vite pass with `build.lib` (`formats: ["iife"]`) and add it to the `build` script: `vite build && vite build -c vite.content.config.ts`.

### 12.4 Extractors (literal)

`content/jsonld.ts` — used by every extractor first, then site-specific DOM fills gaps:

```ts
import type { JobDraft } from "@career-os/shared";

type Partial = Omit<JobDraft, "source"> & { source?: JobDraft["source"] };

export function fromJsonLd(doc: Document): Partial | null {
  for (const s of doc.querySelectorAll<HTMLScriptElement>('script[type="application/ld+json"]')) {
    let data: unknown;
    try { data = JSON.parse(s.textContent ?? ""); } catch { continue; }
    const items = Array.isArray(data) ? data : [data, ...(((data as any)?.["@graph"] as unknown[]) ?? [])];
    const jp = items.find((x: any) => x?.["@type"] === "JobPosting") as any;
    if (!jp) continue;
    const loc = [jp.jobLocation].flat()[0]?.address ?? {};
    const salary = jp.baseSalary?.value ?? {};
    const tmp = doc.createElement("div");
    tmp.innerHTML = String(jp.description ?? "");
    return {
      title: String(jp.title ?? "").trim(),
      company: String(jp.hiringOrganization?.name ?? "").trim(),
      location: [loc.addressLocality, loc.addressRegion, loc.addressCountry].filter(Boolean).join(", "),
      workMode: jp.jobLocationType === "TELECOMMUTE" ? "remote" : "unknown",
      url: location.href,
      jdText: (tmp.innerText || tmp.textContent || "").trim(),
      salaryMin: num(salary.minValue ?? salary.value),
      salaryMax: num(salary.maxValue ?? salary.value),
      salaryCurrency: jp.baseSalary?.currency ?? null,
      postedAt: jp.datePosted ? new Date(jp.datePosted).toISOString() : null,
      signals: [jp.skills, jp.occupationalCategory].flat().filter(Boolean).join(", "),
      employmentType: [jp.employmentType].flat().filter(Boolean).join(", "),
    };
  }
  return null;
}

const num = (v: unknown) => {
  const n = typeof v === "number" ? v : Number(String(v ?? "").replace(/[^\d.]/g, ""));
  return Number.isFinite(n) && n > 0 ? Math.round(n) : null;
};
```

`content/linkedin.ts` — LinkedIn job pages rarely expose JSON-LD to logged-in users, so read the DOM. Selectors change often; keep them in one table and fall back gracefully (every field is editable in the popup, FR-3).

```ts
import type { JobDraft } from "@career-os/shared";

const SEL = {
  title: [".job-details-jobs-unified-top-card__job-title h1", ".jobs-unified-top-card__job-title", "h1.t-24"],
  company: [".job-details-jobs-unified-top-card__company-name a", ".job-details-jobs-unified-top-card__company-name", ".jobs-unified-top-card__company-name"],
  meta: [".job-details-jobs-unified-top-card__primary-description-container", ".job-details-jobs-unified-top-card__tertiary-description-container"],
  workplace: [".job-details-preferences-and-skills", ".job-details-jobs-unified-top-card__job-insight"],
  description: ["#job-details", ".jobs-description__content", ".jobs-box__html-content"],
};

const first = (sels: string[]) => {
  for (const s of sels) { const el = document.querySelector<HTMLElement>(s); if (el?.innerText.trim()) return el.innerText.trim(); }
  return "";
};

export function extractLinkedIn(): JobDraft {
  const id = new URL(location.href).searchParams.get("currentJobId") ?? /\/jobs\/view\/(\d+)/.exec(location.pathname)?.[1] ?? "";
  const meta = first(SEL.meta);                       // e.g. "City, ST · 3 days ago · 100 applicants"
  const [loc = "", ago = ""] = meta.split("·").map((s) => s.trim());
  const wp = first(SEL.workplace).toLowerCase();
  return {
    title: first(SEL.title),
    company: first(SEL.company),
    location: loc,
    workMode: wp.includes("remote") ? "remote" : wp.includes("hybrid") ? "hybrid" : wp.includes("on-site") ? "onsite" : "unknown",
    url: id ? `https://www.linkedin.com/jobs/view/${id}/` : location.href,
    jdText: first(SEL.description),
    salaryMin: null, salaryMax: null, salaryCurrency: null,
    postedAt: relativeToIso(ago),
    signals: "",
    source: "linkedin",
    employmentType: /contract|part-time|internship/i.exec(wp)?.[0] ?? "",
  };
}

// "3 days ago", "1 week ago", "5 hours ago" → ISO; null if unparseable (user can enter it, FR-3)
export function relativeToIso(s: string, now = new Date()): string | null {
  const m = /(\d+)\s+(minute|hour|day|week|month)s?\s+ago/i.exec(s);
  if (!m) return null;
  const ms = { minute: 6e4, hour: 3.6e6, day: 8.64e7, week: 6.048e8, month: 2.592e9 }[m[2]!.toLowerCase() as "day"];
  return new Date(now.getTime() - Number(m[1]) * ms).toISOString();
}
```

Salary on LinkedIn: parse `$120K/yr - $150K/yr` from the workplace/insight text with `/\$([\d,.]+)K?(?:\/yr)?\s*[-–]\s*\$([\d,.]+)K?/`, multiplying by 1000 when `K` is present.

`greenhouse.ts`, `lever.ts`, `ashby.ts`: call `fromJsonLd(document)` first (all three usually publish `JobPosting`), then fill gaps:
- Greenhouse: title `h1.app-title` or `h1`, company `.company-name`, location `.location`, JD `#content` or `.job__description`.
- Lever: title `.posting-headline h2`, location `.posting-categories .location`, work mode `.posting-categories .workplaceTypes`, JD `[data-qa="job-description"]` + `.section-wrapper` lists. Company from the URL path segment.
- Ashby: everything from JSON-LD; JD fallback `[class*="_descriptionText"]`.
Each sets `source` accordingly. Workday and unknown sites: `fromJsonLd` with `source: "jsonld"` (or `"workday"` when the host ends in `myworkdayjobs.com`), else an empty draft with `url` and `title = document.title` for manual completion.

### 12.5 Capture flow (popup)

1. Popup opens → `chrome.tabs.sendMessage(tabId, { type: "extract" })`. If no content script answers, inject it with `chrome.scripting.executeScript({ target: { tabId }, files: ["content.js"] })` and retry.
2. Show a form prefilled with the draft. Required fields highlighted if empty (title, company). Posted date/time is a `datetime-local` input (FR-3).
3. "Save to Queue" → background → `POST /jobs`. On `409` show "Already on your board: {title} @ {company} ({column})" with **Open card** and **Save anyway** (`force: true`) (FR-5).
4. Success → "Saved. Screening will start automatically." with an **Open board** link (`chrome.runtime.getURL("src/board/index.html")`).
5. **Add contact** button on the popup when on a LinkedIn profile page (`/in/…`): prefill name and headline from the page, pick the job from a dropdown of recent jobs (FR-8).

Target: under 10 seconds, at most one manual field (brief §11).

### 12.6 Board UI

- Seven columns in order (§7.1). Native HTML5 drag-and-drop; a drop is validated with `canMove` (§7.8) before calling `POST /jobs/:id/move`. Disallowed drops snap back with a tooltip.
- Dropping onto **Rejected** opens a small dialog: "Rejected from {previous column} → recorded as `rejected_after_screen`" (derived, not chosen) + optional note (FR-17).
- **Close…** action on Applied/Screening/Interview cards: choose accepted / withdrew / closed for business needs (D9). Closed cards move to the Archive drawer.
- Card shows: title, company, location chip, processing status chip, fit score (colour by band), soft-flag icons, verdict, resume score, contact count. Borderline cards show **Approve** and **Remove** buttons (FR-18a). Failed statuses show **Retry** and the `status_detail`.
- Header: counts per column, "Borderline awaiting: N" (brief §11), month spend vs cap.
- Detail view (FR-10/11): tabs — Overview (job fields, editable; JD), Screening (gates, flags, fit breakdown table with justifications), Kit (rendered markdown), Resume (PDF preview + editor + scorecard), Contacts, History (stage events with timestamps and reasons).
- PDF preview: fetch `GET /jobs/:id/artifacts/pdf` with the token, `URL.createObjectURL(blob)`, show in `<iframe src={blobUrl}>` (allowed by `frame-src blob:`). Download button uses the same blob with `download="{stem}_Resume.pdf"` (FR-13).
- Resume editor (D8): `<textarea>` with monospace font, line numbers via CSS counter, **Recompile & re-score** button → `PUT /jobs/:id/resume`. Shows static-check warnings and the new scorecard. Regenerate (whole / section) asks for confirmation when the current version is a manual edit (FR-15).
- Funnel page (FR-19/20): stage bars with conversion %, three rejection outcomes side by side, Removed by reason, Closed outcomes; filters for date range, source, lane, company.
- Settings page: thresholds, models, effort, spend cap (§8 defaults), "Profile status" from `/health`.

### 12.7 `api.ts` (literal)

```ts
const base = async () => {
  const { port = 4317, token = "" } = await chrome.storage.local.get(["port", "token"]);
  return { url: `http://127.0.0.1:${port}`, token: String(token) };
};

export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  const { url, token } = await base();
  const res = await fetch(url + path, {
    ...init,
    headers: { "content-type": "application/json", authorization: `Bearer ${token}`, ...(init.headers ?? {}) },
  });
  if (res.status === 401) throw new Error("Service token missing or wrong — open the extension Options page.");
  if (!res.ok && res.status !== 409) throw new Error(`${res.status}: ${await res.text()}`);
  return (await res.json()) as T;
}
```

If the service is not running, `fetch` rejects; the popup shows "Local service is not running. Start it with `pnpm dev:service`." and keeps the draft in `chrome.storage.session` so nothing typed is lost.

---

## 13. Testing

Vitest in every package. No live model calls in tests.

| Area | Tests | Data |
|---|---|---|
| `shared` | lanes (golden table §7.3), seniority gate (each term; "Sr. Engineer" fails; "Leadership Development Engineer" **passes** because the regex uses word boundaries, which is narrower than the archetype's "title contains Lead" — confirm this reading in ADR 0008), soft flags, fit arithmetic (missing cap, rounding), likelihood bands and verdict order, routing at 49/50/59/60, gate bypass, rejection derivation from each column, OR-group coverage, slug/stem, dedupe URL normalisation, PAGE METRICS parse (normal, overflow, maxdimen goal, missing line), `verifyQuote` (curly quotes, bullets, markdown, tilde numbers) | inline synthetic strings |
| `service` db | migrations apply on empty db; stage events written on every move; reopened rejection keeps event | temp sqlite file |
| `service` pipeline | screening and generation with a **stub LLM** that returns recorded JSON fixtures; spend cap → `spend_cap_reached`; refusal → `generation_failed`; crash mid-run → restart marks failed + Retry resumes from step | `service/test/fixtures/` synthetic profile (fake person "Alex Example", fake employers "Acme Robotics", "Globex Labs") and synthetic JDs |
| `service` latex | compile a synthetic `.tex` built from a synthetic template; skipped automatically when `LATEX_BIN` is unset (`test.skipIf`) | fixtures |
| `extension` | extractors against saved **synthetic** HTML pages (hand-written, not real postings) in jsdom; popup duplicate flow with mocked `api` | fixtures |

Golden cases (must exist as named tests):

1. Title "Senior ML Engineer" → seniority gate fails in code → Removed with `GATE FAILED: seniority_title — Senior ML Engineer`; zero LLM calls.
2. Fit 49 → Removed, reason `low_score`.
3. Fit 50 → Queue, `needs_review_borderline`, no generation run created.
4. Fit 59 → same as 50.
5. Fit 60 → `awaiting_generation`.
6. Approve on a 55 card → `awaiting_generation`; Remove on a 55 card → Removed with reason `manual_borderline`.
7. Applied → Rejected ⇒ `rejected_direct`; Screening → Rejected ⇒ `rejected_after_screen`; Interview → Rejected ⇒ `rejected_after_interview`.
8. Rejected card reopened to Screening, then rejected again from Interview → two rejection events; funnel counts both outcomes.
9. Resume claim with a number not in its source quote → truthfulness FAIL; card never reaches To Apply.
10. Score 82 after one auto-fix → `needs_attention`, stays in Queue.
11. Duplicate URL with tracking params → 409.
12. Manual edit that drops score below 85 → stays in To Apply with banner; scorecard version incremented.

Fixture rule: fixtures are written by hand or generated from the synthetic profile. Never record fixtures from runs over the real `profile/` (they would contain personal data).

---

## 14. Phases, tasks and acceptance

Each phase ends with `pnpm typecheck && pnpm test` green and one commit per task.

### Phase 0 — Foundation (½ day)

| # | Task | Done when |
|---|---|---|
| 0.1 | Root files §4.1, workspace packages with empty `src/index.ts`, install §4.2 | `pnpm -r build` succeeds |
| 0.2 | `rules/*.json` + `rules/profile-settings.template.json` + zod schemas in `shared/src/rules.ts` | `pnpm check:profile` validates rules (profile may be missing) |
| 0.3 | `scripts/import-twin.mjs`; user runs it; user updates stale archetype lines; fills `profile/settings.json` | `pnpm check:profile` passes; `git status` shows nothing under `profile/` except README |
| 0.4 | ADRs 0001–0008 from §2 / §7.6 | files exist with Status `Accepted` after user review |
| 0.5 | Install TinyTeX (user), set `LATEX_BIN`, run §11.6 | template compiles; PAGE METRICS parsed |

### Phase 1 — Capture & board (FR-1…FR-8, FR-16…FR-18) (3–4 days)

| # | Task | Done when |
|---|---|---|
| 1.1 | `shared`: types, schemas, board, slug, dedupe + tests | golden 7, 8, 11 pass |
| 1.2 | `service`: db, migrations, repo, server, auth, jobs/contacts/move endpoints, funnel stub | API tests pass; `curl /health` OK |
| 1.3 | `extension`: manifest, background, api, options page | token saved; health shown |
| 1.4 | Extractors (JSON-LD, LinkedIn, Greenhouse, Lever, Ashby) + tests | synthetic page fixtures pass |
| 1.5 | Popup capture flow incl. duplicate warning and manual add | manual add with no page works (FR-4) |
| 1.6 | Board, detail (Overview/History/Contacts), drag-and-drop with rules, rejection dialog, Close… | moving a card writes a stage event; Removed restore works |

### Phase 2 — Auto-screening (FR §7.3) (2–3 days)

| # | Task | Done when |
|---|---|---|
| 2.1 | `shared`: lanes, gates, fit, routing, keywords, verify + tests | golden 1–6 pass; lane table passes |
| 2.2 | `service`: llm client, spend tracking, cached context, screening step, worker loop | stub-LLM screening test passes; restart recovery test passes |
| 2.3 | Board: status chips, fit breakdown tab, Approve/Remove, Retry, borderline count | manual check with 3 real jobs (cost shown < $0.05 total) |

### Phase 3 — Application generation (FR §7.4) (4–5 days)

| # | Task | Done when |
|---|---|---|
| 3.1 | Research step (web search, pause_turn handling) | research markdown with links and dates |
| 3.2 | Kit step + `render/kit.ts` (sections in A.4 order, ending with the 3-line summary) | kit file written in the job folder |
| 3.3 | Resume step + static checks + quote/number verification + model audit | golden 9 passes |
| 3.4 | LaTeX compile + fit loop + cleanup | synthetic resume reaches ≥95% fill; only 4 files remain |
| 3.5 | Scoring + scorecard render + auto-fix + finalize | golden 10 passes; scorecard text matches rubric format |
| 3.6 | Likelihood + verdict on card; contacts → warm path recompute | changing a contact to `replied` changes likelihood without a model call |

### Phase 4 — Resume review (FR-10…FR-15) (2 days)

| # | Task | Done when |
|---|---|---|
| 4.1 | PDF preview + download | download is the current version |
| 4.2 | Editor + `PUT /resume` + re-audit + re-score + versions | golden 12 passes |
| 4.3 | Regenerate whole/section with overwrite confirmation | manual edit never overwritten without confirm |

### Phase 5 — Funnel & polish (FR-19, FR-20, §7.8) (2 days)

| # | Task | Done when |
|---|---|---|
| 5.1 | Funnel endpoint + page + filters | counts match a seeded synthetic db |
| 5.2 | Settings page, spend page, spend cap behaviour | cap at $0 pauses new runs with a visible reason |
| 5.3 | Archive drawer for Closed cards | |

### v1 done (brief §14)

Open a LinkedIn job → Save → walk away → the card is either in **To Apply** with a ≥85, truthful, one-page resume that can be edited and downloaded, or in **Removed** with the exact reason. The funnel shows the three rejection outcomes separately. Nothing was submitted.

---

## 15. Risks and mitigations

| Risk | Mitigation |
|---|---|
| LinkedIn DOM changes break capture | Selector table in one file; every field editable; JSON-LD first; extractor tests on fixtures flag breakage quickly |
| Model invents a proving quote | Verbatim verification (§10.6) downgrades or fails; fail closed |
| Model changes the preamble or shrinks fonts to fit | Static checks (§11.2) reject the edit before compile |
| Cost overrun | Per-call cost recorded; monthly cap checked before every call; Haiku for screening; seniority gate costs $0 |
| `profile/` accidentally committed | `.gitignore` + a `pre-commit` check (Phase 0): `git diff --cached --name-only | grep '^profile/' | grep -v README.md` fails the commit |
| Rules prose (profile) and rules JSON drift | `pnpm check:profile` prints both; ADR required to change `rules/*.json` |
| Stale archetype (graduation, work authorisation) | Import script prints the reminder; screening prompt includes `settings.workAuthorization.notes` verbatim so the user controls the current facts |
| `pdflatex` missing | `/health` shows it; generation step fails with "pdflatex not found — set LATEX_BIN" and Retry |

---

## 16. Appendix: prompt templates

Prompts live in `service/src/prompts/*.ts` as functions returning strings. They contain **instructions only** — no personal facts, names, employers, project names or numbers. Anything personal comes from `profile/` (files in the system prompt, or `profile/settings.json` values interpolated at run time). The wording below is ported from Prompts.html with the personal specifics replaced by settings.

### 16.1 Shared preamble (`ROLE_PREAMBLE`, first system block)

```
You are the application engine for one candidate's job search.
The <file> blocks below are the ONLY allowed source of facts about the candidate. Never invent or inflate beyond them.
When you quote a proving bullet, copy it character-for-character from one <file> and give that file's path attribute.
A label or keyword with no verbatim quote is invalid. Saying "I cannot prove this" is a correct answer.
The rules files (candidate_archetype.md, Resume_Standards.md, Resume_Scoring_Rubric.md) define how to judge and write. Follow them exactly.
Resume_Template.tex is FORMATTING ONLY. Never take content from it. Gold resumes are calibration only, never a source of facts.
```

### 16.2 Screening (`prompts/screening.ts`)

```ts
export const screeningPrompt = (j: Job, lane: LaneResult, s: ProfileSettings, laneLabel: (k: LaneKey) => string) => `
Screen this role against candidate_archetype.md Stages 1–3. Return only the requested JSON.

ROLE: ${j.title} at ${j.company}
Location: ${j.location || "Not specified"} | Arrangement: ${j.workMode}
Salary: ${fmtSalary(j)}
Employment type: ${j.employmentType || "Not specified"}
Key signals: ${j.signals || "None noted"}
Lane (auto-classified): ${laneLabel(lane.primary)}${lane.secondary ? ` (secondary: ${laneLabel(lane.secondary)})` : ""}
Candidate work-authorisation facts (current, from the candidate): ${s.workAuthorization.notes}

${j.jdText.trim()
  ? `JOB DESCRIPTION (source of truth):\n"""\n${j.jdText.trim()}\n"""`
  : "JOB DESCRIPTION: none attached. Judge from the fields above only, say so in every justification, and never invent JD requirements. Gates you cannot judge pass with evidenceLine null."}

1. HARD GATES (location, experience_required, work_authorization). For each, quote the exact JD line that decides it. A gate fails only on the conditions in candidate_archetype.md Stage 1. Do not soften a gate because the role looks attractive. The seniority-title gate is checked separately; skip it.
2. SOFT FLAGS: report single_person_ai_team or research_only only if the JD shows it.
3. EVIDENCE MAP: every must-have requirement (only clauses addressed to the applicant; company marketing sentences are never requirements). Label Direct / Transferable / Unknown / Missing with a verbatim proving bullet.
4. FIT INPUTS: choose the bucket for each criterion exactly as defined in Stage 3, with a one-line justification each. Do not compute totals; the system does the arithmetic.
`;
```

### 16.3 Kit (`prompts/kit.ts`)

Ported from `buildApplyPrompt` Steps 2–3 and the reference block, with:
- "Never invent 'customer workshops'. Prefer 'usability testing / user studies / demos'." kept verbatim (it is a rule, not a fact).
- The hard-coded soft-proof reference replaced by `` `If Transferable proof exists, the usual surface is: ${s.defaultSoftProofHint}` `` (omitted when empty).
- The hard-coded proof-link project list replaced by `` `Candidate proof links to choose from: ${s.proofLinkCandidates.join(", ")}` ``.
- The warm-path instruction removed (computed from contacts).
- The scoring rules for the keyword map kept verbatim (denominator = must-haves only; OR-groups count as one; bonus table never lowers the %; target ≥ 80%).

### 16.4 Resume (`prompts/resume.ts`)

Ported from `buildResumePrompt` Pass A / Pass B / Pass C / Assemble, with:
- Input: the kit JSON (keyword map, soft table, proof links) serialised in the user message.
- Assemble step 6 becomes `` `The entry "${s.optionalOldestEntryLabel}" is optional: include it only if the page has room; it is dropped first on overflow and added first on underflow.` `` (omitted when empty).
- Output contract: the `ResumeSchema` fields; "Show Pass A/B/C tables" becomes "return passA/passB/passC" (they are stored on the run, never saved as files).
- Added: "For every line you put on the page, add a claims[] entry with the verbatim ground-truth line it comes from."

### 16.5 Audit, fit edit, scoring, fix

- **Audit:** "Run Resume_Scoring_Rubric.md Stage 0 on this .tex against the ground-truth files. Return PASS or a list of failures, each with the exact resume text and why. Fail closed: if you cannot trace something, it fails."
- **Fit edit:** ported from `buildPdfPrompt` PAGE FIT section; receives the FillReport and the allowed action list from §11.4; must return the full tex and the added/removed lines with sources; "Never drop the font below 9pt or margins below 0.3in. Any content you add or cut must come from the ground-truth files — never invent."
- **Scoring:** "Score against Resume_Scoring_Rubric.md. Return the five judged criteria (ats, evidence, impact, relevance, verbs) as integers within each band, the keyword match % you observed, uncovered must-haves, soft gaps surfaced vs unsourced, and the weakest criterion with one line on what would raise it. The format row is computed by the system." Code renders the scorecard (§10.5).
- **Fix:** "Fix only the named criterion (metric-first reorder; dedupe repeated verbs) or the named Stage 0 failures. Do not change any number, date, employer, title or claim. If fixing would require inventing facts, return unchanged and say so."
