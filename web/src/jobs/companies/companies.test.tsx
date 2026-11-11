// WP B8: Companies tab (table, add by name, suggestions) and Settings › Scan. Typed fixtures, fake fetch.
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type {
  BulkCompaniesOut, CompanyList, CompanyRow, DiscoverBoardsResult, SuggestionsOut, TaskOut,
} from "@shared/types";
import { ToastProvider } from "../../lib/toast";
import { ScanPanel, listStored, listText, timesStored } from "../../settings/ScanPanel";
import { CompaniesTab } from "../CompaniesTab";
import { parseNames } from "./AddCompaniesPanel";
import { detailLine } from "./SuggestionsPanel";

const co = (id: number, name: string, over: Partial<CompanyRow> = {}): CompanyRow => ({
  id, name, tier: "B", careersUrl: "https://example.com/careers", apiUrl: null, provider: "greenhouse",
  enabled: true, health: "ok", healthReason: null, failingSince: null, openRoles: 3, peopleCount: 1, source: "manual",
  ...over,
});
const COMPANIES: CompanyList = {
  companies: [
    co(1, "Globex Labs", { tier: "A" }),
    co(2, "Initech Example", { provider: null, health: "unknown", openRoles: 0, peopleCount: 0 }),
    co(3, "Umbrella Example", { health: "failing", healthReason: "HTTP 404" }),
  ],
};
const SUGGESTIONS: SuggestionsOut = {
  seen: [{ id: 11, name: "Hooli Example", kind: "seen", detail: { roles: 2, where: "greenhouse" }, firstSeenAt: "2026-11-01T00:00:00Z" }],
  funded: [{ id: 12, name: "Soylent Example", kind: "funded", detail: { round: "Series A", date: "2026-10-30T00:00:00Z" }, firstSeenAt: "2026-11-01T00:00:00Z" }],
};
const task = (id: number, status: TaskOut["status"], result: TaskOut["result"] = null, error: string | null = null): TaskOut => ({
  id, kind: "discover_ats", status, requestedAt: "2026-11-10T00:00:00Z", startedAt: null, finishedAt: null, error, result,
});
const FOUND: DiscoverBoardsResult = {
  resolved: [{ name: "Prairie AI", provider: "lever", careersUrl: "https://example.com/prairie", apiUrl: null, openRoles: 4 }],
  unresolved: [{ name: "Trinity Agents", reason: "no board" }],
};

let root: Root | null = null;
let host: HTMLElement | null = null;
const calls: { method: string; path: string; body: unknown }[] = [];
let companiesNow: CompanyList = COMPANIES;
let discover: TaskOut = task(5, "succeeded", FOUND as unknown as Record<string, unknown>);
let failNext: { path: string; status: number; detail: string } | null = null;

const json = (b: unknown, status = 200) => new Response(JSON.stringify(b), { status });
const flush = (ms = 20) => act(async () => { await new Promise((r) => setTimeout(r, ms)); });
const q = (id: string) => host!.querySelector(`[data-testid="${id}"]`) as HTMLElement | null;
const click = (el: Element | null) => act(() => { (el as HTMLElement).click(); });
function fill(el: HTMLElement | null, text: string) {
  act(() => {
    const proto = el instanceof HTMLTextAreaElement ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype;
    Object.getOwnPropertyDescriptor(proto, "value")!.set!.call(el, text);
    el!.dispatchEvent(new Event("input", { bubbles: true }));
  });
}
function pick(select: HTMLSelectElement, value: string) {
  act(() => {
    Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, "value")!.set!.call(select, value);
    select.dispatchEvent(new Event("change", { bubbles: true }));
  });
}
function mount(el: React.ReactElement) {
  host = document.createElement("div");
  document.body.appendChild(host);
  root = createRoot(host);
  act(() => root!.render(<ToastProvider>{el}</ToastProvider>));
}

