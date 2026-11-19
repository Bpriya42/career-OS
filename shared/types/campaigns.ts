import type { ISODate, LocalDay } from "./common";
import type { ContactSource, ContactSummary, StepKind } from "./people";

export interface SequenceStep {
  seqNo: number; kind: StepKind;
  offsetDays: number;                 // from the previous step's sent_at (step 0: from start)
  after: "start" | "sent" | "connected" | "job_opens";
  charLimit: number | null;
  ask: boolean;                       // false for D0 and D+2 (no ask)
  stopIfNoReply: boolean;
}
export interface Campaign {
  id: number; name: string; goal: string; sequence: SequenceStep[]; dailyCap: number | null;
  status: "active" | "paused" | "archived"; createdAt: ISODate; updatedAt: ISODate;
}
export interface CampaignSummary { id: number; name: string; goal: string; status: Campaign["status"]; members: number; due: number; warm: number }
export interface CampaignList { campaigns: CampaignSummary[] }
export interface CampaignIn { name: string; goal?: string; dailyCap?: number | null; sequence?: SequenceStep[] | null }
export interface CampaignPatch { name?: string | null; goal?: string | null; dailyCap?: number | null; sequence?: SequenceStep[] | null; status?: Campaign["status"] | null }
export interface CampaignMemberRow {
  contact: ContactSummary; whyThem: string; when: string; whenAt: ISODate | null;   // "D+2 question" | "Job opened: AI Engineer"
  source: ContactSource; inSequence: boolean;
}
export interface CampaignDetail { campaign: Campaign; members: CampaignMemberRow[]; tags: string[]; conflicts: ContactSummary[] }
export interface TriggerIn { type: "date" | "job_opens" | "funded" | "ready"; date?: LocalDay | null }
