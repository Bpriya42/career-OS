import type { ReactNode } from "react";
import type { Provenance } from "@shared/types";
import { Button } from "../../ui/Button";
import { Panel } from "../../ui/Panel";

const pct = (n: number | null): string => (n == null ? "—" : `${n}%`);

/** Truth status in words: how many lines still have no source (resolved ones don't count). */
export function truthStatus(p: Provenance): { text: string; ok: boolean } {
  const open = p.lines.filter((l) => l.class === "no_source" && !l.resolution).length;
  if (open === 0 && !p.downloadBlocked) return { text: "Every line traced", ok: true };
  const n = open || 1;
  return { text: n === 1 ? "1 line has no source" : `${n} lines have no source`, ok: false };
}

export function ScorePanel({
  provenance, onDownload, downloading, error, children,
}: {
  provenance: Provenance;
  onDownload: () => void;
  downloading?: boolean;
  error?: string | null;
  children?: ReactNode; // the Regenerate control
}) {
  const p = provenance;
  const truth = truthStatus(p);
  return (
    <Panel data-testid="job-score-panel">
      <div className="row between">
        <b>Score</b>
        <span className="mono job-score" data-testid="job-score">
          {p.score ?? "—"}
          <span className="muted small"> / {p.threshold}</span>
        </span>
      </div>
      <div className="small muted" data-testid="job-score-line">
        1 page · {pct(p.pageFillPct)} full · keywords {pct(p.keywordPct)}
      </div>
      <div className={`small ${truth.ok ? "job-ok" : "job-bad"}`} data-testid="job-truth-status">
        Truth check: {truth.text}
      </div>
      <Button
        variant={p.downloadBlocked ? "default" : "primary"}
        className="job-wide"
        disabled={p.downloadBlocked}
        busy={downloading}
        data-testid="job-download"
        onClick={onDownload}
      >
        {p.downloadBlocked ? "Download PDF (blocked)" : "Download PDF"}
      </Button>
      {error && <div className="error-box" role="alert" data-testid="job-download-error">{error}</div>}
      {children}
    </Panel>
  );
}
