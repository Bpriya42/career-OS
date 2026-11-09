import { describe, expect, it } from "vitest";
import type { FunnelReport } from "@shared/types";

describe("FunnelReport contract (TP §4.17)", () => {
  it("carries an offer stage and offers counts", () => {
    const report = {
      stages: [
        { column: "interview", reached: 3, conversionFromPrev: 0.5 },
        { column: "offer", reached: 2, conversionFromPrev: 0.67 },
      ],
      rejected: { rejected_direct: 0, rejected_after_screen: 0, rejected_after_interview: 0 },
      removed: {},
      closed: { accepted: 0, withdrew: 0, closed_business_needs: 0 },
      borderlineAwaiting: 0,
      offers: { pending: 1, accepted: 1, declined: 0 },
      options: { sources: [], lanes: [], laneLabels: {}, companies: [] },
    } satisfies FunnelReport;
    expect(report.offers.pending).toBe(1);
    expect(report.stages[1].column).toBe("offer");
  });
});
