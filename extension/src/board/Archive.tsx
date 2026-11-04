// Archive drawer (D9, ADR 0007, plan §12.6): Closed cards leave the active columns and are listed here by
// outcome. Closing is final: the service refuses every move of a closed card (plan §7.8), so there is no
// Reopen; a card closed by mistake keeps its full history in the detail view.
import type { ClosedOutcome, JobSummary, Meta } from "../types";

export const closedDate = (iso: string | null) =>
  iso ? new Date(iso).toLocaleDateString(undefined, { year: "numeric", month: "short", day: "numeric" }) : "";

interface Props {
  meta: Meta;
  jobs: JobSummary[]; // closed cards only
  onOpen: (id: number) => void;
  onClose: () => void;
}

export function Archive({ meta, jobs, onOpen, onClose }: Props) {
  const outcomes = Object.keys(meta.closedOutcomes) as ClosedOutcome[];
  const newestFirst = [...jobs].sort((a, b) => (b.closedAt ?? "").localeCompare(a.closedAt ?? ""));
  return (
    <aside className="archive" aria-label="Archive">
      <div className="row spread">
        <h2>Archive</h2>
        <button className="link" onClick={onClose}>
          Close
        </button>
      </div>
      <p className="muted small">Closed cards: accepted, withdrew, or closed for business needs. Closing is final.</p>
      {jobs.length === 0 && <p className="muted">No closed cards yet.</p>}
      {outcomes.map((o) => {
        const group = newestFirst.filter((j) => j.closedOutcome === o);
        if (group.length === 0) return null;
        return (
          <section key={o} className="archive-group" data-outcome={o}>
            <h3>
              {meta.closedOutcomes[o]} <span className="muted">{group.length}</span>
            </h3>
            {group.map((j) => (
              <div key={j.id} className="archive-item" onClick={() => onOpen(j.id)}>
                <strong>{j.title}</strong> · {j.company}
                <div className="muted small">
                  from {meta.labels[j.column]}
                  {j.closedAt && ` · closed ${closedDate(j.closedAt)}`}
                </div>
              </div>
            ))}
          </section>
        );
      })}
    </aside>
  );
}
