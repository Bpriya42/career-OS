// Pipeline actions on a card (plan §9.4, §12.6). The service decides whether each one applies.
import { callService } from "../messages";
import type { JobOut, JobSummary, Meta, ProcessingStatus } from "../types";

export type Action = "approve" | "remove" | "retry" | "override";

export const ACTION_LABEL: Record<Action, string> = {
  approve: "Approve",
  remove: "Remove",
  retry: "Retry",
  override: "Generate anyway",
};

/** Button text; approving a senior title held before screening runs screening rather than generation. */
export function actionLabel(job: Pick<JobSummary, "reviewReasons">, a: Action): string {
  if (a === "approve" && job.reviewReasons.some((r) => r.startsWith("gate_unclear:seniority_title:"))) {
    return "Approve and screen";
  }
  return ACTION_LABEL[a];
}

const RETRYABLE: ProcessingStatus[] = ["screening_failed", "generation_failed", "spend_cap_reached", "needs_attention"];

/** Which actions to offer for a card, from what the service stored on it. */
export function actionsFor(job: Pick<JobSummary, "column" | "processingStatus" | "removalReason">): Action[] {
  if (job.processingStatus === "needs_review") return ["approve", "remove"];
  if (RETRYABLE.includes(job.processingStatus)) return ["retry"];
  if (job.column === "removed" && job.removalReason === "gate_failed") return ["override"];
  return [];
}

export async function runAction(id: number, action: Action): Promise<string | null> {
  const body = action === "remove" || action === "override" ? {} : undefined;
  const r = await callService<JobOut>({ path: `/jobs/${id}/${action}`, method: "POST", body });
  return r.ok ? null : r.error;
}

export const STATUS_LABEL: Partial<Record<ProcessingStatus, string>> = {
  awaiting_screening: "Awaiting screening",
  screening: "Screening…",
  screening_failed: "Screening failed",
  needs_review: "Needs review",
  awaiting_generation: "Awaiting generation",
  generating: "Generating…",
  generation_failed: "Generation failed",
  needs_attention: "Needs attention",
  spend_cap_reached: "Spend cap reached",
};

/** Fit chip colour: pass (≥ cutoff), review band, or below the floor. Thresholds come from /meta. */
export function fitBand(fit: number, meta: Meta): "pass" | "review" | "low" {
  if (fit >= (meta.thresholds.passCutoff ?? 60)) return "pass";
  if (fit >= (meta.thresholds.reviewBandFloor ?? 50)) return "review";
  return "low";
}

/** Card/detail chip text: v2 shows the capability range; rows scored before v2 keep "Fit N". */
export function scoreText(fitTotal: number, fitHigh: number | null): string {
  if (fitHigh == null) return `Fit ${fitTotal}`;
  return fitHigh === fitTotal ? `Capability ${fitTotal}` : `Capability ${fitTotal}–${fitHigh}`;
}

export const FLAG_LABEL: Record<string, string> = {
  salary_below_floor: "Salary below floor",
  senior_title: "Senior title",
  posting_stale: "Stale posting",
  contract_part_time_unpaid: "Contract / part-time",
  single_person_ai_team: "One-person AI team",
  research_only: "Research only",
  level_above_entry: "Level above entry",
  start_date_conflict: "Start date conflict",
  gate_quote_unverified: "Gate quote unverified",
  no_jd_text: "No JD text",
};

export const flagLabel = (kind: string) => FLAG_LABEL[kind] ?? kind.replaceAll("_", " ");
