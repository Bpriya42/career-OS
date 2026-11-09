import { useState } from "react";
import type { JobDetail } from "@shared/types";
import { Button } from "../../ui/Button";
import { Hood } from "../../ui/Hood";
import { AccessTile } from "./AccessTile";
import { ActionTile } from "./ActionTile";
import { CapabilityTile } from "./CapabilityTile";
import { GatesTile } from "./GatesTile";
import { ACTION_LABEL, decideActions, runJobAction, type DecideAction } from "./logic";
import { PreferenceTile } from "./PreferenceTile";

export function DecideStep({ detail, onChanged }: { detail: JobDetail; onChanged: () => void }) {
  const job = detail.job;
  const [busy, setBusy] = useState<DecideAction | null>(null);
  const [error, setError] = useState<string | null>(null);
  const actions = decideActions(job);

  const run = async (a: DecideAction) => {
    setBusy(a);
    setError(null);
    const err = await runJobAction(job.id, a);
    setBusy(null);
    if (err) setError(err);
    else onChanged();
  };

  return (
    <div className="job-decide" data-testid="job-decide">
      <div className="dec">
        <GatesTile job={job} />
        <CapabilityTile job={job} />
        <PreferenceTile job={job} />
        <AccessTile detail={detail} />
        <ActionTile job={job} />
      </div>
      <Hood text="scoring v2: five separate decisions (rules/scoring.json)" />
      {job.statusDetail && <div className="job-note" data-testid="job-status-detail">{job.statusDetail}</div>}
      {job.column === "removed" && job.removalDetail && (
        <div className="job-note" data-testid="job-removal-detail">{job.removalDetail}</div>
      )}
      {job.reviewReasons.length > 0 && (
        <ul className="small" data-testid="job-review-reasons">
          {job.reviewReasons.map((r) => <li key={r}>{r}</li>)}
        </ul>
      )}
      {/* <div data-slot="tier"/> arrives in E7: the tier suggestion panel goes here. */}
      {actions.length > 0 && (
        <div className="row" data-testid="job-actions">
          {actions.map((a, i) => (
            <Button
              key={a}
              variant={i === 0 && a !== "retry" && a !== "remove" ? "primary" : "default"}
              busy={busy === a}
              disabled={busy !== null}
              data-testid={`job-action-${a}`}
              onClick={() => void run(a)}
            >
              {ACTION_LABEL[a]}
            </Button>
          ))}
        </div>
      )}
      {error && <div className="error-box" role="alert" data-testid="job-action-error">{error}</div>}
    </div>
  );
}
