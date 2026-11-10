import type { ISODate } from "./common";

export type CompanyTier = "A" | "B" | "C";
export type BoardHealth = "ok" | "failing" | "unknown";
export interface CompanyRow {
  id: number; name: string; tier: CompanyTier; careersUrl: string; apiUrl: string | null;
  provider: string | null; enabled: boolean; health: BoardHealth; healthReason: string | null;
  failingSince: ISODate | null; openRoles: number; peopleCount: number; source: string;
}
export interface CompanyList { companies: CompanyRow[] }
export interface CompanyIn { name: string; careersUrl?: string | null; apiUrl?: string | null; provider?: string | null; tier?: CompanyTier | null }
export interface CompanyPatch { name?: string | null; tier?: CompanyTier | null; careersUrl?: string | null; apiUrl?: string | null; provider?: string | null; enabled?: boolean | null }
export interface ResolvedBoard { name: string; provider: string; careersUrl: string; apiUrl: string | null; openRoles: number | null }
export interface DiscoverBoardsResult { resolved: ResolvedBoard[]; unresolved: { name: string; reason: string }[] }
export interface BulkCompaniesOut { added: CompanyRow[]; skipped: { name: string; reason: string }[] }
export type BoardStatus = "not_responding" | "retrying" | "moved" | "working";
export interface BoardHealthRow {
  companyId: number; name: string; reason: string; since: ISODate | null; status: BoardStatus; taskId: number | null;
}
export interface BoardHealthOut { failing: BoardHealthRow[]; working: number }
export interface SuggestionRow { id: number; name: string; kind: "seen" | "funded"; detail: Record<string, unknown>; firstSeenAt: ISODate }
export interface SuggestionsOut { seen: SuggestionRow[]; funded: SuggestionRow[] }
