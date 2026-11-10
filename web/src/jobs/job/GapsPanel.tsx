import type { GapList } from "@shared/types";
import { Button } from "../../ui/Button";
import { Panel } from "../../ui/Panel";

/** Honest gaps: each open gap with its suggestion and a way to contest it. */
export function GapsPanel({ gaps, error, onRetry, onContest }: {
  gaps: GapList | null; error: string | null; onRetry: () => void; onContest: (gapKey: string) => void;
}) {
  const open = (gaps?.gaps ?? []).filter((g) => g.status === "open");
  return (
    <Panel className="small gaps-panel" data-testid="gaps-panel">
      <b>Honest gaps</b>
      {error && (
        <div className="error-box" role="alert" data-testid="gaps-error"><span>{error}</span><Button onClick={onRetry}>Retry</Button></div>
      )}
      {!error && gaps && open.length === 0 && <div className="job-ok" data-testid="gaps-none">None open</div>}
      {!error && open.map((g) => (
        <div className="gap" key={g.key} data-testid={`gap-${g.key}`}>
          <div><b>{g.requirement}</b></div>
          <div className="muted">{g.suggestion}</div>
          <div>
            <Button data-testid={`gap-contest-${g.key}`} onClick={() => onContest(g.key)}>Contest this gap</Button>
          </div>
        </div>
      ))}
    </Panel>
  );
}
