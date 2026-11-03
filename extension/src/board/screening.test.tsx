// @vitest-environment jsdom
// Board screening UI (plan §12.6): status chips, Approve/Remove, Retry with status_detail, spend, Screening tab.
import { act } from "react";
import { createRoot } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { Job, JobSummary, Meta } from "../types";
import { actionsFor, fitBand } from "./actions";
import { App } from "./App";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

const meta: Meta = {
  columns: ["queue", "to_apply", "applied", "screening", "interview", "rejected", "removed"],
  labels: {
    queue: "Queue",
    to_apply: "To Apply",
    applied: "Applied",
    screening: "Screening",
    interview: "Interview",
    rejected: "Rejected",
    removed: "Removed",
  },
  transitions: {
    queue: ["removed"],
    to_apply: ["applied", "removed", "queue"],
    applied: ["screening", "interview", "rejected", "to_apply"],
    screening: ["interview", "rejected", "applied"],
    interview: ["rejected", "screening"],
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
  thresholds: { passCutoff: 60, reviewBandFloor: 50, freshPostingHours: 24 },
};

const card = (over: Partial<Job>): Job =>
  ({
    id: 1,
    title: "Machine Learning Engineer",
    company: "Acme Robotics",
    location: "Boston, MA",
    workMode: "hybrid",
    column: "queue",
    processingStatus: "awaiting_screening",
    statusDetail: null,
    reviewReasons: [],
    fitTotal: null,
    likelihoodBand: null,
    verdict: null,
    referralFirst: false,
    firstMove: null,
    resumeScore: null,
    truthfulness: null,
    softFlags: [],
    postedAt: null,
    capturedAt: "2026-11-01T14:02:11Z",
    contactCount: 0,
    laneLabel: "AI/ML Engineer",
    sameCompanyCount: 0,
    rejectionOutcome: null,
    closedOutcome: null,
    removalReason: null,
    removalDetail: null,
    url: "",
    jdText: "",
    salaryMin: null,
    salaryMax: null,
    salaryCurrency: null,
    postedAtDateOnly: false,
    signals: "",
    source: "manual",
    employmentType: "",
    rejectedFrom: null,
    closedAt: null,
    gateOverride: false,
    laneSecondaryLabel: null,
    gateResults: [],
    fitBreakdown: null,
    stem: null,
    notes: "",
    updatedAt: "2026-11-01T14:02:11Z",
    ...over,
  }) as Job;

const review = card({
  id: 1,
  processingStatus: "needs_review",
  fitTotal: 55,
  reviewReasons: ["score_borderline:55"],
  statusDetail: "borderline 55",
  softFlags: [{ kind: "salary_below_floor", detail: "Listed max $80,000 < $90,000" }],
  gateResults: [
    { gate: "seniority_title", outcome: "pass", category: "no_match", evidenceLine: null, decidedBy: "code", note: "" },
    {
      gate: "work_authorization",
      outcome: "unclear",
      category: "no_h1b_sponsorship",
      evidenceLine: "We are unable to sponsor H-1B visas.",
      decidedBy: "model",
      note: "",
    },
  ],
  fitBreakdown: {
    total: 55,
    criteria: [
      { key: "capability", label: "Mandatory capability match", points: 15, max: 30, justification: "Half the must-haves proven" },
      { key: "logistics", label: "Logistics", points: 9, max: 15, justification: "Hybrid in a US metro" },
    ],
  },
});
const failed = card({
  id: 2,
  title: "Data Engineer",
  processingStatus: "screening_failed",
  statusDetail: "API key not set",
});
const gateRemoved = card({
  id: 3,
  title: "Applied ML Engineer",
  column: "removed",
  processingStatus: "none",
  removalReason: "gate_failed",
  removalDetail: "GATE FAILED: work_authorization — We do not offer sponsorship for this role.",
});
const good = card({ id: 4, title: "AI Engineer", processingStatus: "awaiting_generation", fitTotal: 78 });

describe("actions come from the stored status", () => {
  it("offers Approve/Remove, Retry or Generate anyway", () => {
    expect(actionsFor(review)).toEqual(["approve", "remove"]);
    expect(actionsFor(failed)).toEqual(["retry"]);
    expect(actionsFor(card({ processingStatus: "spend_cap_reached" }))).toEqual(["retry"]);
    expect(actionsFor(gateRemoved)).toEqual(["override"]);
    expect(actionsFor(card({ column: "removed", processingStatus: "none", removalReason: "low_score" }))).toEqual([]);
    expect(actionsFor(good)).toEqual([]);
  });

  it("colours fit by the /meta thresholds", () => {
    expect([fitBand(60, meta), fitBand(59, meta), fitBand(50, meta), fitBand(49, meta)]).toEqual([
      "pass",
      "review",
      "review",
      "low",
    ]);
  });
});

describe("board screening UI", () => {
  let root: ReturnType<typeof createRoot>;
  let host: HTMLDivElement;
  const fetchMock = vi.fn();
  const posted: string[] = [];

  beforeEach(() => {
    vi.stubGlobal("chrome", { storage: { local: { get: async () => ({ port: 4317, token: "t" }) } } });
    vi.stubGlobal("fetch", fetchMock);
    fetchMock.mockImplementation(async (url: string, init?: RequestInit) => {
      const path = url.replace("http://127.0.0.1:4317", "");
      const json = (body: unknown) => new Response(JSON.stringify(body), { status: 200 });
      if (init?.method === "POST") {
        posted.push(path);
        return json({ job: good });
      }
      if (path === "/meta") return json(meta);
      if (path === "/spend") return json({ monthUsd: 0.0123, capUsd: 40, calls: 3 });
      if (path === "/jobs") return json({ jobs: [review, failed, gateRemoved, good] as JobSummary[] });
      if (path === "/jobs/1") return json({ job: review, stageEvents: [], contacts: [], artifacts: [], runs: [] });
      return new Response("{}", { status: 404 });
    });
    host = document.createElement("div");
    document.body.appendChild(host);
    root = createRoot(host);
    posted.length = 0;
  });

  afterEach(() => {
    act(() => root.unmount());
    host.remove();
    vi.unstubAllGlobals();
    fetchMock.mockReset();
    history.replaceState(null, "", location.pathname);
  });

  const settle = () => act(async () => void (await new Promise((r) => setTimeout(r, 0))));
  const cardFor = (title: string) =>
    [...host.querySelectorAll(".card")].find((c) => c.querySelector(".card-title")?.textContent === title)!;
  const buttons = (el: Element) => [...el.querySelectorAll("button")].map((b) => b.textContent);

  it("shows status chips, flags, details and the header counts", async () => {
    await act(async () => root.render(<App />));
    await settle();
    expect(host.textContent).toContain("Borderline awaiting: 1");
    expect(host.textContent).toContain("Spend $0.01 / $40.00");

    const r = cardFor("Machine Learning Engineer");
    expect(r.textContent).toContain("Needs review");
    expect(r.textContent).toContain("borderline 55");
    expect(r.querySelector(".fit-review")?.textContent).toBe("Fit 55");
    expect(r.querySelector(".flag")?.getAttribute("title")).toBe("Listed max $80,000 < $90,000");
    expect(buttons(r)).toEqual(["Approve", "Remove"]);

    const f = cardFor("Data Engineer");
    expect(f.textContent).toContain("Screening failed");
    expect(f.textContent).toContain("API key not set");
    expect(buttons(f)).toEqual(["Retry"]);

    const g = cardFor("Applied ML Engineer");
    expect(g.textContent).toContain("GATE FAILED: work_authorization — We do not offer sponsorship for this role.");
    expect(buttons(g)).toEqual(["Generate anyway", "Re-screen", "Send to To Apply"]);

    expect(cardFor("AI Engineer").querySelector(".fit-pass")?.textContent).toBe("Fit 78");
  });

  it("Approve, Remove, Retry and Generate anyway post to the service", async () => {
    await act(async () => root.render(<App />));
    await settle();
    const click = async (title: string, label: string) => {
      const b = [...cardFor(title).querySelectorAll("button")].find((x) => x.textContent === label)!;
      await act(async () => b.click());
      await settle();
    };
    await click("Machine Learning Engineer", "Approve");
    await click("Machine Learning Engineer", "Remove");
    await click("Data Engineer", "Retry");
    await click("Applied ML Engineer", "Generate anyway");
    expect(posted).toEqual(["/jobs/1/approve", "/jobs/1/remove", "/jobs/2/retry", "/jobs/3/override"]);
  });

  it("Screening tab shows gates with quoted lines, flags and the fit breakdown", async () => {
    history.replaceState(null, "", "#job=1");
    await act(async () => root.render(<App />));
    await settle();
    const tab = [...host.querySelectorAll(".tab")].find((t) => t.textContent === "Screening")!;
    await act(async () => (tab as HTMLButtonElement).click());
    const s = host.querySelector(".screening")!;
    expect(s.textContent).toContain("Work authorization");
    expect(s.querySelector("q")?.textContent).toBe("We are unable to sponsor H-1B visas.");
    expect(s.querySelector(".gate-unclear")?.textContent).toBe("unclear");
    expect(s.textContent).toContain("Salary below floor — Listed max $80,000 < $90,000");
    expect(s.textContent).toContain("Half the must-haves proven");
    expect(s.textContent).toContain("15 / 30");
    expect(s.textContent).toContain("55 / 100");
    expect(buttons(s)).toEqual(["Approve", "Remove"]);
  });
});
