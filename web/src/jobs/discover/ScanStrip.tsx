import type { ScanStatus } from "@shared/types";
import { Button } from "../../ui/Button";
import { Hood } from "../../ui/Hood";

export const clock = (d: Date) => `${d.getHours()}:${String(d.getMinutes()).padStart(2, "0")}`;
const clock24 = (d: Date) => `${String(d.getHours()).padStart(2, "0")}:${String(d.getMinutes()).padStart(2, "0")}`;

/** "Morning scan done 7:04", "Scan done just now", "Afternoon scan done 13:04". */
export function scanLabel(scan: ScanStatus, now: Date = new Date()): string {
  const run = scan.lastRun;
  if (!run || !run.finishedAt) return "No scan yet";
  const at = new Date(run.finishedAt);
  if (Number.isNaN(at.getTime())) return "No scan yet";
  if (now.getTime() - at.getTime() < 120_000) return "Scan done just now";
  return `${at.getHours() < 12 ? "Morning" : "Afternoon"} scan done ${clock(at)}`;
}

export function nextScanLabel(scan: ScanStatus): string | null {
  if (!scan.nextAt) return null;
  const d = new Date(scan.nextAt);
  return Number.isNaN(d.getTime()) ? null : `Next scan ${clock24(d)}`;
}

export function ScanStrip({
  scan, scanning, error, onScan,
}: { scan: ScanStatus; scanning: boolean; error: string | null; onScan: () => void }) {
  const run = scan.lastRun;
  const running = scanning || scan.running;
  const failed = !running && run?.status === "failed";
  const next = nextScanLabel(scan);
  const reason = failed
    ? `The last scan failed${run && run.boardErrors > 0 ? `: ${run.boardErrors} job boards did not respond` : ""}.`
    : null;
  return (
    <div
      className={`panel row disc-strip${failed ? " attn" : ""}`}
      data-testid="discover-strip"
      data-state={running ? "running" : failed ? "failed" : "idle"}
    >
      <span>
        <span className="dot" />
        <b data-testid="discover-strip-status">{running ? "Scanning…" : failed ? "Scan failed" : scanLabel(scan)}</b>
      </span>
      <span className="muted" data-testid="discover-strip-companies">{scan.companies} companies · {scan.boards} boards</span>
      {run && !failed && !running && (
        <>
          <span className="muted" data-testid="discover-strip-counts">
            <b className="mono">{run.found}</b> seen → <b className="mono">{Math.max(0, run.found - run.duplicates)}</b> new →{" "}
            <b className="mono">{run.added}</b> passed filters
          </span>
          <span className="muted" data-testid="discover-strip-closed">{run.closedDropped} closed postings dropped</span>
          <span className="mono xs disc-cost">$0.00</span>
        </>
      )}
      {reason && <span className="small" data-testid="discover-strip-reason" role="alert">{reason}</span>}
      {error && <span className="small" role="alert" data-testid="discover-strip-error">{error}</span>}
      <span className="grow" />
      {next && <span className="small muted">{next}</span>}
      <Button onClick={onScan} busy={running} data-testid="discover-scan-now">{failed ? "Retry" : "Scan now"}</Button>
      <Hood text="scan.mjs · liveness check · repost detection · zero-token title/location triage" />
    </div>
  );
}
