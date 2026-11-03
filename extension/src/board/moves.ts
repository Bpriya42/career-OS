// Calls that change a card's column. Allowed moves come from /meta; the service re-checks every one.
import { callService } from "../messages";
import type { ClosedOutcome, Column, JobOut, Meta, MoveBody } from "../types";

export const canDrop = (meta: Meta, from: Column, to: Column) => from !== to && meta.transitions[from].includes(to);

export async function moveJob(id: number, body: MoveBody): Promise<string | null> {
  const r = await callService<JobOut>({ path: `/jobs/${id}/move`, method: "POST", body });
  return r.ok ? null : r.error;
}

export const closeJob = (id: number, closedOutcome: ClosedOutcome, note: string) =>
  moveJob(id, { closedOutcome, note: note || undefined });
