// INS-1 v1: the funnel (moved from extension/src/board/Funnel.tsx). Bars Applied, Screen, Interview, Offer.
import { useMemo, useState } from "react";
import type { FunnelFilters, FunnelReport } from "@shared/types";
import { useApi } from "../lib/useApi";
import { Button } from "../ui/Button";
import { Panel } from "../ui/Panel";
import { Skeleton } from "../ui/Skeleton";

const BARS: { column: string; label: string }[] = [
  { column: "applied", label: "Applied" },
  { column: "screening", label: "Screen" },
  { column: "interview", label: "Interview" },
  { column: "offer", label: "Offer" },
];

export function funnelQuery(f: FunnelFilters): string {
  const q = new URLSearchParams();
  for (const [k, v] of Object.entries(f)) if (v) q.set(k, v);
  const s = q.toString();
  return s ? `/funnel?${s}` : "/funnel";
}

const count = (r: FunnelReport, column: string) => r.stages.find((s) => s.column === column)?.reached ?? 0;

/** The plain-language reading line under the bars. */
export function reading(r: FunnelReport): string {
  const applied = count(r, "applied");
  const screen = count(r, "screening");
  if (applied === 0) return "Nothing applied in this range yet.";
  if (screen / applied < 0.25) return "Applied → screen is low. More access will help more than more resumes.";
  return `${screen} of ${applied} applications reached a screen.`;
}

const isoDay = (d: Date) => d.toISOString().slice(0, 10);

export function FunnelPanel() {
  const defaults = useMemo<FunnelFilters>(() => ({ from: isoDay(new Date(Date.now() - 30 * 86_400_000)) }), []);
  const [filters, setFilters] = useState<FunnelFilters>(defaults);
  const { data, error, reload } = useApi<FunnelReport>(funnelQuery(filters));
  const set = (k: keyof FunnelFilters) => (e: { target: { value: string } }) =>
    setFilters({ ...filters, [k]: e.target.value || undefined });
  const opts = data?.options;
  const max = data ? Math.max(1, ...BARS.map((b) => count(data, b.column))) : 1;

  return (
    <Panel data-testid="funnel-panel" style={{ display: "flex", flexDirection: "column", gap: 10 }}>
      <b>Funnel, last 30 days</b>
      <div className="funnel-filters">
        <label className="f">From
          <input type="date" aria-label="From" value={filters.from ?? ""} onChange={set("from")} />
        </label>
        <label className="f">To
          <input type="date" aria-label="To" value={filters.to ?? ""} onChange={set("to")} />
        </label>
        <label className="f">Source
          <select aria-label="Source" value={filters.source ?? ""} onChange={set("source")}>
            <option value="">All</option>
            {opts?.sources.map((s) => <option key={s} value={s}>{s}</option>)}
          </select>
        </label>
        <label className="f">Lane
          <select aria-label="Lane" value={filters.lane ?? ""} onChange={set("lane")}>
            <option value="">All</option>
            {opts?.lanes.map((l) => <option key={l} value={l}>{opts.laneLabels[l] ?? l}</option>)}
          </select>
        </label>
        <label className="f">Company
          <select aria-label="Company" value={filters.company ?? ""} onChange={set("company")}>
            <option value="">All</option>
            {opts?.companies.map((c) => <option key={c} value={c}>{c}</option>)}
          </select>
        </label>
        <Button onClick={() => setFilters(defaults)}>Reset</Button>
      </div>
      {error !== null && data === null && (
        <div className="error-box" role="alert">
          {error} <Button onClick={() => void reload()}>Retry</Button>
        </div>
      )}
      {data === null && error === null && <Skeleton rows={2} />}
      {data !== null && (
        <>
          <div style={{ display: "grid", gap: 8 }} data-testid="funnel-bars">
            {BARS.map((b) => {
              const n = count(data, b.column);
              return (
                <div key={b.column} className="funnel-bar" data-testid={`funnel-${b.column}`}>
                  <span>{b.label}</span>
                  <span className="progress">
                    <i style={{ width: `${(n / max) * 100}%`, background: "var(--hl-green)" }} />
                  </span>
                  <span className="mono" data-testid={`funnel-n-${b.column}`}>{n}</span>
                </div>
              );
            })}
          </div>
          <div className="insight" data-testid="funnel-reading">{reading(data)}</div>
          <div className="xs muted" data-testid="funnel-rejected">
            Rejected: no screen {data.rejected.rejected_direct} · after screen {data.rejected.rejected_after_screen} ·
            after interview {data.rejected.rejected_after_interview}
            {" · "}Offers: pending {data.offers.pending} · accepted {data.offers.accepted} · declined {data.offers.declined}
          </div>
        </>
      )}
    </Panel>
  );
}
