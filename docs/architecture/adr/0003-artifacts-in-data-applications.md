# 0003 — Artifacts in data/applications/{stem}/

**Status:** Accepted
**Date:** 2026-10-29

## Context
Each job produces a kit, a resume (tex and PDF) and a scorecard (brief §7.4, Q5). Twin's `03_Applications/` uses a fixed four-file layout the user already knows. Plan D3.

## Decision
Write artifacts to `data/applications/{stem}/` inside the repo, gitignored, with the same four-file layout as Twin. Earlier versions move to `.versions/` in the job folder.

## Alternatives considered
- **Write into Twin**: Twin is read-only.
- **Store files as blobs in SQLite**: harder to open, diff and back up by hand.

## Consequences
Backing up means copying `data/` (and `profile/`). Paths are built with `pathlib` for Windows. Generated PDFs never reach git.
