import { JOB_STEPS, type JobStep } from "@shared/routes";
import type { JobSteps } from "@shared/types";
import { Stepper as BaseStepper } from "../../ui/Stepper";

const LABEL: Record<JobStep, string> = {
  decide: "Decide", prepare: "Prepare", reach: "Reach", apply: "Apply", followup: "Follow up",
};

/** The five steps from `job.steps`; clicking one asks the page to open it. */
export function Stepper({ steps, onPick }: { steps: JobSteps; onPick: (s: JobStep) => void }) {
  return (
    <BaseStepper
      steps={JOB_STEPS.map((k) => ({ key: k, label: LABEL[k], state: steps[k] }))}
      onPick={(k) => onPick(k as JobStep)}
    />
  );
}
