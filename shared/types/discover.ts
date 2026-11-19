import type { ISODate, LocalDay } from "./common";

export type TriageGroup = "worth" | "maybe" | "skip" | "filtered";
export interface ScanRunOut {
  id: number; trigger: "schedule" | "manual" | "retry"; status: "running" | "ok" | "partial" | "failed";
  startedAt: ISODate; finishedAt: ISODate | null;
  scanned: number; found: number; filtered: number; duplicates: number; added: number;
  closedDropped: number; boardErrors: number; costUsd: 0;
}
export interface ScanStatus {
  lastRun: ScanRunOut | null;
  nextAt: ISODate | null;
  running: boolean;
  taskId: number | null;
  companies: number;          // enabled tracked companies
  boards: number;             // distinct providers among them
}
export interface ResultSignals { warmCount: number; repostCount: number; aboveBand: boolean; triggerContactIds: number[] }
export interface ScanResultRow {
  id: number;
  title: string;
  company: string;
  companyId: number | null;
  companyTier: "A" | "B" | "C" | null;
  location: string;
  portal: string;             // provider id from career-ops, e.g. "greenhouse"
  sourceLabel: string;        // "Company board", "LinkedIn alert", "HN Who's hiring", "Built In", "Remote Rocketship"
  url: string;
  postedAt: ISODate | null;
  firstSeen: LocalDay;
  fresh: boolean;             // posted < 24 h ago
  group: TriageGroup;
  groupReason: string;        // one line, e.g. "title matches Agentic AI Engineer · US remote"
  signals: ResultSignals;
  jobId: number | null;
}
export interface DiscoverOut {
  scan: ScanStatus;
  groups: { worth: ScanResultRow[]; maybe: ScanResultRow[]; skip: ScanResultRow[] };
  filteredCount: number;
  evaluateAll: { count: number; estimateUsd: number };
}
export interface FilteredReason { status: string; label: string; count: number }   // status = career-ops co_status
export interface FilteredOut { runId: number | null; reasons: FilteredReason[]; rows: ScanResultRow[] }
export interface AlertImportOut { added: number; already: number; found: number; message: string }
