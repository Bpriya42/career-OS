// TP §4.3. JobSummary's new fields live in core.ts.
import type { ClosedOutcome, Column, RejectionOutcome } from "./core";
import type { OfferOutcome } from "./platform";

export type StepState = "done" | "now" | "todo";
export interface JobSteps { decide: StepState; prepare: StepState; reach: StepState; apply: StepState; followup: StepState }

export interface MoveBody {
  to?: Column;
  closedOutcome?: ClosedOutcome;
  note?: string;
  rejectionOutcome?: RejectionOutcome | null; // overrides the derived outcome ("Rejected from?")
  offerOutcome?: OfferOutcome | null; // used when to = "offer"; default "pending"
}
export interface OfferBody { outcome: OfferOutcome; note?: string | null }
export type ImportedStatus =
  | "Not applied" | "Applied" | "Screen" | "Interview" | "Offer" | "Accepted"
  | "Rejected - no response" | "Rejected after screen" | "Rejected after interview"
  | "Closed - business needs" | "Withdrew" | "Skipped";
export interface ImportStatusBody { status: ImportedStatus }
