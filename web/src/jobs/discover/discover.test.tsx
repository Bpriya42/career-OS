// WP B7: Discover components against typed fixtures.
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { DiscoverOut, TaskOut } from "@shared/types";
import { ToastProvider } from "../../lib/toast";
import { DiscoverTab } from "../DiscoverTab";
import { JobsPage } from "../JobsPage";
import { clock } from "./ScanStrip";
import { AlertPanel, alertToast } from "./AlertPanel";
import { BoardHealthPanel } from "./BoardHealthPanel";
import { EvaluateAllButton } from "./EvaluateAllButton";
import { BOARDS, DISCOVER, FILTERED, SCAN, row } from "./fixtures";
import { ResultRow, signalChip } from "./ResultRow";
import { ScanStrip, scanLabel } from "./ScanStrip";
import { WhyPanel } from "./WhyPanel";

let root: Root | null = null;
let host: HTMLElement | null = null;
const calls: { method: string; path: string; body: unknown }[] = [];
let routes: Record<string, (body: unknown) => Response | undefined> = {};

const json = (b: unknown, status = 200) => new Response(JSON.stringify(b), { status });
const flush = () => act(async () => { await new Promise((r) => setTimeout(r, 0)); });
const q = (id: string) => host!.querySelector(`[data-testid="${id}"]`) as HTMLElement | null;
const click = (el: Element | null) => act(() => { (el as HTMLElement).click(); });
function type(el: HTMLTextAreaElement | HTMLInputElement, value: string) {
  act(() => {
    const proto = el instanceof HTMLTextAreaElement ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype;
    Object.getOwnPropertyDescriptor(proto, "value")!.set!.call(el, value);
    el.dispatchEvent(new Event("input", { bubbles: true }));
  });
}
async function mount(el: React.ReactElement) {
  host = document.createElement("div");
  document.body.appendChild(host);
  root = createRoot(host);
  act(() => root!.render(<ToastProvider>{el}</ToastProvider>));
  await flush();
  await flush();
}
const task = (over: Partial<TaskOut> = {}): TaskOut => ({
  id: 9, kind: "scan", status: "succeeded", requestedAt: "2026-11-10T07:00:00", startedAt: null, finishedAt: null,
  error: null, result: null, ...over,
});

