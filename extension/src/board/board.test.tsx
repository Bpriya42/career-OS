// @vitest-environment jsdom
import { act } from "react";
import { createRoot } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { JobSummary, Meta } from "../types";
import { App } from "./App";
import { postingAge } from "./Card";
import { canDrop } from "./moves";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

const meta: Meta = {
  columns: ["queue", "to_apply", "applied", "screening", "interview", "rejected", "removed"],
  labels: {
    queue: "Queue",
    to_apply: "To Apply",
    applied: "Applied",
    screening: "Screening",
    interview: "Interview",
    offer: "Offer",
    rejected: "Rejected",
    removed: "Removed",
  },
  transitions: {
    queue: ["removed"],
    to_apply: ["applied", "removed", "queue"],
    applied: ["screening", "interview", "rejected", "to_apply"],
    screening: ["interview", "rejected", "applied"],
    interview: ["rejected", "screening"],
    offer: [],
    rejected: ["applied", "screening", "interview"],
    removed: ["queue", "to_apply"],
  },
  closableFrom: ["applied", "screening", "interview"],
  closedOutcomes: { accepted: "Accepted", withdrew: "Withdrew", closed_business_needs: "Closed — business needs" },
  rejectionOutcomes: {
    rejected_direct: "Rejected — no screen",
    rejected_after_screen: "Rejected after screen",
    rejected_after_interview: "Rejected after interview",
  },
  rejectionFrom: { applied: "rejected_direct", screening: "rejected_after_screen", interview: "rejected_after_interview" },
  thresholds: { freshPostingHours: 24 },
  stageOf: {
    queue: "in_progress", to_apply: "in_progress", applied: "applied", screening: "screen", interview: "interview",
    offer: "offer", rejected: "rejected", removed: "skipped",
  },
  stageLabels: {
    in_progress: "In progress", applied: "Applied", screen: "Screen", interview: "Interview", offer: "Offer",
    rejected: "Rejected", skipped: "Skipped",
  },
  boardColumns: ["in_progress", "applied", "screen", "interview", "offer", "rejected", "skipped"],
  offerOutcomes: { pending: "Pending", accepted: "Accepted", declined: "Declined" },
};

const card = (over: Partial<JobSummary>): JobSummary =>
  ({
    id: 1,
    title: "Machine Learning Engineer",
    company: "Acme Robotics",
    location: "Boston, MA",
    workMode: "onsite",
    column: "screening",
    processingStatus: "none",
    statusDetail: null,
    reviewReasons: [],
    fitTotal: null,
    fitHigh: null,
    likelihoodBand: null,
    verdict: null,
    referralFirst: false,
    firstMove: null,
    resumeScore: null,
    truthfulness: null,
    softFlags: [],
    postedAt: null,
    capturedAt: "2026-10-29T14:02:11Z",
    contactCount: 0,
    laneLabel: null,
    sameCompanyCount: 1,
    rejectionOutcome: null,
    closedOutcome: null,
    ...over,
  }) as JobSummary;

describe("rules come from /meta", () => {
  it("checks drops against meta.transitions", () => {
    expect(canDrop(meta, "queue", "removed")).toBe(true);
    expect(canDrop(meta, "queue", "applied")).toBe(false);
    expect(canDrop(meta, "applied", "applied")).toBe(false);
  });

  it("formats posting age", () => {
    const now = Date.parse("2026-10-30T12:00:00Z");
    expect(postingAge("2026-10-30T07:00:00Z", now)?.text).toBe("Posted 5 h ago");
    expect(postingAge("2026-10-27T12:00:00Z", now)?.text).toBe("Posted 3 d ago");
    expect(postingAge(null, now)).toBeNull();
  });
});

