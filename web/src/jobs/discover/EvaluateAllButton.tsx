import { useEffect, useRef, useState } from "react";
import type { TaskOut } from "@shared/types";
import { money } from "@shared/format";
import { apiSend } from "../../lib/api";
import { useToast } from "../../lib/toast";
import { Button } from "../../ui/Button";
import { busyTaskId, errText, plural, waitForTask } from "./tasks";

export const EVALUATE_ALL_MAX = 50;

export function EvaluateAllButton({
  ids, count, estimateUsd, onDone,
}: { ids: number[]; count: number; estimateUsd: number; onDone: () => void }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const toast = useToast();
  const stop = useRef({ cancelled: false });
  useEffect(() => {
    const s = stop.current;
    s.cancelled = false;
    return () => { s.cancelled = true; };
  }, []);
  if (count <= 0) return null;

  const run = async () => {
    setBusy(true);
    setError(null);
    try {
      let id: number | null;
      try {
        id = (await apiSend<TaskOut>("POST", "/discover/evaluate-all", { ids: ids.slice(0, EVALUATE_ALL_MAX) })).id;
      } catch (e) {
        id = busyTaskId(e);
        if (id === null) throw e;
      }
      const t = await waitForTask(id, stop.current);
      if (!t) return;
      if (t.status !== "succeeded") {
        setError(t.error ?? "Evaluating failed. Try again.");
      } else {
        const r = (t.result ?? {}) as { created?: number[]; failed?: unknown[] };
        const n = r.created?.length ?? 0;
        const failed = r.failed?.length ?? 0;
        toast(`${plural(n, "job", "jobs")} moved to In progress${failed ? ` · ${failed} could not be read` : ""}`);
      }
      onDone();
    } catch (e) {
      setError(errText(e));
    } finally {
      if (!stop.current.cancelled) setBusy(false);
    }
  };

  return (
    <>
      <Button variant="primary" busy={busy} onClick={() => void run()} data-testid="discover-evaluate-all">
        Evaluate all {count} worth a look · est. {money(estimateUsd)}
      </Button>
      {error && <span className="small" role="alert" data-testid="discover-evaluate-all-error">{error}</span>}
    </>
  );
}
