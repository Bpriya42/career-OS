# twin (career-OS)

A local-first job-search operating system. A small Python service on your machine screens captured jobs against your fit rules, tailors a truthful one-page resume, and keeps every model call and decision traceable. You use it in a web UI at `/app/`; a Chrome extension captures postings. You review and apply by hand; nothing is ever sent for you.

**Status:** Phase A (web UI at `/app/`, Twin read live, resume provenance and contest, settings, traces) is built. Phases B–F (discover, people, today, tiers, developer view) follow `docs/plans/implementation_plan_v2.md`.

## Start the service

```powershell
cd service
uv sync
uv run career-os            # listens on 127.0.0.1:4317 (SERVICE_PORT overrides)
```

The service token is created in `data/token.txt` on first start; the extension's Options page asks for it. Keys go in `.env` (`ANTHROPIC_API_KEY`, `OPENAI_API_KEY`); never commit them.

## Open the web UI

Build it once, then open <http://127.0.0.1:4317/app/> (Today is `/app/today`; Jobs, Settings and the rest are in the left nav):

```powershell
cd web
npm ci
npm run build               # writes web/dist, which the service serves at /app/
```

For development, `npm run dev` serves <http://127.0.0.1:5173/app/> and proxies API calls to the service; open `/app/` on port 4317 once so the session cookie is set.

## Build and load the extension

```powershell
cd extension
npm ci
npm run build               # writes extension/dist
```

In Chrome: `chrome://extensions` → Developer mode → **Load unpacked** → pick `extension/dist` (or **Reload** if it is already loaded). Open its Options, enter the port and token, and use the popup on a job page to save it. The popup's **Open twin** link opens the web UI.

## Checks

```powershell
scripts/check.ps1 -E2E -Smoke   # lint, unit tests, builds, Playwright, then the fake-provider smoke run
```

## Where things are

- Product brief: [docs/product_brief_v2.md](docs/product_brief_v2.md); UI spec: [docs/design/ui_ux_design.md](docs/design/ui_ux_design.md)
- Technical plan and decisions: [docs/plans/product_technical_plan.md](docs/plans/product_technical_plan.md), [ADR index](docs/architecture/adr/README.md) (0017–0036 cover v2)
- Implementation plan: [docs/plans/implementation_plan_v2.md](docs/plans/implementation_plan_v2.md)
- v1 architecture (superseded where v2 differs): [docs/architecture/architecture.md](docs/architecture/architecture.md)

Personal data (the Twin folder, `profile/`, `data/`) stays on this machine and out of git.
