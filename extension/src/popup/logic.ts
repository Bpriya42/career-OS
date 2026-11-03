// Popup capture logic without React, so the duplicate and offline paths can be unit-tested (plan §12.5).
import { viaBackground, type ApiReply } from "../messages";
import type { Column, Duplicates, Job, JobCreate, JobDraft, JobOut, JobSummary } from "../types";
import { emptyDraft } from "../content/text";

export type SaveResult =
  | { kind: "saved"; job: Job }
  | { kind: "duplicate"; duplicates: JobSummary[] }
  | { kind: "offline"; message: string }
  | { kind: "error"; message: string };

type Send = <T>(path: string, method?: string, body?: unknown) => Promise<ApiReply<T>>;

export const manualDraft = (): JobDraft => ({ ...emptyDraft("", "manual"), url: null });

export function missingFields(d: JobDraft): ("title" | "company")[] {
  return (["title", "company"] as const).filter((k) => !d[k].trim());
}

/** Tidy the form into what POST /jobs accepts: blanks become null, currency is upper-case. */
export function toPayload(d: JobDraft, force: boolean): JobCreate {
  const url = (d.url ?? "").trim();
  const currency = (d.salaryCurrency ?? "").trim().toUpperCase();
  return {
    ...d,
    title: d.title.trim(),
    company: d.company.trim(),
    url: url || null,
    salaryCurrency: currency || null,
    salaryMin: d.salaryMin || null,
    salaryMax: d.salaryMax || null,
    force,
  };
}

export async function saveDraft(d: JobDraft, force: boolean, send: Send = viaBackground): Promise<SaveResult> {
  const reply = await send<JobOut | Duplicates>("/jobs", "POST", toPayload(d, force));
  if (!reply.ok) return reply.offline ? { kind: "offline", message: reply.error } : { kind: "error", message: reply.error };
  if ("duplicates" in reply.data) return { kind: "duplicate", duplicates: reply.data.duplicates };
  return { kind: "saved", job: reply.data.job };
}

export function duplicateMessage(d: JobSummary, labels?: Partial<Record<Column, string>>): string {
  const where = d.closedOutcome ? "Archive" : (labels?.[d.column] ?? d.column);
  return `Already on your board: ${d.title} @ ${d.company} (${where})`;
}

const pad = (n: number) => String(n).padStart(2, "0");

/** ISO → `datetime-local` value. A date-only posting shows its calendar date at 00:00, not shifted by the zone. */
export function toLocalInput(iso: string | null, dateOnly: boolean): string {
  if (!iso) return "";
  if (dateOnly) return `${iso.slice(0, 10)}T00:00`;
  const t = new Date(iso);
  if (isNaN(t.getTime())) return "";
  return `${t.getFullYear()}-${pad(t.getMonth() + 1)}-${pad(t.getDate())}T${pad(t.getHours())}:${pad(t.getMinutes())}`;
}

/** `datetime-local` value (the user's local time) → ISO in UTC. */
export function fromLocalInput(value: string): string | null {
  if (!value) return null;
  const t = new Date(value); // no zone in the string: parsed as local time
  return isNaN(t.getTime()) ? null : t.toISOString();
}
