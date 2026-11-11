// Start a background task (202 TaskOut) and poll GET /tasks/{id} every 2 s until it ends (TP §4.1).
import { useCallback, useEffect, useRef, useState } from "react";
import type { TaskOut } from "@shared/types";
import { apiGet, apiSend } from "../../lib/api";

export const TASK_POLL_MS = 2000;

export interface TaskRun {
  running: boolean;
  /** Plain sentence when the start call or the task failed; null otherwise. */
  error: string | null;
  start: (path: string, body?: unknown) => Promise<TaskOut | null>;
}

/** `onDone` runs once with the finished task (succeeded). A failed task sets `error` instead. */
export function useTask(onDone: (task: TaskOut) => void, pollMs: number = TASK_POLL_MS): TaskRun {
  const [running, setRunning] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const timer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined);
  const alive = useRef(true);
  const done = useRef(onDone);
  done.current = onDone;
  useEffect(() => {
    alive.current = true;
    return () => {
      alive.current = false;
      clearTimeout(timer.current);
    };
  }, []);

  const finish = useCallback((t: TaskOut) => {
    setRunning(false);
    if (t.status === "succeeded") done.current(t);
    else setError(t.error ?? "That did not finish. Try again.");
  }, []);

  const poll = useCallback(
    (id: number) => {
      timer.current = setTimeout(async () => {
        if (!alive.current) return;
        try {
          const t = await apiGet<TaskOut>(`/tasks/${id}`);
          if (!alive.current) return;
          if (t.status === "queued" || t.status === "running") poll(id);
          else finish(t);
        } catch (e) {
          if (!alive.current) return;
          setRunning(false);
          setError(e instanceof Error ? e.message : String(e));
        }
      }, pollMs);
    },
    [finish, pollMs],
  );

  const start = useCallback(
    async (path: string, body?: unknown): Promise<TaskOut | null> => {
      setError(null);
      setRunning(true);
      try {
        const t = await apiSend<TaskOut>("POST", path, body);
        if (!alive.current) return t;
        if (t.status === "queued" || t.status === "running") poll(t.id);
        else finish(t);
        return t;
      } catch (e) {
        if (alive.current) {
          setRunning(false);
          setError(e instanceof Error ? e.message : String(e));
        }
        return null;
      }
    },
    [finish, poll],
  );

  return { running, error, start };
}
