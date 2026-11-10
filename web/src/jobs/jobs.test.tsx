// WP A10: Jobs lists, Set status, Board, Funnel panel.
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { JobSummary } from "@shared/types";
import { FunnelPanel, reading } from "../insights/FunnelPanel";
import { ToastProvider } from "../lib/toast";
import { AppliedTab, appliedChip } from "./AppliedTab";
import { BoardTab } from "./BoardTab";
import { InProgressTab } from "./InProgressTab";
import { moveTargets } from "./MoveMenu";
import { FUNNEL, JOBS, META } from "./testData";

let root: Root | null = null;
let host: HTMLElement | null = null;
const calls: { method: string; path: string; body: unknown }[] = [];
let jobsNow: JobSummary[] = JOBS;

function mount(el: React.ReactElement): HTMLElement {
  host = document.createElement("div");
  document.body.appendChild(host);
  root = createRoot(host);
  act(() => root!.render(<ToastProvider>{el}</ToastProvider>));
  return host;
}
const flush = () => act(async () => { await new Promise((r) => setTimeout(r, 0)); });
const json = (b: unknown, status = 200) => new Response(JSON.stringify(b), { status });
const q = (id: string) => host!.querySelector(`[data-testid="${id}"]`) as HTMLElement | null;

function pickOption(select: HTMLSelectElement, value: string) {
  act(() => {
    const setter = Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, "value")!.set!;
    setter.call(select, value);
    select.dispatchEvent(new Event("change", { bubbles: true }));
  });
}
const click = (el: Element | null) => act(() => { (el as HTMLElement).click(); });

