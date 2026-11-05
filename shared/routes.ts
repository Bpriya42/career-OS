// The single route table (TP ADR-0020, route patterns in TP §4.2). Every href starts with /app/.
export type JobStep = "decide" | "prepare" | "reach" | "apply" | "followup";
export type JobsTab = "discover" | "in-progress" | "applied" | "board" | "companies";

export type Route =
  | { name: "today" }
  | { name: "jobs"; tab: JobsTab }
  | { name: "job"; id: number; step: JobStep }
  | { name: "people" } // To contact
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

export type Section = "today" | "jobs" | "people" | "interviews" | "insights" | "memory" | "settings";

export const SECTION_OF: Record<Route["name"], Section> = {
  today: "today", jobs: "jobs", job: "jobs", people: "people", "people-everyone": "people", person: "people",
  campaigns: "people", campaign: "people", interviews: "interviews", insights: "insights", memory: "memory",
  settings: "settings", "settings-developer": "settings", "not-found": "today",
};

/** The six nav sections (Settings sits beside them, not in them). */
export const SECTIONS = ["today", "jobs", "people", "interviews", "insights", "memory"] as const;
export const SECTION_LABEL: Record<Section, string> = {
  today: "Today", jobs: "Jobs", people: "People", interviews: "Interviews", insights: "Insights", memory: "Memory",
  settings: "Settings",
};

export const JOB_STEPS: readonly JobStep[] = ["decide", "prepare", "reach", "apply", "followup"];
export const JOBS_TABS: readonly JobsTab[] = ["discover", "in-progress", "applied", "board", "companies"];

const BASE = "/app";
const isTab = (s: string): s is JobsTab => (JOBS_TABS as readonly string[]).includes(s);
const isStep = (s: string): s is JobStep => (JOB_STEPS as readonly string[]).includes(s);
const isId = (s: string | undefined): s is string => s !== undefined && /^\d+$/.test(s);

export function parse(pathname: string): Route {
  // only the path matters: drop any query or hash, then a trailing slash
  let p = pathname.split(/[?#]/, 1)[0] ?? "";
  if (p.length > 1 && p.endsWith("/")) p = p.slice(0, -1);
  if (p === BASE) return { name: "today" };
  if (!p.startsWith(BASE + "/")) return { name: "not-found" };
  const rest = p.slice(BASE.length + 1);
  const seg = rest.split("/");
  const [a, b, c] = seg;

  switch (a) {
    case "today":
      return seg.length === 1 ? { name: "today" } : { name: "not-found" };
    case "jobs":
      if (seg.length === 1) return { name: "jobs", tab: "discover" };
      if (isTab(b!) && seg.length === 2) return { name: "jobs", tab: b };
      if (isId(b)) {
        if (seg.length === 2) return { name: "job", id: Number(b), step: "decide" };
        if (seg.length === 3 && isStep(c!)) return { name: "job", id: Number(b), step: c };
      }
      return { name: "not-found" };
    case "people":
      if (seg.length === 1) return { name: "people" };
      if (b === "everyone" && seg.length === 2) return { name: "people-everyone" };
      if (b === "campaigns") {
        if (seg.length === 2) return { name: "campaigns" };
        if (seg.length === 3 && isId(c)) return { name: "campaign", id: Number(c) };
        return { name: "not-found" };
      }
      if (isId(b) && seg.length === 2) return { name: "person", id: Number(b) };
      return { name: "not-found" };
    case "interviews":
      return seg.length === 1 ? { name: "interviews" } : { name: "not-found" };
    case "insights":
      return seg.length === 1 ? { name: "insights" } : { name: "not-found" };
    case "memory": {
      if (seg.length === 1) return { name: "memory", path: null };
      const tail = rest.slice("memory/".length);
      if (tail === "") return { name: "memory", path: null };
      try {
        return { name: "memory", path: decodeURIComponent(tail) };
      } catch {
        return { name: "not-found" };
      }
    }
    case "settings":
      if (seg.length === 1) return { name: "settings" };
      if (b === "developer" && seg.length === 2) return { name: "settings-developer" };
      return { name: "not-found" };
    default:
      return { name: "not-found" };
  }
}

export function href(r: Route): string {
  switch (r.name) {
    case "today": return `${BASE}/today`;
    case "jobs": return `${BASE}/jobs/${r.tab}`;
    case "job": return `${BASE}/jobs/${r.id}/${r.step}`;
    case "people": return `${BASE}/people`;
    case "people-everyone": return `${BASE}/people/everyone`;
    case "person": return `${BASE}/people/${r.id}`;
    case "campaigns": return `${BASE}/people/campaigns`;
    case "campaign": return `${BASE}/people/campaigns/${r.id}`;
    case "interviews": return `${BASE}/interviews`;
    case "insights": return `${BASE}/insights`;
    case "memory":
      // keep "/" readable between path parts; encode each part
      return r.path === null ? `${BASE}/memory` : `${BASE}/memory/${r.path.split("/").map(encodeURIComponent).join("/")}`;
    case "settings": return `${BASE}/settings`;
    case "settings-developer": return `${BASE}/settings/developer`;
    case "not-found": return `${BASE}/not-found`;
  }
}
