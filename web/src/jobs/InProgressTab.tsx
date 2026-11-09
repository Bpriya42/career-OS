import type { JobStep } from "@shared/routes";
import type { JobSummary } from "@shared/types";
import { Empty } from "../ui/Empty";
import { Panel } from "../ui/Panel";
import { JobRow } from "./JobRow";

const STEP_LABEL: Record<JobStep, string> = {
  decide: "Decide", prepare: "Prepare", reach: "Reach", apply: "Apply", followup: "Follow up",
};

export function InProgressTab({ jobs }: { jobs: JobSummary[] }) {
  if (jobs.length === 0) return <Empty text="Nothing yet. Evaluate a job in Discover, or save one with the extension." />;
  return (
    <Panel data-testid="jobs-inprogress">
      <div className="list">
        {jobs.map((j) => (
          <JobRow key={j.id} job={j} chip={`Next: ${STEP_LABEL[j.nextStep]}`} openStep={j.nextStep} />
        ))}
      </div>
    </Panel>
  );
}
