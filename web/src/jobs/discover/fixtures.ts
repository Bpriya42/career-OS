// Typed synthetic fixtures for the Discover tests (TP §4.5, §4.6). Made-up employers only.
import type { BoardHealthOut, DiscoverOut, FilteredOut, ScanResultRow, ScanStatus } from "@shared/types";

export function row(over: Partial<ScanResultRow> & { id: number }): ScanResultRow {
  return {
    title: `Role ${over.id}`, company: "Globex Labs", companyId: 1, companyTier: "B", location: "Remote US",
    portal: "greenhouse", sourceLabel: "Company board", url: `https://example.com/jobs/${over.id}`,
    postedAt: null, firstSeen: "2026-11-10", fresh: false, group: "worth", groupReason: "title matches AI Engineer",
    signals: { warmCount: 0, repostCount: 0, aboveBand: false, triggerContactIds: [] }, jobId: null, ...over,
  };
}

export const SCAN: ScanStatus = {
  lastRun: {
    id: 7, trigger: "schedule", status: "ok", startedAt: "2026-11-10T07:00:00", finishedAt: "2026-11-10T07:04:00",
    scanned: 214, found: 126, filtered: 28, duplicates: 80, added: 18, closedDropped: 5, boardErrors: 1, costUsd: 0,
  },
  nextAt: "2026-11-10T13:00:00", running: false, taskId: null, companies: 214, boards: 6,
};

export const DISCOVER: DiscoverOut = {
  scan: SCAN,
  groups: {
    worth: [
      row({ id: 1, title: "Software Engineer I", fresh: true, postedAt: new Date(Date.now() - 9 * 3600_000).toISOString(), companyTier: "A", signals: { warmCount: 2, repostCount: 1, aboveBand: true, triggerContactIds: [] } }),
      row({ id: 2, title: "AI Engineer", signals: { warmCount: 0, repostCount: 0, aboveBand: true, triggerContactIds: [] } }),
      row({ id: 3, title: "Platform Engineer", signals: { warmCount: 0, repostCount: 1, aboveBand: false, triggerContactIds: [] } }),
    ],
    maybe: [row({ id: 4, title: "Applied Researcher", group: "maybe" }), row({ id: 5, title: "ML Engineer II", group: "maybe" })],
    skip: [row({ id: 6, title: "Sales Engineer", group: "skip" }), row({ id: 7, title: "Account Executive", group: "skip" })],
  },
  filteredCount: 4,
  evaluateAll: { count: 3, estimateUsd: 0.03 },
};

export const FILTERED: FilteredOut = {
  runId: 7,
  reasons: [
    { status: "skipped_title", label: "Senior / off-target title", count: 3 },
    { status: "skipped_location", label: "Outside your locations", count: 1 },
  ],
  rows: [
    row({ id: 11, title: "Staff Engineer", group: "filtered" }),
    row({ id: 12, title: "Principal Engineer", group: "filtered" }),
    row({ id: 13, title: "Senior Engineer", group: "filtered" }),
    row({ id: 14, title: "Engineer, London", group: "filtered" }),
  ],
};

export const BOARDS: BoardHealthOut = {
  failing: [
    { companyId: 21, name: "Initech Example", reason: "No answer for 3 days", since: "2026-11-07T00:00:00", status: "not_responding", taskId: null },
    { companyId: 22, name: "Umbrella Example", reason: "Board returned 404", since: "2026-11-08T00:00:00", status: "moved", taskId: null },
  ],
  working: 5,
};
