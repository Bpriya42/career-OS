import type { GapList } from "@shared/types";
import { Button } from "../../ui/Button";
import { Panel } from "../../ui/Panel";

/** Honest gaps: each open gap with its suggestion and a way to contest it. */
export function GapsPanel({ gaps, onContest }: { gaps: GapList | null; onContest: (gapKey: string) => void }) {
  const open = (gaps?.gaps ?? []).filter((g) => g.status === "open");
  return (
    <Panel className="small gaps-panel" data-testid="gaps-panel">
      <b>Honest gaps</b>
      {gaps && open.length === 0 && <div className="job-ok" data-testid="gaps-none">None open</div>}
      {open.map((g) => (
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