beforeEach(() => {
  calls.length = 0;
  jobsNow = JOBS;
  vi.stubGlobal("fetch", vi.fn(async (path: string, init?: RequestInit) => {
    const method = init?.method ?? "GET";
    calls.push({ method, path, body: init?.body ? JSON.parse(String(init.body)) : undefined });
    if (path === "/meta") return json(META);
    if (path.startsWith("/jobs?view=applied&importStatus=unknown"))
      return json({ jobs: jobsNow.filter((j) => j.importStatus === "unknown") });
    if (path.startsWith("/jobs?")) return json({ jobs: jobsNow });
    if (path.startsWith("/funnel")) return json(FUNNEL);
    if (method !== "GET") return json({ job: JOBS[0] });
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

describe("moveTargets", () => {
  it("maps columns to stages and uses to_apply for In progress", () => {
    expect(moveTargets(META, "applied").map((t) => [t.stage, t.to])).toEqual([
      ["screen", "screening"], ["interview", "interview"], ["offer", "offer"], ["rejected", "rejected"],
    ]);
    expect(moveTargets(META, "removed").map((t) => [t.stage, t.to])).toEqual([["in_progress", "queue"]]);
    expect(moveTargets(META, "queue").map((t) => [t.stage, t.to])).toEqual([["skipped", "removed"]]);
    expect(moveTargets(META, "rejected").map((t) => t.stage)).toEqual(["screen", "interview"]);
  });
  it("offers In progress as to_apply when both columns are reachable", () => {
    const meta = { ...META, transitions: { ...META.transitions, applied: ["queue", "to_apply", "screening"] as typeof META.transitions.applied } };
    const t = moveTargets(meta, "applied");
    expect(t.find((x) => x.stage === "in_progress")?.to).toBe("to_apply");
  });
});

describe("In progress and Applied lists", () => {
  it("shows next-step chips and status chips", () => {
    const h = mount(<InProgressTab jobs={JOBS.filter((j) => j.column === "queue" || j.column === "to_apply")} />);
    expect(h.textContent).toContain("Next: Reach");
    expect(h.textContent).toContain("Next: Decide");
    expect(h.textContent).toContain("Needs review");
  });
  it("shows the empty text", () => {
    const h = mount(<InProgressTab jobs={[]} />);
    expect(h.textContent).toContain("Nothing yet. Evaluate a job in Discover");
  });
  it("names Applied day N and stage chips", () => {
    const now = Date.parse("2026-11-09T12:00:00Z");
    expect(appliedChip(JOBS[2]!, now).text).toBe("Applied · day 9");
    expect(appliedChip(JOBS[3]!, now).text).toBe("Screen");
    expect(appliedChip(JOBS[4]!, now).text).toBe("Offer · pending");
  });
  it("Set status panel lists unknown rows, PATCHes, and drops the row", async () => {
    const h = mount(<AppliedTab jobs={JOBS.filter((j) => j.column === "applied" || j.column === "screening")} onChanged={() => {}} />);
    await flush();
    expect(q("jobs-setstatus")?.textContent).toContain("Set status for past applications · 1 left");
    expect(h.querySelector("[data-testid=job-row-8]")).toBeNull(); // not duplicated in the list
    jobsNow = JOBS.filter((j) => j.id !== 8);
    pickOption(h.querySelector("select")!, "Screen");
    click(h.querySelector("button[aria-label^='Set status']"));
    await flush();
    await flush();
    expect(calls.find((c) => c.method === "PATCH")).toMatchObject({ path: "/jobs/8/import-status", body: { status: "Screen" } });
    expect(q("jobs-setstatus")).toBeNull();
    expect(document.querySelector("[data-testid=toast]")?.textContent).toBe("Moved to Screen.");
  });
});

describe("BoardTab", () => {
  it("renders seven columns with counts and outcome chips, and closed jobs behind the toggle", async () => {
    mount(<BoardTab onChanged={() => {}} />);
    await flush();
    await flush();
    expect(host!.querySelectorAll("[data-testid^=board-col-]").length).toBe(7);
    expect(q("board-count-in_progress")?.textContent).toBe("2");
    expect(q("board-count-applied")?.textContent).toBe("2"); // incl. the imported unknown row
    expect(q("board-card-6")?.textContent).toContain("Rejected after screen");
    expect(q("board-card-5")?.textContent).toContain("Offer · pending");
    expect(q("board-card-7")).toBeNull();
    expect(q("board-closed-toggle")?.textContent).toBe("Closed (1)");
    click(q("board-closed-toggle"));
    expect(q("board-closed-7")?.textContent).toContain("Support Engineer");
  });

  it("Rejected asks 'Rejected from?' preselected from meta and sends rejectionOutcome", async () => {
    mount(<BoardTab onChanged={() => {}} />);
    await flush();
    await flush();
    pickOption(q("board-move-4")!.closest("select")!, "rejected");
    const dlg = q("jobs-outcome-dialog")!;
    expect(dlg.textContent).toContain("Rejected from?");
    const checked = dlg.querySelector("input:checked")!.parentElement!.textContent;
    expect(checked).toBe("After screen");
    click(dlg.querySelectorAll("input")[2]!);
    click(q("jobs-outcome-confirm"));
    await flush();
    expect(calls.find((c) => c.path === "/jobs/4/move")?.body).toEqual({ to: "rejected", rejectionOutcome: "rejected_after_interview" });
  });

  it("Offer asks 'Offer outcome?' and sends offerOutcome", async () => {
    mount(<BoardTab onChanged={() => {}} />);
    await flush();
    await flush();
    pickOption(q("board-move-3")!.closest("select")!, "offer");
    expect(q("jobs-outcome-dialog")?.textContent).toContain("Offer outcome?");
    click(q("jobs-outcome-dialog")!.querySelectorAll("input")[1]!);
    click(q("jobs-outcome-confirm"));
    await flush();
    expect(calls.find((c) => c.path === "/jobs/3/move")?.body).toEqual({ to: "offer", offerOutcome: "accepted" });
  });

  it("a plain move sends only the target, and 409 reloads with the stale toast", async () => {
    (fetch as ReturnType<typeof vi.fn>).mockImplementation(async (path: string, init?: RequestInit) => {
      const method = init?.method ?? "GET";
      calls.push({ method, path, body: init?.body ? JSON.parse(String(init.body)) : undefined });
      if (path === "/meta") return json(META);
      if (method === "POST") return json({ detail: "stale" }, 409);
      return json({ jobs: JOBS });
    });
    mount(<BoardTab onChanged={() => {}} />);
    await flush();
    await flush();
    pickOption(q("board-move-3")!.closest("select")!, "screen");
    await flush();
    await flush();
    expect(calls.find((c) => c.path === "/jobs/3/move")?.body).toEqual({ to: "screening" });
    expect(document.querySelector("[data-testid=toast]")?.textContent).toBe("This job changed since you opened it. Reloaded.");
    expect(calls.filter((c) => c.path === "/jobs?view=all").length).toBe(2);
  });
});

describe("FunnelPanel", () => {
  it("draws the four bars and the reading line", async () => {
    mount(<FunnelPanel />);
    await flush();
    expect(q("funnel-n-applied")?.textContent).toBe("8");
    expect(q("funnel-n-screening")?.textContent).toBe("1");
    expect(q("funnel-reading")?.textContent).toContain("Applied → screen is low");
    expect(calls[0]?.path).toMatch(/^\/funnel\?from=\d{4}-\d{2}-\d{2}$/);
  });
  it("reading handles empty and healthy ranges", () => {
    expect(reading({ ...FUNNEL, stages: [] })).toBe("Nothing applied in this range yet.");
    expect(reading({ ...FUNNEL, stages: [{ column: "applied", reached: 4, conversionFromPrev: null }, { column: "screening", reached: 2, conversionFromPrev: 0.5 }] })).toBe("2 of 4 applications reached a screen.");
  });
});
