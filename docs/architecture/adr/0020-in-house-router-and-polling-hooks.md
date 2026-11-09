# 0020 — In-house router and polling hooks

**Status:** Accepted
**Date:** 2026-11-05

> Text from `docs/plans/product_technical_plan.md` §2.6.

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