describe("board", () => {
  let root: ReturnType<typeof createRoot>;
  let host: HTMLDivElement;
  const fetchMock = vi.fn();

  beforeEach(() => {
    vi.stubGlobal("chrome", { storage: { local: { get: async () => ({ port: 4317, token: "t" }) } } });
    vi.stubGlobal("fetch", fetchMock);
    fetchMock.mockImplementation(async (url: string, init?: RequestInit) => {
      const path = url.replace("http://127.0.0.1:4317", "");
      const json = (body: unknown) => new Response(JSON.stringify(body), { status: 200 });
      if (path === "/meta") return json(meta);
      if (path === "/jobs") {
        return json({
          jobs: [
            card({}),
            card({ id: 2, title: "Data Engineer", column: "removed" }),
            card({ id: 3, closedOutcome: "withdrew", column: "applied", closedAt: "2026-10-20T10:00:00Z" }),
            card({ id: 4, title: "Applied Scientist", company: "Globex Labs", closedOutcome: "accepted", column: "interview", closedAt: "2026-10-28T10:00:00Z" }),
          ],
        });
      }
      if (path === "/jobs/1/move" && init?.method === "POST") return json({ job: card({ column: "rejected" }) });
      return new Response("{}", { status: 404 });
    });
    host = document.createElement("div");
    document.body.appendChild(host);
    root = createRoot(host);
  });

  afterEach(() => {
    act(() => root.unmount());
    host.remove();
    vi.unstubAllGlobals();
    fetchMock.mockReset();
  });

  const settle = () => act(async () => void (await new Promise((r) => setTimeout(r, 0))));

  it("renders seven columns, hides closed cards, and offers restore on Removed", async () => {
    await act(async () => root.render(<App />));
    await settle();
    const headings = [...host.querySelectorAll(".column h2")].map((h) => h.firstChild?.textContent?.trim());
    expect(headings).toEqual(meta.columns.map((c) => meta.labels[c]));
    expect(host.querySelectorAll(".card")).toHaveLength(2);
    expect(host.textContent).toContain("Archive (2)");
    expect(host.textContent).toContain("Also at Acme Robotics: 1 card");
    const removed = [...host.querySelectorAll(".column")][6];
    expect([...removed.querySelectorAll("button")].map((b) => b.textContent)).toEqual(["Re-screen", "Send to To Apply"]);
  });

  it("lists closed cards in the Archive drawer by outcome, with no Reopen", async () => {
    await act(async () => root.render(<App />));
    await settle();
    const toggle = [...host.querySelectorAll("button")].find((b) => b.textContent === "Archive (2)")!;
    await act(async () => toggle.click());
    const drawer = host.querySelector("aside[aria-label=Archive]")!;
    const groups = [...drawer.querySelectorAll(".archive-group")].map((g) => g.getAttribute("data-outcome"));
    expect(groups).toEqual(["accepted", "withdrew"]); // empty outcomes are not shown
    const accepted = drawer.querySelector("[data-outcome=accepted]")!.textContent!;
    expect(accepted).toContain("Applied Scientist · Globex Labs");
    expect(accepted).toContain("from Interview · closed");
    expect(drawer.querySelector("[data-outcome=withdrew]")!.textContent).toContain("from Applied");
    expect([...drawer.querySelectorAll("button")].map((b) => b.textContent)).toEqual(["Close"]);
    await act(async () => (drawer.querySelector(".archive-item") as HTMLElement).click());
    expect(location.hash).toBe("#job=4");
    history.replaceState(null, "", location.pathname);
  });

  it("dropping on Rejected shows the derived outcome, then posts the move", async () => {
    await act(async () => root.render(<App />));
    await settle();
    const cardEl = host.querySelector(".card")!;
    const cols = [...host.querySelectorAll(".column")];
    const dt = { setData: vi.fn(), effectAllowed: "" };
    await act(async () => {
      cardEl.dispatchEvent(Object.assign(new Event("dragstart", { bubbles: true }), { dataTransfer: dt }));
    });
    expect(cols[0].className).toContain("drop-no"); // screening → queue is not allowed
    expect(cols[5].className).toContain("drop-ok");
    await act(async () => {
      cols[5].dispatchEvent(new Event("drop", { bubbles: true, cancelable: true }));
    });
    expect(host.textContent).toContain("Rejected from Screening → recorded as rejected_after_screen");
    const confirm = [...host.querySelectorAll("button")].find((b) => b.textContent === "Move to Rejected")!;
    await act(async () => confirm.click());
    await settle();
    const moveCall = fetchMock.mock.calls.find(([u]) => String(u).endsWith("/jobs/1/move"));
    expect(JSON.parse(moveCall![1].body)).toEqual({ to: "rejected" });
  });
});
