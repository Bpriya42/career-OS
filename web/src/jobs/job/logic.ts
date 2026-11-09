// Pure helpers for the job page: what each Decide tile says, which actions apply, which tab is "back".
import { ago } from "@shared/format";
import type { JobsTab } from "@shared/routes";
import type { GateName, GateOut, Job, JobDetail } from "@shared/types";
import { apiSend } from "../../lib/api";

export const GATE_LABEL: Record<GateName, string> = {
  seniority_title: "Seniority title",
  location: "Location",
  experience_required: "Experience required",
  work_authorization: "Work authorization",
};

export interface Tile { label: string; headline: string; detail: string; tone?: "warn" | "ink" | "bad" }

export const span = (low: number, high: number | null): string =>
  high == null || high === low ? `${low}` : `${low}–${high}`;

export function postedAge(job: Pick<Job, "postedAt">): string {
  return job.postedAt ? `posted ${ago(job.postedAt)}` : "posted date unknown";
}

export function eligibilityTile(job: Job): Tile {
  const gates: GateOut[] = job.gateResults;
  if (gates.length === 0) return { label: "Eligibility", headline: "Not screened yet", detail: "Screening has not finished." };
  const bad = gates.find((g) => g.outcome === "fail") ?? gates.find((g) => g.outcome === "unclear");
  if (bad) {
    const head = bad.outcome === "fail" ? "Fail" : "Unclear";
    return {
      label: "Eligibility",
      headline: `${head} · ${GATE_LABEL[bad.gate] ?? bad.gate}`,
      detail: bad.evidenceLine ? `“${bad.evidenceLine}”` : bad.note || bad.category.replaceAll("_", " "),
      tone: "bad",
    };
  }
  const pass = gates.filter((g) => g.outcome === "pass").length;
  return { label: "Eligibility", headline: `Pass · ${pass}/${gates.length}`, detail: "All gates passed." };
}

const GAP_LABELS = new Set(["Missing", "Unknown", "Unverified"]);

export function capabilityTile(job: Job): Tile {
  if (job.fitTotal == null) return { label: "Capability", headline: "—", detail: "No capability score yet." };
  const reqs = job.fitBreakdown?.requirements ?? [];
  const gap =
    reqs.find((r) => r.importance === "core" && GAP_LABELS.has(r.label)) ??
    reqs.find((r) => GAP_LABELS.has(r.label));
  return {
    label: "Capability",
    headline: span(job.fitTotal, job.fitHigh),
    detail: gap ? `Gap: ${gap.requirement}` : "No gap found against the JD.",
  };
}

export function preferenceTile(job: Job): Tile {
  const b = job.fitBreakdown;
  if (!b || b.preferenceScore == null) return { label: "Preference", headline: "—", detail: "No preference reading yet." };
  const top = [...b.preferences].sort((a, c) => c.points - a.points)[0];
  return {
    label: "Preference",
    headline: `${b.preferenceScore}/${b.preferenceMax ?? 0}`,
    detail: top ? `${top.label}: ${top.rating}` : "",
  };
}

export function accessTile(detail: Pick<JobDetail, "contacts">): Tile {
  const n = detail.contacts.length;
  if (n === 0) return { label: "Access", headline: "Cold", detail: "No one on file yet", tone: "warn" };
  return { label: "Access", headline: "Warm", detail: n === 1 ? "You know 1 person" : `You know ${n} people` };
}

export function actionTile(job: Job): Tile {
  return { label: "Action", headline: job.verdict ?? "Not decided yet", detail: postedAge(job), tone: "ink" };
}

export type DecideAction = "approve" | "remove" | "override" | "rescreen" | "retry";

export const ACTION_LABEL: Record<DecideAction, string> = {
  approve: "Generate anyway",
  remove: "Remove",
  override: "Generate anyway (override)",
  rescreen: "Re-screen",
  retry: "Retry",
};

/** Today's actions for a job in Decide, by what the service stored. */
export function decideActions(job: Pick<Job, "column" | "processingStatus" | "removalReason">): DecideAction[] {
  if (job.processingStatus === "needs_review") return ["approve", "remove"];
  if (job.column === "removed" && job.removalReason === "gate_failed") return ["override", "rescreen"];
  if (job.processingStatus === "screening_failed") return ["retry"];
  return [];
}

export const isBuilding = (s: Job["processingStatus"]): boolean => s === "awaiting_generation" || s === "generating";
/** The service is (or is about to be) working on the job: keep polling. */
export const isBusy = (s: Job["processingStatus"]): boolean =>
  s === "screening" || s === "generating" || s === "awaiting_screening" || s === "awaiting_generation";

export function backTab(job: Pick<Job, "column">): JobsTab {
  return ["applied", "screening", "interview", "offer", "rejected"].includes(job.column) ? "applied" : "in-progress";
}

export async function runJobAction(id: number, action: DecideAction | "retry"): Promise<string | null> {
  try {
    await apiSend("POST", `/jobs/${id}/${action}`, action === "remove" || action === "override" ? {} : undefined);
    return null;
  } catch (e) {
    return e instanceof Error ? e.message : String(e);
  }
}

export function latestVersion(d: Pick<JobDetail, "artifacts">, kind: string): number | null {
  const vs = d.artifacts.filter((a) => a.kind === kind).map((a) => a.version);
  return vs.length ? Math.max(...vs) : null;
}
