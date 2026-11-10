# 0002 — Profile folder for personal data, rules/*.json for policy

**Status:** Accepted; amended by 0022
**Date:** 2026-10-29

## Context
Twin holds personal ground truth and prose rules mixed with numbers the code needs (brief §8, C.4 Q11–12). Reading Twin at run time couples the service to an archive and risks personal data reaching the repo. Plan D2.

## Decision
Twin is read once, by `scripts/import_twin.py`, which copies an allowlist into the gitignored `profile/`. Non-personal, machine-readable rules (lane weights, gate terms, score buckets, thresholds) are committed in `rules/*.json` and validated at start. Prose the model reads stays in `profile/rules/` because it contains personal facts.

## Alternatives considered
- **Read Twin at run time**: every run depends on an external folder, with no clear boundary for what may be read.
- **Commit everything**: leaks personal data into git history.
- **Numbers only in prose**: code would have to parse markdown to compute scores.

## Consequences
Edits to `profile/` apply on the next run; edits to `rules/*.json` need a restart and a test. Numbers appear in both the prose and the JSON, so `career-os-check-profile` prints both to surface drift. A pre-commit guard blocks `profile/` files.
