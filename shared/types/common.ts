// Shared by every area (TP §4.0.4, §4.1).
export type ISODate = string;
export type LocalDay = string;

export type ErrorCode =
  | "spend_cap" | "stale" | "duplicate" | "busy" | "truth_blocked" | "cap_daily_notes"
  | "not_allowed" | "dev_disabled" | "dependency_missing" | "not_implemented";
export interface ErrorOut { detail: string; code: ErrorCode | null }

export type TaskKind =
  | "scan" | "retry_board" | "retry_all" | "discover_ats" | "discover_new" | "company_funded"
  | "linkedin_join" | "evaluate_batch" | "liveness" | "housekeeping";
export type TaskStatus = "queued" | "running" | "succeeded" | "failed" | "cancelled";
export interface TaskOut {
  id: number;
  kind: TaskKind;
  status: TaskStatus;
  requestedAt: ISODate;
  startedAt: ISODate | null;
  finishedAt: ISODate | null;
  error: string | null;
  result: Record<string, unknown> | null; // shape per kind, documented where the task is started
}
export type SubjectType =
  | "job" | "contact" | "campaign" | "scan_result" | "followup" | "reply" | "today_item" | "eval" | "none";
export interface SubjectRef { type: SubjectType; id: number | null }
/** USD, 4 decimals max. */
export type Money = number;
