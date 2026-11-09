// Shared typed fixtures for the Jobs component tests.
import type { FunnelReport, JobSummary, Meta } from "@shared/types";
import fixture from "../test/fixtures/jobs.json";

export const JOBS = fixture as JobSummary[];

export const META = {
  columns: ["queue", "to_apply", "applied", "screening", "interview", "offer", "rejected", "removed"],
  labels: {
    queue: "Queue", to_apply: "To apply", applied: "Applied", screening: "Screening", interview: "Interview",
    offer: "Offer", rejected: "Rejected", removed: "Removed",
  },
  transitions: {
    queue: ["to_apply", "removed"],
    to_apply: ["queue", "applied", "removed"],
    applied: ["screening", "interview", "offer", "rejected"],
    screening: ["interview", "offer", "rejected"],
    interview: ["offer", "rejected"],
    offer: ["rejected"],
    rejected: ["screening", "interview"],
    removed: ["queue"],
  },
  closableFrom: ["applied", "screening", "interview", "offer"],
  closedOutcomes: { accepted: "Accepted", withdrew: "Withdrew", closed_business_needs: "Closed — business needs" },
  rejectionOutcomes: {
    rejected_direct: "Rejected — no screen",
    rejected_after_screen: "Rejected after screen",
    rejected_after_interview: "Rejected after interview",
  },
  rejectionFrom: { applied: "rejected_direct", screening: "rejected_after_screen", interview: "rejected_after_interview", offer: "rejected_after_interview" },
  thresholds: { passCutoff: 70 },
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
} satisfies Meta;

export const FUNNEL = {
  stages: [
    { column: "queue", reached: 9, conversionFromPrev: null },
    { column: "applied", reached: 8, conversionFromPrev: 0.89 },
    { column: "screening", reached: 1, conversionFromPrev: 0.12 },
    { column: "interview", reached: 1, conversionFromPrev: 1 },
    { column: "offer", reached: 0, conversionFromPrev: 0 },
  ],
  rejected: { rejected_direct: 0, rejected_after_screen: 1, rejected_after_interview: 0 },
  removed: {},
  closed: { accepted: 0, withdrew: 0, closed_business_needs: 0 },
  borderlineAwaiting: 0,
  offers: { pending: 0, accepted: 0, declined: 0 },
  options: { sources: [], lanes: [], laneLabels: {}, companies: [] },
} satisfies FunnelReport;
