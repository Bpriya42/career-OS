// @vitest-environment jsdom
// Funnel page (plan §12.6, FR-19/20): shows what GET /funnel computed and sends the filters as query params.
import { act } from "react";
import { createRoot } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { FunnelReport, Meta } from "../types";
import { Funnel, funnelQuery, pct } from "./Funnel";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

const meta = {
  labels: { queue: "Queue", to_apply: "To Apply", applied: "Applied", screening: "Screening", interview: "Interview" },
  closedOutcomes: { accepted: "Accepted", withdrew: "Withdrew", closed_business_needs: "Closed — business needs" },
  rejectionOutcomes: {
    rejected_direct: "Rejected — no screen",
    rejected_after_screen: "Rejected after screen",
    rejected_after_interview: "Rejected after interview",
  },
} as unknown as Meta;

const report: FunnelReport = {
  stages: [
    { column: "queue", reached: 12, conversionFromPrev: null },
    { column: "to_apply", reached: 7, conversionFromPrev: 0.58 },
    { column: "applied", reached: 6, conversionFromPrev: 0.86 },
    { column: "screening", reached: 4, conversionFromPrev: 0.67 },
    { column: "interview", reached: 3, conversionFromPrev: 0.75 },
  ],
  rejected: { rejected_direct: 2, rejected_after_screen: 1, rejected_after_interview: 2 },
  removed: { gate_failed: 1, low_score: 1, manual: 1, manual_borderline: 1, other: 1 },
  closed: { accepted: 1, withdrew: 1, closed_business_needs: 0 },
  borderlineAwaiting: 1,
  offers: { pending: 0, accepted: 0, declined: 0 },
  options: {
    sources: ["greenhouse", "lever"],
    lanes: ["agentic"],
    laneLabels: { agentic: "Agentic AI Engineer" },
    companies: ["Acme Robotics", "Globex Labs"],
  },
};

describe("helpers", () => {
  it("builds the query from set filters only", () => {
    expect(funnelQuery({})).toBe("/funnel");
    expect(funnelQuery({ from: "2026-10-01", company: "Globex Labs", lane: undefined })).toBe(
      "/funnel?from=2026-10-01&company=Globex+Labs",
    );
    expect(pct(0.58)).toBe("58%");
    expect(pct(null)).toBe("");
  });
});

describe("Funnel", () => {
  let root: ReturnType<typeof createRoot>;
  let host: HTMLDivElement;
  const fetchMock = vi.fn();
  const paths: string[] = [];

  beforeEach(() => {
    vi.stubGlobal("chrome", { storage: { local: { get: async () => ({ port: 4317, token: "t" }) } } });
    vi.stubGlobal("fetch", fetchMock);
    fetchMock.mockImplementation(async (url: string) => {
      paths.push(url.replace("http://127.0.0.1:4317", ""));
      return new Response(JSON.stringify(report), { status: 200 });
    });
    host = document.createElement("div");
    document.body.appendChild(host);
    root = createRoot(host);
    paths.length = 0;
  });

  afterEach(() => {
    act(() => root.unmount());
    host.remove();
    vi.unstubAllGlobals();
    fetchMock.mockReset();
  });

  const flush = () => act(async () => await new Promise((r) => setTimeout(r, 0)));

  it("shows stage bars with conversion, rejections side by side, removed by reason, closed outcomes", async () => {
    await act(async () => root.render(<Funnel meta={meta} />));
    await flush();
    const stages = host.querySelector("[data-testid=stages]")!.textContent!;
    expect(stages).toContain("Queue12");
    expect(stages).toContain("To Apply758% of previous");
    expect(stages).toContain("Interview375% of previous");
    const rejected = [...host.querySelectorAll("[data-testid=rejected] .tile")].map((t) => t.textContent);
    expect(rejected).toEqual(["2Rejected — no screen", "1Rejected after screen", "2Rejected after interview"]);
    expect(host.querySelector("[data-testid=removed]")!.textContent).toContain("Gate failed1");
    expect(host.querySelector("[data-testid=closed]")!.textContent).toContain("1Withdrew");
    expect(host.textContent).toContain("Borderline awaiting review now: 1");
  });

  it("refetches with the chosen filters", async () => {
    await act(async () => root.render(<Funnel meta={meta} />));
    await flush();
    const company = host.querySelector<HTMLSelectElement>("select[aria-label=company]")!;
    expect([...company.options].map((o) => o.value)).toEqual(["", "Acme Robotics", "Globex Labs"]);
    await act(async () => {
      company.value = "Globex Labs";
      company.dispatchEvent(new Event("change", { bubbles: true }));
    });
    await flush();
    expect(paths.at(-1)).toBe("/funnel?company=Globex+Labs");
  });
});
