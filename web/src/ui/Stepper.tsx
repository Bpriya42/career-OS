import type { StepState } from "@shared/types";

export interface StepperStep { key: string; label: string; state: StepState }

export function Stepper({ steps, onPick }: { steps: StepperStep[]; onPick?: (key: string) => void }) {
  return (
    <div className="stepper" role="group" aria-label="Steps" data-testid="ui-stepper">
      {steps.map((s, i) => (
        <button
          key={s.key}
          type="button"
          className={s.state === "now" ? "cur" : s.state === "done" ? "done" : ""}
          aria-current={s.state === "now" ? "step" : undefined}
          data-testid={`ui-step-${s.key}`}
          onClick={() => onPick?.(s.key)}
        >
          <b>{i + 1} · {s.label}</b>
          <span>{s.state === "done" ? "Done" : s.state === "now" ? "Now" : "—"}</span>
        </button>
      ))}
    </div>
  );
}
