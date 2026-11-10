// Task polling and small helpers for Discover (WP B7).
import type { TaskOut } from "@shared/types";
import { ApiError, apiGet } from "../../lib/api";

export const POLL_MS = 2000;
const DONE: TaskOut["status"][] = ["succeeded", "failed", "cancelled"];

/** Poll GET /tasks/{id} until it finishes. Stops quietly (null) when `stop.cancelled` is set. */
export async function waitForTask(id: number, stop: { cancelled: boolean }, ms = POLL_MS): Promise<TaskOut | null> {
  for (;;) {
    if (stop.cancelled) return null;
    const t = await apiGet<TaskOut>(`/tasks/${id}`);
    if (DONE.includes(t.status)) return t;
    await new Promise((r) => setTimeout(r, ms));
  }
}

export const errText = (e: unknown): string => (e instanceof Error ? e.message : String(e));

/** The id of the running task carried by a 409 busy body (TP §4.5), if any. */
export function busyTaskId(e: unknown): number | null {
  if (!(e instanceof ApiError) || e.status !== 409) return null;
  const b = e.body as { id?: unknown } | null;
  return typeof b?.id === "number" ? b.id : null;
}

export const plural = (n: number, one: string, many: string): string => `${n} ${n === 1 ? one : many}`;
