import type { JobSummary } from "@shared/types";
import { Empty } from "../ui/Empty";
import { Panel } from "../ui/Panel";
import type { ChipTone } from "../ui/Chip";
import { JobRow } from "./JobRow";
import { SetStatusList } from "./SetStatusList";

export function appliedChip(j: JobSummary, now = Date.now()): { text: string; tone?: ChipTone } {
  switch (j.column) {
    case "screening": return { text: "Screen" };
    case "interview": return { text: "Interview" };
    case "offer": return { text: `Offer · ${j.offerOutcome ?? "pending"}`, tone: "ok" };
    default: {
      const t = j.appliedAt ? Date.parse(j.appliedAt) : NaN;
      const day = Number.isNaN(t) ? 0 : Math.max(0, Math.floor((now - t) / 86_400_000));
      return { text: `Applied · day ${day}` };
    }
  }
}

export function AppliedTab({ jobs, onChanged }: { jobs: JobSummary[]; onChanged: () => void }) {
  const rows = jobs.filter((j) => j.importStatus !== "unknown");
  return (
    <>
      <SetStatusList onChanged={onChanged} />
      {rows.length === 0 ? (
        <Empty text="Nothing applied yet." />
      ) : (
        <Panel data-testid="jobs-applied">
          <div className="list">
            {rows.map((j) => {
              const c = appliedChip(j);
              return <JobRow key={j.id} job={j} chip={c.text} tone={c.tone} openStep="followup" />;
            })}
          </div>
        </Panel>
      )}
    </>
  );
}
