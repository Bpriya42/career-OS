// Board page shell: loads /meta and /jobs, polls every 3 s (plan §9.6), routes #job=ID to the detail view
// and #funnel / #settings to the funnel and settings pages (plan §12.6).
import { useCallback, useEffect, useState } from "react";
import { callService } from "../messages";
import type { JobList, JobSummary, Meta, Spend } from "../types";
import { Board } from "./Board";
import { Detail } from "./Detail";
import { Funnel } from "./Funnel";
import { money, Settings } from "./Settings";

const jobFromHash = () => Number(/#job=(\d+)/.exec(location.hash)?.[1]) || null;

export type View = "board" | "funnel" | "settings";
const VIEWS: [View, string][] = [
  ["board", "Board"],
  ["funnel", "Funnel"],
  ["settings", "Settings"],
];
const viewFromHash = (): View => (VIEWS.find(([v]) => v !== "board" && location.hash === `#${v}`)?.[0] ?? "board");

export function App() {
  const [meta, setMeta] = useState<Meta | null>(null);
  const [jobs, setJobs] = useState<JobSummary[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [openId, setOpenId] = useState<number | null>(jobFromHash());
  const [view, setView] = useState<View>(viewFromHash());
  const [showArchive, setShowArchive] = useState(false);
  const [spend, setSpend] = useState<Spend | null>(null);

  const refresh = useCallback(async () => {
    const [r, s] = await Promise.all([
      callService<JobList>({ path: "/jobs" }),
      callService<Spend>({ path: "/spend" }),
    ]);
    if (r.ok) {
      setJobs(r.data.jobs);
      setError(null);
    } else setError(r.error);
    if (s.ok) setSpend(s.data);
  }, []);

  useEffect(() => {
    callService<Meta>({ path: "/meta" }).then((r) => (r.ok ? setMeta(r.data) : setError(r.error)));
    refresh();
    const t = setInterval(refresh, 3000);
    const onHash = () => {
      setOpenId(jobFromHash());
      setView(viewFromHash());
    };
    addEventListener("hashchange", onHash);
    return () => {
      clearInterval(t);
      removeEventListener("hashchange", onHash);
    };
  }, [refresh]);

  const open = (id: number | null) => {
    history.replaceState(null, "", id ? `#job=${id}` : location.pathname);
    setOpenId(id);
    setView("board");
  };

  const go = (v: View) => {
    history.replaceState(null, "", v === "board" ? location.pathname : `#${v}`);
    setOpenId(null);
    setView(v);
  };

  if (!meta) return <main className="page">{error ? <div className="notice error">{error}</div> : "Loading…"}</main>;

  const active = jobs.filter((j) => !j.closedOutcome);
  const closed = jobs.filter((j) => j.closedOutcome);
  const borderline = active.filter((j) => j.processingStatus === "needs_review").length;

  return (
    <main className="board-page">
      <header className="board-header">
        <h1>career-OS</h1>
        <nav className="views">
          {VIEWS.map(([v, label]) => (
            <button key={v} className={`tab${view === v ? " active" : ""}`} onClick={() => go(v)}>
              {label}
            </button>
          ))}
        </nav>
        <div className="counts">
          {meta.columns.map((c) => (
            <span key={c} className="chip">
              {meta.labels[c]} {active.filter((j) => j.column === c).length}
            </span>
          ))}
          <span className={`chip${borderline ? " badge" : ""}`}>Borderline awaiting: {borderline}</span>
        </div>
        {spend && (
          <span className={`chip${spend.monthUsd >= spend.capUsd ? " status-spend_cap_reached" : ""}`} title={`${spend.calls} model calls this month`}>
            Spend ${spend.monthUsd.toFixed(2)} / ${spend.capUsd.toFixed(2)}
          </span>
        )}
        <button onClick={() => setShowArchive(!showArchive)}>Archive ({closed.length})</button>
      </header>
      {error && <div className="notice error page-notice">{error}</div>}
      {spend && spend.monthUsd >= spend.capUsd && (
        <div className="notice warn page-notice row" role="status">
          <span>
            Spend cap reached: {money(spend.monthUsd)} of {money(spend.capUsd)} this month. New model runs are paused
            (“Spend cap reached” on the card). Raise the cap in Settings and the paused jobs resume.
          </span>
          {view !== "settings" && (
            <button className="link" onClick={() => go("settings")}>
              Open Settings
            </button>
          )}
        </div>
      )}
      {view === "board" && <Board meta={meta} jobs={active} onOpen={open} onChanged={refresh} onError={setError} />}
      {view === "funnel" && <Funnel meta={meta} />}
      {view === "settings" && <Settings spend={spend} onChanged={refresh} />}
      {showArchive && (
        <aside className="archive">
          <div className="row spread">
            <h2>Archive</h2>
            <button className="link" onClick={() => setShowArchive(false)}>
              Close
            </button>
          </div>
          {closed.length === 0 && <p className="muted">No closed cards yet.</p>}
          {closed.map((j) => (
            <div key={j.id} className="archive-item" onClick={() => open(j.id)}>
              <strong>{j.title}</strong> · {j.company}
              <div className="muted small">
                {meta.closedOutcomes[j.closedOutcome!]} from {meta.labels[j.column]}
              </div>
            </div>
          ))}
        </aside>
      )}
      {openId && <Detail id={openId} meta={meta} onClose={() => open(null)} onChanged={refresh} />}
    </main>
  );
}