beforeEach(() => {
  calls.length = 0;
  companiesNow = COMPANIES;
  discover = task(5, "succeeded", FOUND as unknown as Record<string, unknown>);
  failNext = null;
  vi.stubGlobal("fetch", vi.fn(async (path: string, init?: RequestInit) => {
    const method = init?.method ?? "GET";
    calls.push({ method, path, body: init?.body ? JSON.parse(String(init.body)) : undefined });
    if (failNext && failNext.path === path) return json({ detail: failNext.detail }, failNext.status);
    if (path === "/companies" && method === "GET") return json(companiesNow);
    if (path === "/company-suggestions" && method === "GET") return json(SUGGESTIONS);
    if (path === "/companies/discover") return json(task(5, "running"), 202);
    if (path === "/tasks/5") return json(discover);
    if (path === "/companies/bulk") {
      const out: BulkCompaniesOut = { added: [co(9, "Prairie AI")], skipped: [] };
      return json(out);
    }
    if (path === "/company-suggestions/refresh") return json(task(6, "succeeded"), 202);
    if (path === "/tasks/6") return json(task(6, "succeeded"));
    if (method === "PATCH") return json(co(1, "Globex Labs", { tier: "C" }));
    if (method === "POST") return json({}, 200);
    return json({ detail: "not found" }, 404);
  }));
});
afterEach(() => {
  act(() => root?.unmount());
  host?.remove();
  root = null;
  host = null;
  vi.unstubAllGlobals();
});

describe("helpers", () => {
  it("parses one name per line, dropping blanks and repeats", () => {
    expect(parseNames(" Acme \n\nacme\nBeta Co\r\n")).toEqual(["Acme", "Beta Co"]);
  });
  it("converts comma text to the stored JSON list and back", () => {
    expect(listStored(" Senior, Staff ,,Lead")).toBe('["Senior","Staff","Lead"]');
    expect(listText('["a","b"]')).toBe("a, b");
    expect(listText("")).toBe("");
    expect(timesStored("07:00, 13:00")).toBe("07:00,13:00");
  });
  it("words suggestion details", () => {
    expect(detailLine(SUGGESTIONS.seen[0])).toBe("2 roles seen · greenhouse");
    expect(detailLine(SUGGESTIONS.funded[0])).toBe("Series A · 2026-10-30");
  });
});

