import type { ScanResultRow } from "@shared/types";
import { ResultRow } from "./ResultRow";

export function ResultGroup({
  id, label, note, rows, open, onChanged, onError,
}: {
  id: "worth" | "maybe" | "skip"; label: string; note: string; rows: ScanResultRow[]; open: boolean;
  onChanged: () => void; onError: (msg: string | null) => void;
}) {
  return (
    <details className="panel" open={open} data-testid={`discover-group-${id}`}>
      <summary className="disc-summary">
        <b>{label}</b> <span className="mono muted" data-testid={`discover-count-${id}`}>{rows.length}</span>{" "}
        <span className="small muted">· {note}</span>
      </summary>
      <div className="list disc-list">
        {rows.length === 0 ? (
          <div className="muted small disc-none">Nothing here.</div>
        ) : (
          rows.map((r) => <ResultRow key={r.id} row={r} onChanged={onChanged} onError={onError} />)
        )}
      </div>
    </details>
  );
}
