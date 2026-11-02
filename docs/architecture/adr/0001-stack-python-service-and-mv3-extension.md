# 0001 — Python service and Chrome MV3 extension

**Status:** Accepted
**Date:** 2026-10-29

## Context
The pipeline needs `pdflatex`, the filesystem, a secret API key and long-running work that survives a closed browser (brief §7, §10). Capture must happen on the page the user is viewing (FR-1). Plan D1.

## Decision
Backend: Python 3.12+, FastAPI, Uvicorn, Pydantic v2, stdlib `sqlite3` (no ORM), the official `anthropic` SDK, `uv` for environments and lockfile, pytest and ruff. Extension: TypeScript, Vite, React, Chrome Manifest V3 and Vitest, built with `npm` and a committed `package-lock.json`. Every rule lives in the backend; the extension renders what the service returns.

## Alternatives considered
- **Extension-only app**: cannot run `pdflatex`, read files or hold a secret key safely, and work stops when the browser closes.
- **TypeScript backend**: would allow shared code, but Python's file, subprocess and text handling and Pydantic's single model definition fit the pipeline better.
- **An ORM**: the schema is small and hand-written SQL in `db/` is easier to audit.

## Consequences
Rules cannot be shared as code between Python and TypeScript, so the extension asks `GET /meta` and an OpenAPI snapshot test keeps `types.ts` honest. Two toolchains (uv, npm) to install. New dependencies need an ADR.