beforeEach(() => {
  calls.length = 0;
  routes = {};
  vi.stubGlobal("fetch", vi.fn(async (path: string, init?: RequestInit) => {
    const method = init?.method ?? "GET";
    const body = init?.body ? JSON.parse(String(init.body)) : undefined;
    calls.push({ method, path, body });
    const hit = routes[`${method} ${path}`]?.(body);
    if (hit) return hit;
    if (method === "GET" && path.startsWith("/discover?")) return json(DISCOVER);
    if (method === "GET" && path === "/discover/filtered") return json(FILTERED);
    if (method === "GET" && path === "/boards/health") return json(BOARDS);
    if (method === "GET" && path === "/settings") return json({ values: {} });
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

describe("ScanStrip", () => {
  it("words the status, counts, closed postings, cost and next scan", async () => {
    await mount(<ScanStrip scan={SCAN} scanning={false} error={null} onScan={() => {}} />);
    expect(q("discover-strip-status")!.textContent).toBe("Morning scan done 7:04");
    expect(q("discover-strip-companies")!.textContent).toBe("214 companies · 6 boards");
    expect(q("discover-strip-counts")!.textContent).toBe("126 seen → 46 new → 18 passed filters");
    expect(q("discover-strip-closed")!.textContent).toBe("5 closed postings dropped");
    expect(host!.textContent).toContain("$0.00");
    expect(host!.textContent).toContain("Next scan 13:00");
    expect(q("discover-scan-now")!.textContent).toBe("Scan now");
  });
  it("says 'just now' for a fresh finish and 'Scanning…' while running", async () => {
    const now = new Date("2026-11-10T07:05:00");
    expect(scanLabel(SCAN, now)).toBe("Scan done just now");
    expect(scanLabel(SCAN, new Date("2026-11-10T09:00:00"))).toBe("Morning scan done 7:04");
    expect(scanLabel({ ...SCAN, lastRun: { ...SCAN.lastRun!, finishedAt: "2026-11-10T13:02:00" } }, new Date("2026-11-10T15:00:00"))).toBe("Afternoon scan done 13:02");
    await mount(<ScanStrip scan={SCAN} scanning onScan={() => {}} error={null} />);
    expect(q("discover-strip-status")!.textContent).toBe("Scanning…");
    expect((q("discover-scan-now") as HTMLButtonElement).disabled).toBe(true);
  });
  it("turns to a warning with the reason and Retry when the run failed", async () => {
    const failed = { ...SCAN, lastRun: { ...SCAN.lastRun!, status: "failed" as const, boardErrors: 3 } };
    const onScan = vi.fn();
    await mount(<ScanStrip scan={failed} scanning={false} error={null} onScan={onScan} />);
    expect(q("discover-strip")!.dataset.state).toBe("failed");
    expect(q("discover-strip-reason")!.textContent).toContain("3 job boards did not respond");
    expect(q("discover-scan-now")!.textContent).toBe("Retry");
    click(q("discover-scan-now"));
    expect(onScan).toHaveBeenCalledOnce();
  });
});

describe("signalChip", () => {
  const base = { warmCount: 0, repostCount: 0, aboveBand: false, triggerContactIds: [] as number[] };
  it("picks one chip by priority warm > trigger > repost > above band", () => {
    expect(signalChip(row({ id: 1, signals: { ...base, warmCount: 2, repostCount: 1, aboveBand: true } }))).toEqual({ text: "You know 2", tone: "camp" });
    expect(signalChip(row({ id: 1, signals: { ...base, triggerContactIds: [4], repostCount: 1 } }))?.tone).toBe("camp");
    expect(signalChip(row({ id: 1, signals: { ...base, repostCount: 1, aboveBand: true } }))).toEqual({ text: "Reposted · 2nd time", tone: "warn" });
    expect(signalChip(row({ id: 1, signals: { ...base, repostCount: 2 } }))?.text).toBe("Reposted · 3rd time");
    expect(signalChip(row({ id: 1, signals: { ...base, aboveBand: true } }))).toEqual({ text: "Asks 3+ yrs", tone: "warn" });
    expect(signalChip(row({ id: 1 }))).toBeNull();
  });
});

describe("DiscoverTab", () => {
  it("shows the three groups with counts, Skip collapsed, and the side panels", async () => {
    await mount(<DiscoverTab />);
    expect(q("discover-count-worth")!.textContent).toBe("3");
    expect(q("discover-count-maybe")!.textContent).toBe("2");
    expect(q("discover-count-skip")!.textContent).toBe("2");
    expect((q("discover-group-worth") as HTMLDetailsElement).open).toBe(true);
    expect((q("discover-group-skip") as HTMLDetailsElement).open).toBe(false);
    expect(q("discover-group-skip")!.textContent).toContain("kept so you can overrule");
    expect(q("discover-fresh-1")!.className).toContain("c-ok");
    expect(q("discover-signal-1")!.textContent).toBe("You know 2");
    const titleLink = q("discover-row-1")!.querySelector("a.posting-link")!;
    expect(titleLink.getAttribute("href")).toBe("https://example.com/jobs/1");
    expect(titleLink.getAttribute("target")).toBe("_blank");
    expect(q("discover-evaluate-all")!.textContent).toBe("Evaluate all 3 worth a look · est. $0.03");
    expect(q("discover-why-count")!.textContent).toBe("4 filtered out this scan");
    expect(q("discover-why-reasons")!.textContent).toContain("Senior / off-target title3");
    expect(q("discover-boards")!.textContent).toContain("Initech Example");
  });
  it("shows the error state with Retry and the empty state with the next scan", async () => {
    routes["GET /discover?days=7"] = () => json({ detail: "boom" }, 500);
    await mount(<DiscoverTab />);
    expect(q("discover-error")!.textContent).toContain("boom");
    act(() => root?.unmount());
    host!.remove();
    const empty: DiscoverOut = { ...DISCOVER, groups: { worth: [], maybe: [], skip: [] }, evaluateAll: { count: 0, estimateUsd: 0 } };
    routes["GET /discover?days=7"] = () => json(empty);
    await mount(<DiscoverTab />);
    expect(host!.textContent).toContain("No new postings since 7:04. Next scan 13:00.");
    expect(q("discover-evaluate-all")).toBeNull();
  });
  it("empty text uses the last finish time, not 'just now'", async () => {
    const at = new Date();
    const empty: DiscoverOut = {
      ...DISCOVER, groups: { worth: [], maybe: [], skip: [] },
      scan: { ...SCAN, lastRun: { ...SCAN.lastRun!, finishedAt: at.toISOString() } },
    };
    routes["GET /discover?days=7"] = () => json(empty);
    await mount(<DiscoverTab />);
    expect(host!.textContent).toContain(`No new postings since ${clock(at)}.`);
    expect(host!.textContent).not.toContain("just now.");
  });
  it("Skip updates the Jobs tab count", async () => {
    let skipped = false;
    routes["GET /discover?days=7"] = () => {
      if (!skipped) return undefined;
      return json({ ...DISCOVER, groups: { ...DISCOVER.groups, worth: DISCOVER.groups.worth.slice(1) } });
    };
    routes["POST /discover/1/skip"] = () => { skipped = true; return json(row({ id: 1, group: "skip" })); };
    routes["GET /jobs?view=in_progress"] = () => json({ jobs: [] });
    routes["GET /jobs?view=applied"] = () => json({ jobs: [] });
    await mount(<JobsPage tab="discover" />);
    const before = q("jobs-tab-discover")!.textContent;
    expect(before).toBe("Discover5");
    click(q("discover-row-1")!.querySelector("button[aria-label^='Skip']"));
    await flush();
    await flush();
    expect(q("jobs-tab-discover")!.textContent).toBe("Discover4");
  });
  it("Skip posts and reloads; Restore (Skip group) posts restore", async () => {
    routes["POST /discover/1/skip"] = () => json(row({ id: 1, group: "skip" }));
    routes["POST /discover/6/restore"] = () => json(row({ id: 6, group: "maybe" }));
    await mount(<DiscoverTab />);
    click(q("discover-row-1")!.querySelector("button[aria-label^='Skip']"));
    await flush();
    expect(calls.some((c) => c.method === "POST" && c.path === "/discover/1/skip")).toBe(true);
    click(q("discover-row-6")!.querySelector("button[aria-label^='Restore']"));
    await flush();
    expect(calls.some((c) => c.path === "/discover/6/restore")).toBe(true);
    expect(calls.filter((c) => c.path.startsWith("/discover?")).length).toBeGreaterThan(2);
    expect(q("discover-row-6")!.querySelector("button[aria-label^='Evaluate']")).toBeNull();
  });
  it("Scan now posts /scans, polls the task and reloads", async () => {
    routes["POST /scans"] = () => json(task({ status: "queued" }), 202);
    routes["GET /tasks/9"] = () => json(task());
    await mount(<DiscoverTab />);
    const before = calls.filter((c) => c.path.startsWith("/discover?")).length;
    click(q("discover-scan-now"));
    await flush();
    await flush();
    expect(calls.some((c) => c.method === "POST" && c.path === "/scans")).toBe(true);
    expect(calls.some((c) => c.path === "/tasks/9")).toBe(true);
    expect(calls.filter((c) => c.path.startsWith("/discover?")).length).toBeGreaterThan(before);
  });
  it("a busy 409 joins the running task", async () => {
    routes["POST /scans"] = () => json({ ...task({ id: 12, status: "running" }), detail: "busy", code: "busy" }, 409);
    routes["GET /tasks/12"] = () => json(task({ id: 12 }));
    await mount(<DiscoverTab />);
    click(q("discover-scan-now"));
    await flush();
    await flush();
    expect(calls.some((c) => c.path === "/tasks/12")).toBe(true);
  });
});

describe("ResultRow Evaluate", () => {
  it("creates the job, toasts the cost and opens Decide", async () => {
    routes["POST /discover/2/evaluate"] = () => json({ job: { id: 77 } }, 201);
    await mount(<ResultRow row={row({ id: 2, title: "AI Engineer" })} onChanged={() => {}} onError={() => {}} />);
    click(host!.querySelector("button[aria-label='Evaluate AI Engineer']"));
    await flush();
    expect(window.location.pathname).toBe("/app/jobs/77/decide");
    expect(q("toast")!.textContent).toBe("Evaluating… screening costs about $0.01.");
  });
  it("a duplicate 409 opens the existing job", async () => {
    routes["POST /discover/2/evaluate"] = () => json({ detail: "dup", code: "duplicate", jobId: 41 }, 409);
    await mount(<ResultRow row={row({ id: 2, title: "AI Engineer" })} onChanged={() => {}} onError={() => {}} />);
    click(host!.querySelector("button[aria-label='Evaluate AI Engineer']"));
    await flush();
    expect(window.location.pathname).toBe("/app/jobs/41/decide");
  });
  it("any other failure is reported to the parent", async () => {
    routes["POST /discover/2/evaluate"] = () => json({ detail: "Not available", code: null }, 503);
    const onError = vi.fn();
    await mount(<ResultRow row={row({ id: 2, title: "AI Engineer" })} onChanged={() => {}} onError={onError} />);
    click(host!.querySelector("button[aria-label='Evaluate AI Engineer']"));
    await flush();
    expect(onError).toHaveBeenLastCalledWith("Not available");
  });
});

describe("EvaluateAllButton", () => {
  it("posts the ids, polls, toasts the count and reloads", async () => {
    routes["POST /discover/evaluate-all"] = () => json(task({ id: 5, kind: "evaluate_batch", status: "queued" }), 202);
    routes["GET /tasks/5"] = () => json(task({ id: 5, kind: "evaluate_batch", result: { created: [1, 2, 3], duplicates: [], failed: [] } }));
    const onDone = vi.fn();
    await mount(<EvaluateAllButton ids={[1, 2, 3]} count={3} estimateUsd={0.03} onDone={onDone} />);
    expect(q("discover-evaluate-all")!.textContent).toBe("Evaluate all 3 worth a look · est. $0.03");
    click(q("discover-evaluate-all"));
    await flush();
    await flush();
    expect(calls.find((c) => c.path === "/discover/evaluate-all")!.body).toEqual({ ids: [1, 2, 3] });
    expect(q("toast")!.textContent).toBe("3 jobs moved to In progress");
    expect(onDone).toHaveBeenCalled();
  });
  it("sends at most 50 ids and renders nothing when there is nothing to evaluate", async () => {
    routes["POST /discover/evaluate-all"] = () => json(task({ id: 5, status: "queued" }), 202);
    routes["GET /tasks/5"] = () => json(task({ id: 5, result: { created: [], duplicates: [], failed: [] } }));
    await mount(<EvaluateAllButton ids={Array.from({ length: 60 }, (_, i) => i + 1)} count={60} estimateUsd={0.6} onDone={() => {}} />);
    click(q("discover-evaluate-all"));
    await flush();
    await flush();
    expect((calls.find((c) => c.path === "/discover/evaluate-all")!.body as { ids: number[] }).ids).toHaveLength(50);
    act(() => root?.unmount());
    host!.remove();
    await mount(<EvaluateAllButton ids={[]} count={0} estimateUsd={0} onDone={() => {}} />);
    expect(q("discover-evaluate-all")).toBeNull();
  });
  it("shows a failed task's error", async () => {
    routes["POST /discover/evaluate-all"] = () => json(task({ id: 5, status: "queued" }), 202);
    routes["GET /tasks/5"] = () => json(task({ id: 5, status: "failed", error: "Could not evaluate." }));
    await mount(<EvaluateAllButton ids={[1]} count={1} estimateUsd={0.01} onDone={() => {}} />);
    click(q("discover-evaluate-all"));
    await flush();
    await flush();
    expect(q("discover-evaluate-all-error")!.textContent).toBe("Could not evaluate.");
  });
});

describe("AlertPanel", () => {
  it("words the toast and posts the text", async () => {
    expect(alertToast({ added: 2, already: 1, found: 3, message: "" })).toBe("2 jobs added · 1 already tracked");
    expect(alertToast({ added: 1, already: 0, found: 1, message: "" })).toBe("1 job added · 0 already tracked");
    routes["POST /discover/linkedin-alert"] = () => json({ added: 2, already: 1, found: 3, message: "" });
    const onDone = vi.fn();
    const onClose = vi.fn();
    await mount(<AlertPanel onClose={onClose} onDone={onDone} />);
    expect(host!.textContent).toContain("The alert email, as you received it");
    expect(host!.textContent).toContain("No Google account needed · $0.00");
    expect((q("discover-alert-submit") as HTMLButtonElement).disabled).toBe(true);
    type(host!.querySelector("textarea")!, "Software Engineer · Globex Labs");
    click(q("discover-alert-submit"));
    await flush();
    expect(calls.find((c) => c.path === "/discover/linkedin-alert")!.body).toEqual({ text: "Software Engineer · Globex Labs" });
    expect(q("toast")!.textContent).toBe("2 jobs added · 1 already tracked");
    expect(onDone).toHaveBeenCalled();
    expect(onClose).toHaveBeenCalled();
  });
  it("shows the service's sentence on a 422 and stays open", async () => {
    routes["POST /discover/linkedin-alert"] = () => json({ detail: "That does not look like a LinkedIn alert.", code: null }, 422);
    const onClose = vi.fn();
    await mount(<AlertPanel onClose={onClose} onDone={() => {}} />);
    type(host!.querySelector("textarea")!, "hello");
    click(q("discover-alert-submit"));
    await flush();
    expect(q("discover-alert-error")!.textContent).toBe("That does not look like a LinkedIn alert.");
    expect(onClose).not.toHaveBeenCalled();
  });
});

describe("WhyPanel", () => {
  it("lists reasons, shows filtered rows on request and restores one", async () => {
    routes["POST /discover/11/restore"] = () => json(row({ id: 11, group: "maybe" }));
    const onChanged = vi.fn();
    await mount(<WhyPanel filteredCount={4} version={0} onChanged={onChanged} />);
    expect(q("discover-why")!.textContent).toContain("Why didn't I see…?");
    expect(q("discover-filtered-list")).toBeNull();
    click(q("discover-show-filtered"));
    expect(q("discover-show-filtered")!.textContent).toBe("Hide filtered");
    expect(host!.querySelectorAll("[data-testid^=discover-filtered-1]").length).toBe(4);
    click(q("discover-filtered-11")!.querySelector("button"));
    await flush();
    expect(calls.some((c) => c.path === "/discover/11/restore")).toBe(true);
    expect(onChanged).toHaveBeenCalled();
  });
  it("counts only filtered rows under the discover-filtered- prefix (chips use another id)", async () => {
    await mount(<WhyPanel filteredCount={4} version={0} onChanged={() => {}} />);
    click(q("discover-show-filtered"));
    const list = q("discover-filtered-list")!;
    expect(list.querySelectorAll("[data-testid^=discover-filtered-]").length).toBe(FILTERED.rows.length);
  });
  it("hides Show filtered when nothing was filtered", async () => {
    await mount(<WhyPanel filteredCount={0} version={0} onChanged={() => {}} />);
    expect(q("discover-show-filtered")).toBeNull();
  });
});

describe("BoardHealthPanel", () => {
  it("lists failing boards with status chips, Retry all in the header, Update board link only when moved", async () => {
    await mount(<BoardHealthPanel version={0} />);
    expect(q("discover-board-status-21")!.textContent).toBe("Not responding");
    expect(q("discover-board-status-22")!.textContent).toBe("Moved");
    expect(q("discover-retry-all")).not.toBeNull();
    const links = [...host!.querySelectorAll("button")].filter((b) => b.textContent === "Update board link");
    expect(links).toHaveLength(1);
    expect(q("discover-board-21")!.textContent).not.toContain("Update board link");
  });
  it("Retry posts and shows Retrying…", async () => {
    routes["POST /boards/21/retry"] = () => json(task({ id: 3, kind: "retry_board", status: "queued" }), 202);
    await mount(<BoardHealthPanel version={0} />);
    click(host!.querySelector("button[aria-label='Retry Initech Example']"));
    await flush();
    expect(calls.some((c) => c.method === "POST" && c.path === "/boards/21/retry")).toBe(true);
    expect(q("discover-board-status-21")!.textContent).toBe("Retrying…");
  });
  it("Retry all posts retry-all", async () => {
    routes["POST /boards/retry-all"] = () => json(task({ id: 4, kind: "retry_all", status: "queued" }), 202);
    await mount(<BoardHealthPanel version={0} />);
    click(q("discover-retry-all"));
    await flush();
    expect(calls.some((c) => c.path === "/boards/retry-all")).toBe(true);
    expect(q("discover-board-status-21")!.textContent).toBe("Retrying…");
    expect(q("discover-board-status-22")!.textContent).toBe("Retrying…");
  });
  it("Update board link patches the company then retries", async () => {
    routes["PATCH /companies/22"] = () => json({});
    routes["POST /boards/22/retry"] = () => json(task({ id: 6, kind: "retry_board", status: "queued" }), 202);
    await mount(<BoardHealthPanel version={0} />);
    click([...host!.querySelectorAll("button")].find((b) => b.textContent === "Update board link")!);
    type(q("discover-board-url-22") as HTMLInputElement, "https://example.com/careers");
    click([...host!.querySelectorAll("button")].find((b) => b.textContent === "Save and retry")!);
    await flush();
    const order = calls.filter((c) => c.method !== "GET").map((c) => `${c.method} ${c.path}`);
    expect(order).toEqual(["PATCH /companies/22", "POST /boards/22/retry"]);
    expect(calls.find((c) => c.method === "PATCH")!.body).toEqual({ careersUrl: "https://example.com/careers" });
  });
  it("says all boards work when none fail", async () => {
    routes["GET /boards/health"] = () => json({ failing: [], working: 6 });
    await mount(<BoardHealthPanel version={0} />);
    expect(q("discover-boards-ok")!.textContent).toBe("All 6 boards are working.");
    expect(q("discover-retry-all")).toBeNull();
  });
});
