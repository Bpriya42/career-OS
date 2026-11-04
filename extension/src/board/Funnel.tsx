// Funnel page (plan §12.6, FR-19/20): stage bars with conversion, rejection outcomes side by side, Removed by
// reason, Closed outcomes. Plain HTML/CSS bars; every number comes from GET /funnel.
import { useEffect, useState } from "react";
import { callService } from "../messages";
import type { FunnelFilters, FunnelReport, Meta } from "../types";

export const REMOVED_LABEL: Record<string, string> = {
  gate_failed: "Gate failed",
  low_score: "Low score",
  manual: "Removed by you",
  manual_borderline: "Borderline, removed by you",
  other: "Other (duplicate, stale…)",
};

export function funnelQuery(f: FunnelFilters): string {
  const q = new URLSearchParams();
  for (const [k, v] of Object.entries(f)) if (v) q.set(k, v);
  const s = q.toString();
  return s ? `/funnel?${s}` : "/funnel";
}

export const pct = (x: number | null) => (x == null ? "" : `${Math.round(x * 100)}%`);

function Bar({ label, n, max, note }: { label: string; n: number; max: number; note?: string }) {
  const width = max > 0 ? Math.max((n / max) * 100, n > 0 ? 2 : 0) : 0;
  return (
    <div className="bar-row">
      <span className="bar-label">{label}</span>
      <span className="bar-track">
        <span className="bar-fill" style={{ width: `${width}%` }} />
      </span>
      <span className="bar-n">{n}</span>
      <span className="bar-note muted">{note}</span>
    </div>
  );
}

export function Funnel({ meta }: { meta: Meta }) {
  const [filters, setFilters] = useState<FunnelFilters>({});
  const [report, setReport] = useState<FunnelReport | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let live = true;
    callService<FunnelReport>({ path: funnelQuery(filters) }).then((r) => {
      if (!live) return;
      if (r.ok) {
        setReport(r.data);
        setError(null);
      } else setError(r.error);
    });
    return () => {
      live = false;
    };
  }, [filters]);

  const set = (k: keyof FunnelFilters) => (e: { target: { value: string } }) =>
    setFilters({ ...filters, [k]: e.target.value || undefined });
  const opts = report?.options;
  const stageMax = Math.max(0, ...(report?.stages.map((s) => s.reached) ?? []));
  const removedMax = Math.max(0, ...Object.values(report?.removed ?? {}));

  return (
    <section className="funnel page">
      <h2>Funnel</h2>
      <div className="filters">
        <label>
          From
          <input type="date" aria-label="from" value={filters.from ?? ""} onChange={set("from")} />
        </label>
        <label>
          To
          <input type="date" aria-label="to" value={filters.to ?? ""} onChange={set("to")} />
        </label>
        <label>
          Source
          <select aria-label="source" value={filters.source ?? ""} onChange={set("source")}>
            <option value="">All</option>
            {opts?.sources.map((s) => (
              <option key={s} value={s}>
                {s}
              </option>
            ))}
          </select>
        </label>
        <label>
          Lane
          <select aria-label="lane" value={filters.lane ?? ""} onChange={set("lane")}>
            <option value="">All</option>
            {opts?.lanes.map((l) => (
              <option key={l} value={l}>
                {opts.laneLabels[l] ?? l}
              </option>
            ))}
          </select>
        </label>
        <label>
          Company
          <select aria-label="company" value={filters.company ?? ""} onChange={set("company")}>
            <option value="">All</option>
            {opts?.companies.map((c) => (
              <option key={c} value={c}>
                {c}
              </option>
            ))}
          </select>
        </label>
        <button onClick={() => setFilters({})}>Clear</button>
      </div>
      {error && <div className="notice error">{error}</div>}
      {report && (
        <>
          <h3>Stages</h3>
          <div className="bars" data-testid="stages">
            {report.stages.map((s) => (
              <Bar
                key={s.column}
                label={meta.labels[s.column]}
                n={s.reached}
                max={stageMax}
                note={s.conversionFromPrev == null ? "" : `${pct(s.conversionFromPrev)} of previous`}
              />
            ))}
          </div>
          <p className="muted small">
            Cards that ever reached each column in the range. Borderline awaiting review now: {report.borderlineAwaiting}
          </p>

          <h3>Rejected</h3>
          <div className="tiles" data-testid="rejected">
            {(Object.keys(meta.rejectionOutcomes) as (keyof typeof report.rejected)[]).map((o) => (
              <div key={o} className="tile">
                <div className="tile-n">{report.rejected[o] ?? 0}</div>
                <div className="muted small">{meta.rejectionOutcomes[o]}</div>
              </div>
            ))}
          </div>

          <h3>Removed by reason</h3>
          <div className="bars" data-testid="removed">
            {Object.entries(report.removed).map(([reason, n]) => (
              <Bar key={reason} label={REMOVED_LABEL[reason] ?? reason} n={n} max={removedMax} />
            ))}
          </div>

          <h3>Closed</h3>
          <div className="tiles" data-testid="closed">
            {(Object.keys(meta.closedOutcomes) as (keyof typeof report.closed)[]).map((o) => (
              <div key={o} className="tile">
                <div className="tile-n">{report.closed[o] ?? 0}</div>
                <div className="muted small">{meta.closedOutcomes[o]}</div>
              </div>
            ))}
          </div>
        </>
      )}
    </section>
  );
}
