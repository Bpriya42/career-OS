import type { GateName, JobSummary } from "./core";

export interface InstantGate { gate: GateName; outcome: "pass" | "fail" | "unclear"; note: string }
export interface InstantCheck {
  gates: InstantGate[];
  capabilityHint: string | null;     // e.g. "Lane: Agentic AI Engineer" from lane title rules
  peopleCount: number;               // contacts at this company (normalised)
  duplicates: JobSummary[];
}