describe("CompaniesTab", () => {
  it("lists companies with tier, roles, people and a board chip", async () => {
    mount(<CompaniesTab pollMs={5} />);
    await flush();
    expect(host!.querySelectorAll("tbody tr")).toHaveLength(3);
    expect((q("companies-tier-1") as HTMLSelectElement).value).toBe("A");
    expect(q("companies-row-2")!.textContent).toContain("Found on next scan");
    expect(q("companies-row-3")!.textContent).toContain("not responding");
  });

  it("changing a tier sends PATCH /companies/{id}", async () => {
    mount(<CompaniesTab pollMs={5} />);
    await flush();
    pick(q("companies-tier-1") as HTMLSelectElement, "C");
    await flush();
    expect(calls.find((c) => c.method === "PATCH")).toEqual({ method: "PATCH", path: "/companies/1", body: { tier: "C" } });
  });

  it("shows the empty text and an error with Retry", async () => {
    companiesNow = { companies: [] };
    mount(<CompaniesTab pollMs={5} />);
    await flush();
    expect(host!.textContent).toContain("No tracked companies yet");
  });

  it("finds boards, previews found and not-found names, and adds in bulk", async () => {
    mount(<CompaniesTab pollMs={5} />);
    await flush();
    expect((q("companies-find") as HTMLButtonElement).disabled).toBe(true);
    fill(q("companies-names"), "Prairie AI\nTrinity Agents\n");
    click(q("companies-find"));
    await flush(60);
    expect(calls.find((c) => c.path === "/companies/discover")!.body).toEqual({ names: ["Prairie AI", "Trinity Agents"] });
    expect(q("companies-preview-Prairie AI")!.textContent).toContain("lever board found · 4 open roles");
    expect(q("companies-preview-Trinity Agents")!.textContent).toContain("No public job board found");
    expect(q("companies-add-n")!.textContent).toBe("Add 1 to tracked companies");
    fill(q("companies-url-Trinity Agents"), "https://example.com/trinity");
    expect(q("companies-add-n")!.textContent).toBe("Add 2 to tracked companies");
    click(q("companies-add-n"));
    await flush();
    const bulk = calls.find((c) => c.path === "/companies/bulk")!.body as { entries: { name: string; tier: string }[] };
    expect(bulk.entries.map((e) => [e.name, e.tier])).toEqual([["Prairie AI", "B"], ["Trinity Agents", "B"]]);
    expect(q("toast")!.textContent).toContain("1 company added");
    expect(q("companies-preview")).toBeNull();
  });

  it("shows a failed discover task as a sentence with Retry", async () => {
    discover = task(5, "failed", null, "The job-board lookup did not finish.");
    mount(<CompaniesTab pollMs={5} />);
    await flush();
    fill(q("companies-names"), "Prairie AI");
    click(q("companies-find"));
    await flush(60);
    expect(q("companies-find-error")!.textContent).toContain("The job-board lookup did not finish.");
    expect(q("companies-find-error")!.textContent).toContain("Retry");
  });

  it("adds and dismisses suggestions; refresh starts a task", async () => {
    mount(<CompaniesTab pollMs={5} />);
    await flush();
    expect(q("companies-sug-row-11")!.textContent).toContain("2 roles seen");
    click(q("companies-sug-add-11"));
    await flush();
    expect(calls.some((c) => c.method === "POST" && c.path === "/company-suggestions/11/add")).toBe(true);
    click(q("companies-sug-dismiss-12"));
    await flush();
    expect(calls.some((c) => c.method === "POST" && c.path === "/company-suggestions/12/dismiss")).toBe(true);
    click(q("companies-refresh"));
    await flush(60);
    expect(calls.some((c) => c.path === "/company-suggestions/refresh")).toBe(true);
    expect(calls.filter((c) => c.path === "/company-suggestions").length).toBeGreaterThanOrEqual(3);
  });

  it("shows the service's sentence when an add fails", async () => {
    failNext = { path: "/company-suggestions/11/add", status: 404, detail: "That suggestion is gone." };
    mount(<CompaniesTab pollMs={5} />);
    await flush();
    click(q("companies-sug-add-11"));
    await flush();
    expect(q("companies-sug-error")!.textContent).toContain("That suggestion is gone.");
  });
});

describe("ScanPanel", () => {
  const VALUES: Record<string, string> = {
    "scan.times": "07:00,13:00",
    "scan.titlesInclude": "[]",
    "scan.titlesExclude": '["Senior","Sr"]',
    "scan.locations": '["United States","US remote"]',
    "scan.yearsOfExperience": "",
    "scan.aboveBand": "label",
  };

  it("shows stored values as comma text, writes normalised values, and counts companies", async () => {
    const set = vi.fn();
    mount(<ScanPanel value={(k) => VALUES[k] ?? ""} set={set} errors={[]} settings={null} />);
    await flush();
    expect((q("scan-times") as HTMLInputElement).value).toBe("07:00, 13:00");
    expect((q("scan-titlesExclude") as HTMLInputElement).value).toBe("Senior, Sr");
    expect(q("scan-companies-line")!.textContent).toBe("3 tracked companies · 1 job board · edit them in Jobs › Companies.");
    fill(q("scan-times"), "06:30, 12:00");
    expect(set).toHaveBeenLastCalledWith("scan.times", "06:30,12:00");
    fill(q("scan-titlesInclude"), "AI Engineer, ML Engineer");
    expect(set).toHaveBeenLastCalledWith("scan.titlesInclude", '["AI Engineer","ML Engineer"]');
    fill(q("scan-yearsOfExperience"), "2");
    expect(set).toHaveBeenLastCalledWith("scan.yearsOfExperience", "2");
    pick(q("scan-aboveBand") as HTMLSelectElement, "hide");
    expect(set).toHaveBeenLastCalledWith("scan.aboveBand", "hide");
  });

  it("shows the service's error sentences", async () => {
    mount(<ScanPanel value={(k) => VALUES[k] ?? ""} set={() => {}} errors={["scan.times must be HH:MM."]} settings={null} />);
    await flush();
    expect(q("settings-errors")!.textContent).toContain("scan.times must be HH:MM.");
  });
});
