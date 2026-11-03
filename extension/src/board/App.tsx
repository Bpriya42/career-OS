// Board page shell: loads /meta and /jobs, polls every 3 s (plan §9.6), routes #job=ID to the detail view.
import { useCallback, useEffect, useState } from "react";
import { callService } from "../messages";
import type { JobList, JobSummary, Meta } from "../types";
import { Board } from "./Board";
import { Detail } from "./Detail";

const jobFromHash = () => Number(/#job=(\d+)/.exec(location.hash)?.[1]) || null;

export function App() {
  const [meta, setMeta] = useState<Meta | null>(null);
  const [jobs, setJobs] = useState<JobSummary[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [openId, setOpenId] = useState<number | null>(jobFromHash());
  const [showArchive, setShowArchive] = useState(false);

  const refresh = useCallback(async () => {
    const r = await callService<JobList>({ path: "/jobs" });
    if (r.ok) {
      setJobs(r.data.jobs);
      setError(null);
    } else setError(r.error);
  }, []);

  useEffect(() => {
    callService<Meta>({ path: "/meta" }).then((r) => (r.ok ? setMeta(r.data) : setError(r.error)));
    refresh();
    const t = setInterval(refresh, 3000);
    const onHash = () => setOpenId(jobFromHash());
    addEventListener("hashchange", onHash);
    return () => {
      clearInterval(t);
      removeEventListener("hashchange", onHash);
    };
  }, [refresh]);

  const open = (id: number | null) => {
    history.replaceState(null, "", id ? `#job=${id}` : location.pathname);
    setOpenId(id);
  };

  if (!meta) return <main className="page">{error ? <div className="notice error">{error}</div> : "Loading…"}</main>;

  const active = jobs.filter((j) => !j.closedOutcome);
  const closed = jobs.filter((j) => j.closedOutcome);
  const borderline = active.filter((j) => j.processingStatus === "needs_review").length;

  return (
    <main className="board-page">
      <header className="board-header">
        <h1>career-OS</h1>
        <div className="counts">
          {meta.columns.map((c) => (
            <span key={c} className="chip">
              {meta.labels[c]} {active.filter((j) => j.column === c).length}
            </span>
          ))}
          <span className="chip">Borderline awaiting: {borderline}</span>
        </div>
        <button onClick={() => setShowArchive(!showArchive)}>Archive ({closed.length})</button>
      </header>
      {error && <div className="notice error page-notice">{error}</div>}
      <Board meta={meta} jobs={active} onOpen={open} onChanged={refresh} onError={setError} />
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
