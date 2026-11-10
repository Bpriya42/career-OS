// Every row of the TP §4.2 route-pattern table parses, and href() is its inverse.
import { describe, expect, it } from "vitest";
import { href, parse, SECTIONS, SECTION_LABEL, SECTION_OF, type Route } from "@shared/routes";

const rows: [string, Route][] = [
  ["/app/", { name: "today" }],
  ["/app/today", { name: "today" }],
  ["/app/jobs", { name: "jobs", tab: "discover" }],
  ["/app/jobs/discover", { name: "jobs", tab: "discover" }],
  ["/app/jobs/in-progress", { name: "jobs", tab: "in-progress" }],
  ["/app/jobs/applied", { name: "jobs", tab: "applied" }],
  ["/app/jobs/board", { name: "jobs", tab: "board" }],
  ["/app/jobs/companies", { name: "jobs", tab: "companies" }],
  ["/app/jobs/12", { name: "job", id: 12, step: "decide" }],
  ["/app/jobs/12/decide", { name: "job", id: 12, step: "decide" }],
  ["/app/jobs/12/prepare", { name: "job", id: 12, step: "prepare" }],
  ["/app/jobs/12/reach", { name: "job", id: 12, step: "reach" }],
  ["/app/jobs/12/apply", { name: "job", id: 12, step: "apply" }],
  ["/app/jobs/12/followup", { name: "job", id: 12, step: "followup" }],
  ["/app/people", { name: "people" }],
  ["/app/people/everyone", { name: "people-everyone" }],
  ["/app/people/7", { name: "person", id: 7 }],
  ["/app/people/campaigns", { name: "campaigns" }],
  ["/app/people/campaigns/3", { name: "campaign", id: 3 }],
  ["/app/interviews", { name: "interviews" }],
  ["/app/insights", { name: "insights" }],
  ["/app/memory", { name: "memory", path: null }],
  ["/app/memory/02_Resume_System/Master_Resume.md", { name: "memory", path: "02_Resume_System/Master_Resume.md" }],
  ["/app/memory/a%20b/c%23d.md", { name: "memory", path: "a b/c#d.md" }],
  ["/app/settings", { name: "settings" }],
  ["/app/settings/developer", { name: "settings-developer" }],
];

describe("route table", () => {
  it.each(rows)("parses %s", (path, route) => {
    expect(parse(path)).toEqual(route);
  });

  it.each(rows)("round-trips %s through href", (_path, route) => {
    const url = href(route);
    expect(url.startsWith("/app/")).toBe(true);
    expect(parse(url)).toEqual(route);
  });

  it.each([
    "/", "/jobs", "/app/nope", "/app/jobs/abc", "/app/jobs/12/nope", "/app/jobs/board/extra", "/app/people/x",
    "/app/people/campaigns/x", "/app/settings/other", "/app/today/extra", "/appx/today", "/app/memory/%E0%A4%A",
  ])("sends %s to not-found", (path) => {
    expect(parse(path)).toEqual({ name: "not-found" });
  });

  it("ignores a trailing slash, query and hash", () => {
    expect(parse("/app/jobs/board/")).toEqual({ name: "jobs", tab: "board" });
    expect(parse("/app/jobs/12/prepare?x=1#top")).toEqual({ name: "job", id: 12, step: "prepare" });
  });

  it("maps every route name to a section", () => {
    expect(SECTION_OF["not-found"]).toBe("today");
    expect(SECTION_OF.campaign).toBe("people");
    expect(SECTION_OF["settings-developer"]).toBe("settings");
  });

  it("exports the six nav sections with labels", () => {
    expect([...SECTIONS]).toEqual(["today", "jobs", "people", "interviews", "insights", "memory"]);
    for (const s of SECTIONS) expect(SECTION_LABEL[s].length).toBeGreaterThan(0);
  });
});
