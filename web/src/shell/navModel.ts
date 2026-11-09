import { SECTION_LABEL, SECTION_OF, SECTIONS, type Route, type Section } from "@shared/routes";

/** Section colour square (the demo's SW map). */
export const SECTION_COLOUR: Record<Section, string> = {
  today: "yellow", jobs: "blue", people: "pink", interviews: "purple", insights: "green", memory: "orange",
  settings: "yellow",
};

export const NAV_ROUTES: Record<(typeof SECTIONS)[number], Route> = {
  today: { name: "today" },
  jobs: { name: "jobs", tab: "discover" },
  people: { name: "people" },
  interviews: { name: "interviews" },
  insights: { name: "insights" },
  memory: { name: "memory", path: null },
};

/** The section a route belongs to; null for the not-found page, so no nav item looks selected. */
export function activeSection(r: Route): Section | null {
  return r.name === "not-found" ? null : SECTION_OF[r.name];
}

export { SECTION_LABEL, SECTIONS };
