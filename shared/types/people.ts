import type { ISODate, LocalDay, TaskOut } from "./common";

export type ContactStatus =
  | "later" | "ready" | "note_sent" | "connected" | "replied" | "warm" | "referral_asked" | "referred";
export type ContactSource = "extension" | "csv" | "connections" | "pasted_link" | "manual" | "reply";
export interface ContactSummary {
  id: number; name: string; title: string; company: string; companyId: number | null;
  status: ContactStatus; inConnections: boolean; lastContactedAt: ISODate | null; tags: string[];
  wokeReason: string | null;
}
export interface ContactOut extends ContactSummary {
  linkedinUrl: string; email: string; notes: string; whyThem: string; source: ContactSource;
  connectedOn: LocalDay | null; seqCampaignId: number | null; seqJobId: number | null;
  createdAt: ISODate; updatedAt: ISODate;
}
export interface ContactList2 { contacts: ContactSummary[] }
export type AddTo = { type: "job"; id: number } | { type: "campaign"; id: number } | { type: "later" };
export type ContactWhen =
  | { type: "now" } | { type: "job_opens" } | { type: "date"; date: LocalDay } | { type: "ready" };
export type ContactRole = "hiring_manager" | "engineer" | "recruiter" | "alumni" | "other";
export interface ContactCreate {
  name: string; title?: string; company?: string; linkedinUrl?: string | null; email?: string | null;
  notes?: string; whyThem?: string; source: ContactSource; tags?: string[];
  addTo?: AddTo | null;                 // default later
  contactWhen?: ContactWhen | null;     // default now when addTo is a job, else ready
  role?: ContactRole | null;            // for addTo job
}
export interface ContactPatch2 {
  name?: string | null; title?: string | null; company?: string | null; linkedinUrl?: string | null;
  email?: string | null; notes?: string | null; whyThem?: string | null;
}
export type StepKind = "connection_note" | "question" | "stay_in_touch" | "referral_ask" | "nudge" | "reply";
export type StepStatus = "scheduled" | "drafted" | "sent" | "skipped" | "cancelled";
export interface ContactStep {
  id: number; contactId: number; jobId: number | null; campaignId: number | null;
  kind: StepKind; seqNo: number; dueAt: ISODate | null; status: StepStatus;
  draftText: string | null; draftLlmCallId: number | null; sentText: string | null; sentAt: ISODate | null;
  charLimit: number | null; charCount: number | null;
}
export interface ContactEvent { id: number; kind: string; detail: Record<string, unknown>; at: ISODate }
export interface TriggerOut {
  id: number; type: "date" | "job_opens" | "funded" | "ready"; params: Record<string, unknown>;
  status: "armed" | "fired" | "cancelled"; firedAt: ISODate | null; label: string;
}
export interface ContactDetail {
  contact: ContactOut;
  campaigns: { id: number; name: string }[];
  jobs: { id: number; title: string; company: string; role: string }[];
  steps: ContactStep[];
  nextStep: ContactStep | null;
  triggers: TriggerOut[];
  timeline: ContactEvent[];
}
export interface QueueRow {
  key: string;                        // "step:<id>" | "trigger:<id>" | "reply:<contactId>" | "job:<jobId>"
  contactId: number | null;
  name: string;                       // person, or a role ("Hiring manager") for job rows without a contact
  company: string;
  for: { type: "job" | "campaign"; id: number; label: string };
  due: string;                        // "Referral ask" | "Reply waiting" | "Connection note" | "Nudge" …
  dueAt: ISODate | null;
  lastContactedAt: ISODate | null;
  action: "find_and_draft" | "open";
  rank: number;
}
export interface PeopleQueue { rows: QueueRow[]; capToday: { used: number; cap: number } }
export interface ConnectionsImportResult { read: number; matched: number; warmPathsAdded: number; contacts: ContactSummary[] }
export interface CsvPreview {
  fileToken: string;                  // server keeps the upload 1 h under data/tmp/
  columns: string[]; sample: string[][];
  suggestedMapping: Partial<Record<"name" | "title" | "company" | "linkedinUrl" | "email" | "notes" | "tags", string>>;
}
export interface CsvCommit {
  fileToken: string;
  mapping: Partial<Record<"name" | "title" | "company" | "linkedinUrl" | "email" | "notes" | "tags", string>>;
  campaignId?: number | null; tags?: string[];
}
export interface CsvCommitOut { imported: number; duplicates: number; errors: { row: number; reason: string }[] }
export interface LinksImportOut { created: ContactSummary[]; invalid: string[]; duplicates: ContactSummary[] }
/** POST /contacts/import/connections answers 202 with a task whose `result` is a ConnectionsImportResult. */
export type ConnectionsImportTask = TaskOut;

// ---- Reach (TP §4.9) ----
export interface ReachPerson {
  contactId: number; name: string; title: string; why: string;    // "In your connections" | "Saved person" | "Alumni" | "ex-Deloitte"
  warm: boolean; status: ContactStatus; step: ContactStep | null;
}
export interface RoleToFind { role: string; why: string; searchString: string; searchUrl: string }
export interface ReachOut {
  jobId: number;
  firstMove: { companyType: string; companyTypeLabel: string; move: string; frame: string };
  suggested: ReachPerson[];           // warm first (in_connections, saved, tagged alumni/ex-Deloitte), then others at the company
  rolesToFind: RoleToFind[];          // from rules/networking.json targetOrder
  charLimit: number;                  // 300 for connection notes
}
export type ReachAdd =
  | { contactId: number; role: ContactRole }
  | { contact: ContactCreate; role: ContactRole };
