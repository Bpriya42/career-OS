// TP §4.2. Existing fields kept; Health and Meta extended. SettingsOut, Spend and Provider moved from core.
import type { ClosedOutcome, Column, RejectionOutcome } from "./core";
import type { ISODate, TaskOut } from "./common";

export interface Health {
  ok: boolean;
  profile: string;
  latex: string;
  apiKey: boolean; // ANTHROPIC_API_KEY set
  openaiKey: boolean; // OPENAI_API_KEY set
  rules: string;
  twin: { ok: boolean; root: string; gitRepo: boolean; detail: string };
  node: { ok: boolean; version: string | null }; // Phase B fills; Phase A returns ok=false, version=null
  careerOps: { ok: boolean; commit: string | null; nodeModules: boolean; playwright: boolean }; // Phase B
  web: { built: boolean };
}

export type StageKey = "in_progress" | "applied" | "screen" | "interview" | "offer" | "rejected" | "skipped";
export type OfferOutcome = "pending" | "accepted" | "declined";

export interface Meta {
  columns: Column[];
  labels: Record<Column, string>;
  transitions: Record<Column, Column[]>;
  closableFrom: Column[];
  closedOutcomes: Record<ClosedOutcome, string>;
  rejectionOutcomes: Record<RejectionOutcome, string>;
  rejectionFrom: Partial<Record<Column, RejectionOutcome>>;
  thresholds: Record<string, number>;
  stageOf: Record<Column, StageKey>; // queue,to_apply→in_progress; removed→skipped; …
  stageLabels: Record<StageKey, string>; // "In progress", "Applied", "Screen", "Interview", "Offer", "Rejected", "Skipped"
  boardColumns: StageKey[]; // order of Board view columns
  offerOutcomes: Record<OfferOutcome, string>; // pending → "Pending", accepted → "Accepted", declined → "Declined"
}

export type AgentState = "idle" | "screening" | "building" | "scanning" | "working";
export interface StatusOut {
  agent: { state: AgentState; detail: string | null }; // "Building resume · Cohere Health"
  spend: { monthUsd: number; capUsd: number };
  scan: { lastAt: ISODate | null; nextAt: ISODate | null; running: boolean }; // Phase A: all null/false
  nothingSent: true;
}

export type EstimateAction =
  | "screen" | "tailor" | "cover_letter" | "answer" | "note" | "followup" | "contest" | "resume_edit" | "eval_replay";
export interface EstimateOut {
  action: EstimateAction;
  count: number;
  usd: number; // total for count items
  perItemUsd: number;
  model: string;
  basis: "history" | "typical"; // history = mean cost of the last 20 ok calls of that prompt; typical = rules/pricing.json typicalTokens
}

export interface TaskList { tasks: TaskOut[] }

export type CopyTarget = "contact_step" | "followup" | "job_question" | "cover_letter";
export interface CopySignal { targetType: CopyTarget; targetId: number; text: string }

export type Provider = "anthropic" | "openai";

/** GET/PATCH /settings. `models` lists the priced model IDs per provider (rules/pricing.json). */
export interface SettingsOut {
  values: Record<string, string>;
  models: Record<Provider, string[]>;
  keys: Record<Provider, boolean>;
  resumed?: number; // PATCH: jobs paused by the cap that a raised cap sent back to their step
}

/** One row of month-to-date spend: a pipeline step (llm_calls.purpose) on one model. */
export interface SpendRow {
  step: string;
  provider: string;
  model: string;
  calls: number;
  usd: number;
}

/** GET /spend: this calendar month (UTC) against the cap. */
export interface Spend {
  monthUsd: number;
  capUsd: number;
  calls: number;
  byStep: SpendRow[]; // most expensive first
}
