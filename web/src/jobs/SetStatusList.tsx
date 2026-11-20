// PL-D7: past applications imported from the Twin tracker whose status is unknown.
import { useState } from "react";
import { dayShort } from "@shared/format";
import type { ImportedStatus, JobList, JobSummary } from "@shared/types";
import { apiSend } from "../lib/api";
import { useApi } from "../lib/useApi";
import { useToast } from "../lib/toast";
import { Button } from "../ui/Button";
import { Panel } from "../ui/Panel";
import { PostedChip } from "../ui/PostedChip";
import { PostingLink } from "../ui/PostingLink";

export const IMPORTED_STATUSES: ImportedStatus[] = [
  "Not applied", "Applied", "Screen", "Interview", "Offer", "Accepted",
  "Rejected - no response", "Rejected after screen", "Rejected after interview",
  "Closed - business needs", "Withdrew", "Skipped",
];

export function stageOfStatus(s: ImportedStatus): string {
  if (s.startsWith("Rejected")) return "Rejected";
  if (s === "Not applied" || s === "Skipped") return "Skipped";
  if (s === "Accepted") return "Offer";
  if (s === "Closed - business needs" || s === "Withdrew") return "Closed";
  return s;
}

function Row({ job, onDone }: { job: JobSummary; onDone: (s: ImportedStatus) => void }) {
  const [status, setStatus] = useState<ImportedStatus | "">("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const save = async () => {
    if (!status) return;
    setBusy(true);
    setErr(null);
    try {
      await apiSend("PATCH", `/jobs/${job.id}/import-status`, { status });
      onDone(status);
    } catch (e) {
      setErr(e instanceof Error ? e.message : String(e));
      setBusy(false);
    }
  };
  return (
    <div className="item jobs-setrow" data-testid={`setstatus-row-${job.id}`}>
      <span className="mono xs muted">{dayShort(job.capturedAt)}</span>
      <div className="grow">
        <b>{job.company}</b>
        <div className="small muted"><PostingLink url={job.url}>{job.title}</PostingLink></div>
        {err && <div className="small" role="alert">{err}</div>}
      </div>
      <PostedChip postedAt={job.postedAt} seenAt={job.capturedAt} data-testid={`setstatus-posted-${job.id}`} />
      <select
        aria-label={`Status of ${job.title} at ${job.company}`}
        value={status}
        onChange={(e) => setStatus(e.target.value as ImportedStatus | "")}
      >
        <option value="">Choose…</option>
        {IMPORTED_STATUSES.map((s) => (
          <option key={s} value={s}>{s}</option>
        ))}
      </select>
      <Button busy={busy} disabled={!status} onClick={() => void save()} aria-label={`Set status of ${job.title}`}>
        Set
      </Button>
    </div>
  );
}

export function SetStatusList({ onChanged }: { onChanged: () => void }) {
  const { data, reload } = useApi<JobList>("/jobs?view=applied&importStatus=unknown");
  const toast = useToast();
  const rows = data?.jobs ?? [];
  if (rows.length === 0) return null;
  return (
    <Panel attn data-testid="jobs-setstatus" style={{ marginBottom: 14 }}>
      <h2 style={{ marginTop: 0 }}>
        Set status for past applications · <span data-testid="setstatus-count">{rows.length}</span> left
      </h2>
      <div className="list">
        {rows.map((j) => (
          <Row
            key={j.id}
            job={j}
            onDone={(s) => {
              toast(`Moved to ${stageOfStatus(s)}.`, "jobs");
              void reload();
              onChanged();
            }}
          />
        ))}
      </div>
    </Panel>
  );
}
