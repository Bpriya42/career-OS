// The "Move to" menu of one board card. Allowed targets come from /meta (the service re-checks every move).
import type { Column, Meta, StageKey } from "@shared/types";

export interface MoveTarget {
  stage: StageKey;
  to: Column;
  label: string;
}

/** Targets for a card in `column`: one per board stage, never its own stage. Moves into In progress use `to_apply`. */
export function moveTargets(meta: Meta, column: Column): MoveTarget[] {
  const own = meta.stageOf[column];
  const byStage = new Map<StageKey, Column>();
  for (const to of meta.transitions[column] ?? []) {
    const stage = meta.stageOf[to];
    if (stage === own) continue;
    const have = byStage.get(stage);
    if (have === undefined || to === "to_apply") byStage.set(stage, to);
  }
  return meta.boardColumns
    .filter((s) => byStage.has(s))
    .map((stage) => ({ stage, to: byStage.get(stage)!, label: meta.stageLabels[stage] }));
}

export function MoveMenu({
  id, title, targets, onPick,
}: { id: number; title: string; targets: MoveTarget[]; onPick: (t: MoveTarget) => void }) {
  if (targets.length === 0) return null;
  return (
    <label className="f" style={{ fontSize: 12 }}>
      Move to
      <select
        aria-label={`Move ${title} to`}
        data-testid={`board-move-${id}`}
        value=""
        onChange={(e) => {
          const t = targets.find((x) => x.stage === e.target.value);
          if (t) onPick(t);
        }}
      >
        <option value="">-</option>
        {targets.map((t) => (
          <option key={t.stage} value={t.stage}>
            {t.label}
          </option>
        ))}
      </select>
    </label>
  );
}
