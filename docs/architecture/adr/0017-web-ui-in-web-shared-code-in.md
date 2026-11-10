# 0017 — Web UI in `web/`, shared code in `shared/`

**Status:** Accepted
**Date:** 2026-11-05

> Text from `docs/plans/product_technical_plan.md` §2.6.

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
