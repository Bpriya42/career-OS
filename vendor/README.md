# vendor/

`career-ops/` is a pruned, committed copy of https://github.com/career-ops-hq/career-ops (MIT) at the commit
recorded in `career-ops/VENDOR.json` (currently `35b7c53`, version 1.38.0). It is called as a Node subprocess
by the career-OS bridge. See `NOTICE.md` at the repo root for what is used and how. Do not edit files in it by
hand: `service/tests/bridge/test_vendor_manifest.py` re-hashes every file against `VENDOR.json`.

## Install (once, after cloning or upgrading)

Needs Node ^22.13.0 or >=23.4.0.

```powershell
cd vendor/career-ops
npm install --omit=dev --no-package-lock   # upstream ships no package-lock.json at 35b7c53, so npm ci fails
npx playwright install chromium
```

`vendor/career-ops/node_modules/` is git-ignored.

## Upgrade

1. Run `uv run --project service python scripts/vendor_career_ops.py --commit <sha> [--tests]`
   (needs `gh`; `--tests` also fills the git-ignored `vendor/career-ops-tests/`).
2. Review `git diff --stat vendor/career-ops` and the diff of the files the bridge calls.
3. Run the bridge tests (`cd service; uv run pytest -q tests/bridge`) and `scripts/check.ps1`.
4. Commit the vendored copy on its own, with the script change (if any) in a separate commit.
5. Update the commit mentioned in `NOTICE.md` and in this file.
