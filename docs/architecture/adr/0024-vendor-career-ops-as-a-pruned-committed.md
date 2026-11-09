# 0024 — Vendor career-ops as a pruned committed copy

**Status:** Accepted
**Date:** 2026-11-05

> Text from `docs/plans/product_technical_plan.md` §2.6.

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
