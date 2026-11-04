// Hand-written mirror of the service's API models (service/src/career_os/domain/models.py, api/*.py).
// tests/api/test_openapi_contract.py snapshots /openapi.json: when it changes, update this file too.

export type Column = "queue" | "to_apply" | "applied" | "screening" | "interview" | "rejected" | "removed";

export type ProcessingStatus =
  | "awaiting_screening"
  | "screening"
  | "screening_failed"
  | "needs_review"
  | "awaiting_generation"
  | "generating"
  | "generation_failed"
  | "needs_attention"
  | "spend_cap_reached"
  | "ready"
  | "none";

export type RejectionOutcome = "rejected_direct" | "rejected_after_screen" | "rejected_after_interview";
export type ClosedOutcome = "accepted" | "withdrew" | "closed_business_needs";
export type Source = "linkedin" | "greenhouse" | "lever" | "ashby" | "workday" | "jsonld" | "manual" | "jobradar";
export type WorkMode = "remote" | "hybrid" | "onsite" | "unknown";
export type Verdict =
  | "Apply now"
  | "Apply as a stretch"
  | "Apply after a specific fix"
  | "Verify before applying"
  | "Keep as backup"
  | "Skip";
export type ContactStatus = "not_contacted" | "messaged" | "replied" | "referral_committed";

/** What capture sends (POST /jobs). Dates are ISO-8601 strings. */
export interface JobDraft {
  title: string;
  company: string;
  location: string;
  workMode: WorkMode;
  url: string | null;
  jdText: string;
  salaryMin: number | null;
  salaryMax: number | null;
  salaryCurrency: string | null;
  postedAt: string | null;
  postedAtDateOnly: boolean;
  signals: string;
  source: Source;
  employmentType: string;
}

export interface JobCreate extends JobDraft {
  force?: boolean;
}

export type JobPatch = Partial<Omit<JobDraft, "source">> & { notes?: string };

export interface FirstMove {
  companyType: "seed_series_a" | "growth" | "big_tech" | "other";
  freshness: "any" | "fresh" | "old";
  move: string;
  frame: string;
}

export interface SoftFlag {
  kind: string;
  detail: string;
}

export type GateName = "location" | "seniority_title" | "experience_required" | "work_authorization";

/** One gate as screening decided it (plan §6.2); `evidenceLine` is the JD line code found in the JD. */
export interface GateOut {
  gate: GateName;
  outcome: "pass" | "fail" | "unclear";
  category: string;
  evidenceLine: string | null;
  decidedBy: "code" | "model";
  note: string;
}

export interface FitCriterion {
  key: string;
  label: string;
  points: number; // v2: low end of the range
  high: number | null;
  max: number;
  justification: string;
}

export type EvidenceLabel = "Direct" | "Transferable" | "Unverified" | "Unknown" | "Missing";
export type PreferenceRating = "Preferred" | "Acceptable" | "Unknown" | "Outside preference";

export interface RequirementRow {
  requirement: string;
  importance: "core" | "supporting" | "preferred";
  label: EvidenceLabel;
  jdQuote: string | null;
  provingQuote: string | null;
  proofFile: string | null;
  gapNote: string;
  note: string;
}

export interface PreferenceRow {
  key: string;
  label: string;
  rating: PreferenceRating;
  points: number;
  max: number;
  justification: string;
}

/** v1: the old combined fit score, kept as history. v2: capability range plus separate preferences. */
export interface FitBreakdown {
  version: "v1" | "v2";
  total: number;
  criteria: FitCriterion[];
  policyVersion: string | null;
  rulesVersion: string | null;
  high: number | null;
  insufficient: boolean;
  thin: boolean;
  counts: Record<string, number>;
  requirements: RequirementRow[];
  droppedRequirements: string[];
  duplicates: number;
  preferences: PreferenceRow[];
  preferenceScore: number | null;
  preferenceMax: number | null;
}

/** What the card recommends, computed by the service after the kit step (scoring v2, D16). */
export interface CardOut {
  verdictReason: string;
  outlookBand: string; // favorable | mixed | difficult | unknown
  outlookReasons: string[];
  access: "cold" | "contact_identified" | "conversation_active" | "referral_committed";
  accessLabel: string;
  fresh: boolean;
  companyType: string;
  companyTypeLabel: string;
  targetOrder: string[];
  outreachHook: string;
  pitch60s: string;
  keywordCoverage: number;
}

export interface JobSummary {
  id: number;
  title: string;
  company: string;
  location: string;
  workMode: WorkMode;
  column: Column;
  processingStatus: ProcessingStatus;
  statusDetail: string | null;
  reviewReasons: string[];
  fitTotal: number | null; // capability, low end of the range (v1 rows: the old fit total)
  fitHigh: number | null;
  likelihoodBand: string | null;
  verdict: Verdict | null;
  referralFirst: boolean;
  firstMove: FirstMove | null;
  resumeScore: number | null;
  truthfulness: string | null;
  softFlags: SoftFlag[];
  postedAt: string | null;
  capturedAt: string;
  contactCount: number;
  laneLabel: string | null;
  sameCompanyCount: number;
  rejectionOutcome: RejectionOutcome | null;
  closedOutcome: ClosedOutcome | null;
  closedAt: string | null; // Archive drawer (D9)
  removalReason: string | null;
  removalDetail: string | null;
}

