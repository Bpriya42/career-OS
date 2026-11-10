// TP §4.4: resume truth and contests.
import type { ISODate, LocalDay } from "./common";

export type LineClass = "traced" | "reworded" | "no_source";
export interface DiffToken { op: "eq" | "del" | "ins"; text: string }
export interface ResumeLine {
  lineNo: number; // 0-based index among bullet/line items of the tex body
  section: string; // EDUCATION | EXPERIENCE | PROJECTS | PUBLICATION | SKILLS | HEADER
  text: string; // plain text (LaTeX stripped)
  class: LineClass;
  sourcePath: string | null; // Twin-relative, e.g. "02_Resume_System/Master_Resume.md"
  sourceText: string | null;
  diff: DiffToken[] | null; // only for "reworded": word diff source → line
  numbersOk: boolean;
  keywordsAdded: string[]; // JD keywords present in the line but not in the source
  resolution: "removed" | "replaced" | "contested" | null;
}
export interface Provenance {
  jobId: number;
  artifactId: number;
  version: number;
  lines: ResumeLine[];
  counts: { traced: number; reworded: number; noSource: number };
  downloadBlocked: boolean; // any no_source line without a resolution
  score: number | null;
  threshold: number;
  pageFillPct: number | null;
  keywordPct: number | null;
}
export interface LineCandidate { text: string; sourcePath: string; score: number }
export interface LineCandidates { lineNo: number; candidates: LineCandidate[] } // up to 5, best first
export interface ReplaceLineBody { baseVersion: number; sourcePath: string; sourceText: string }

export interface Gap {
  key: string; // stable: "req:<sha8 of requirement>" or "line:<lineNo>"
  requirement: string;
  suggestion: string;
  status: "open" | "contested" | "closed";
  contestId: number | null;
}
export interface GapList { gaps: Gap[] }

export interface MasterSection { key: string; heading: string; kind: "role" | "project" | "coursework" | "other" }
export interface MasterSections { sections: MasterSection[] } // key = "master:<slug>"

export interface ContestIn {
  lineNo?: number | null; // from a red line
  gapKey?: string | null; // from Honest gaps (exactly one of lineNo / gapKey)
  whatYouDid: string; // 10–1000 chars
  where: string; // a MasterSection.key or "new"
  proofUrl?: string | null;
}
export type ContestResult = "match" | "new_fact" | "rejected";
export interface ContestOut {
  id: number;
  result: ContestResult;
  matchedPath: string | null;
  matchedText: string | null; // the Master Resume / lane line that supports it (verbatim)
  proposedAddition: { section: string; text: string; dated: LocalDay } | null; // for new_fact
  reason: string | null; // for rejected: e.g. "the number 40% is not in what you wrote"
  numberProblems: string[];
  llmCallIds: number[];
}
export interface ContestConfirm { editedText?: string | null } // edited wording for a new fact
export interface TwinChangeOut {
  id: number;
  path: string;
  source: "contest" | "edit" | "answer_bank" | "interview";
  section: string | null;
  summary: string;
  gitStatus: "committed" | "not_committed_local_edits" | "not_a_repo" | "failed";
  gitCommit: string | null;
  createdAt: ISODate;
}
export interface ContestConfirmOut { provenance: Provenance; twinChange: TwinChangeOut | null }