export interface Job extends JobSummary {
  url: string;
  jdText: string;
  salaryMin: number | null;
  salaryMax: number | null;
  salaryCurrency: string | null;
  postedAtDateOnly: boolean;
  signals: string;
  source: Source;
  employmentType: string;
  rejectedFrom: Column | null;
  gateOverride: boolean;
  laneSecondaryLabel: string | null;
  gateResults: GateOut[];
  fitBreakdown: FitBreakdown | null;
  card: CardOut | null;
  stem: string | null;
  notes: string;
  updatedAt: string;
}

export interface StageEvent {
  id: number;
  fromColumn: Column | null;
  toColumn: Column;
  at: string;
  actor: string;
  rejectionOutcome: RejectionOutcome | null;
  closedOutcome: ClosedOutcome | null;
  reason: string | null;
  note: string | null;
}

export interface ContactIn {
  name: string;
  title: string;
  company: string;
  profileUrl: string;
  notes: string;
  status: ContactStatus;
}

export interface Contact extends ContactIn {
  id: number;
  createdAt: string;
  updatedAt: string;
}

export interface ArtifactOut {
  id: number;
  kind: string;
  version: number;
  origin: string;
  createdAt: string;
}

export interface RunOut {
  id: number;
  kind: string;
  step: string | null;
  status: string;
  error: string | null;
  startedAt: string;
  finishedAt: string | null;
}

export interface JobDetail {
  job: Job;
  stageEvents: StageEvent[];
  contacts: Contact[];
  artifacts: ArtifactOut[];
  runs: RunOut[];
}

export interface JobOut {
  job: Job;
}

/** PUT /jobs/{id}/resume (plan §11.5, §18.4). */
export interface ResumeEdit {
  tex: string;
  baseVersion: number;
  confirmPreamble?: boolean;
}

export interface CompileOut {
  ok: boolean;
  pages: number | null;
  fill: number | null;
  overflow: boolean | null;
  bottomWhitespaceIn: number | null;
}

export interface ScoreRows {
  ats: number;
  evidence: number;
  impact: number;
  relevance: number;
  verbs: number;
  format: number;
}

export interface ScorecardOut {
  version: number;
  total: number;
  threshold: number;
  truthfulness: string;
  banner: string | null;
  rows: ScoreRows;
}

export interface ResumeEditOut {
  version: number;
  compile: CompileOut;
  scorecard: ScorecardOut;
  warnings: string[];
  failures: string[];
}

export type ResumeSection = "EDUCATION" | "EXPERIENCE" | "PROJECTS" | "PUBLICATION" | "SKILLS";

/** POST /jobs/{id}/regenerate (FR-15). */
export interface RegenerateBody {
  scope: "all" | "section";
  section?: ResumeSection;
  confirmOverwrite?: boolean;
}

/** 409 from the resume routes: a stale baseVersion, or a confirmation the user must give. */
export interface Conflict {
  detail: string;
  needsConfirm?: string | boolean | null;
  warnings?: string[];
}

export interface JobList {
  jobs: JobSummary[];
}

/** POST /jobs answers 409 with this when the job is already on the board (FR-5). */
export interface Duplicates {
  detail: "duplicate";
  duplicates: JobSummary[];
}

export interface MoveBody {
  to?: Column;
  closedOutcome?: ClosedOutcome;
  note?: string;
}

export interface NoteBody {
  note?: string;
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

export interface ContactList {
  contacts: Contact[];
}

export interface Meta {
  columns: Column[];
  labels: Record<Column, string>;
  transitions: Record<Column, Column[]>;
  closableFrom: Column[];
  closedOutcomes: Record<ClosedOutcome, string>;
  rejectionOutcomes: Record<RejectionOutcome, string>;
  rejectionFrom: Partial<Record<Column, RejectionOutcome>>;
  thresholds: Record<string, number>;
}

export interface Health {
  ok: boolean;
  profile: string;
  latex: string;
  apiKey: boolean; // ANTHROPIC_API_KEY set
  openaiKey: boolean; // OPENAI_API_KEY set
  rules: string;
}

export type Provider = "anthropic" | "openai";

/** GET/PATCH /settings. `models` lists the priced model IDs per provider (rules/pricing.json). */
export interface SettingsOut {
  values: Record<string, string>;
  models: Record<Provider, string[]>;
  keys: Record<Provider, boolean>;
  resumed?: number; // PATCH: jobs paused by the cap that a raised cap sent back to their step
}

export type FunnelColumn = "queue" | "to_apply" | "applied" | "screening" | "interview";

export interface FunnelStage {
  column: FunnelColumn;
  reached: number;
  conversionFromPrev: number | null;
}

/** Values the funnel filters can take, from the jobs the service has. */
export interface FunnelOptions {
  sources: string[];
  lanes: string[];
  laneLabels: Record<string, string>;
  companies: string[];
}

/** GET /funnel (plan §9.7, FR-19/20). Counts come from stage events, so reopened cards count where they have been. */
export interface FunnelReport {
  stages: FunnelStage[];
  rejected: Record<RejectionOutcome, number>;
  removed: Record<string, number>; // gate_failed, low_score, manual, manual_borderline, other
  closed: Record<ClosedOutcome, number>;
  borderlineAwaiting: number;
  options: FunnelOptions;
}

export interface FunnelFilters {
  from?: string;
  to?: string;
  source?: string;
  lane?: string;
  company?: string;
}
