// One board card (plan §12.6). Shows what the service computed; decides nothing.
import type { Column, JobSummary, Meta } from "../types";
import { type Action, actionLabel, actionsFor, fitBand, flagLabel, scoreText, STATUS_LABEL } from "./actions";

interface Props {
  job: JobSummary;
  meta: Meta;
  onOpen: () => void;
  onDragStart: () => void;
  onDragEnd: () => void;
  onClose: () => void;
  onMove: (to: Column) => void;
  onAction: (action: Action) => void;
}

export function postingAge(postedAt: string | null, now = Date.now()): { text: string; hours: number } | null {
  if (!postedAt) return null;
  const hours = (now - new Date(postedAt).getTime()) / 3_600_000;
  if (!Number.isFinite(hours)) return null;
  if (hours < 1) return { text: "Posted < 1 h ago", hours };
  if (hours < 48) return { text: `Posted ${Math.floor(hours)} h ago`, hours };
  return { text: `Posted ${Math.floor(hours / 24)} d ago`, hours };
}

export function Card({ job, meta, onOpen, onDragStart, onDragEnd, onClose, onMove, onAction }: Props) {
  const age = postingAge(job.postedAt);
  const fresh = age && age.hours <= (meta.thresholds.freshPostingHours ?? 24);
  const status = STATUS_LABEL[job.processingStatus];
  const restore = job.column === "removed" ? meta.transitions.removed : [];
  const actions = actionsFor(job);
  const detail = job.column === "removed" ? job.removalDetail : job.statusDetail;

  return (
    <article
      className="card"
      draggable
      onDragStart={(e) => {
        e.dataTransfer.setData("text/plain", String(job.id));
        e.dataTransfer.effectAllowed = "move";
        onDragStart();
      }}
      onDragEnd={onDragEnd}
      onClick={onOpen}
    >
      <div className="card-title">{job.title}</div>
      <div className="muted">{job.company}</div>
      <div className="chips">
        {job.location && <span className="chip">{job.location}</span>}
        {status && <span className={`chip status-${job.processingStatus}`}>{status}</span>}
        {job.fitTotal != null && (
          <span className={`chip fit-${fitBand(job.fitTotal, meta)}`}>{scoreText(job.fitTotal, job.fitHigh)}</span>
        )}
        {job.verdict && <span className="chip">{job.verdict}</span>}
        {job.resumeScore != null && <span className="chip">Resume {job.resumeScore}</span>}
        {job.referralFirst && <span className="chip badge">Referral helpful</span>}
        {job.contactCount > 0 && <span className="chip">{job.contactCount} contact{job.contactCount > 1 ? "s" : ""}</span>}
        {job.rejectionOutcome && <span className="chip">{meta.rejectionOutcomes[job.rejectionOutcome]}</span>}
        {age && <span className={`chip${fresh ? " fresh" : ""}`}>{age.text}</span>}
        {job.softFlags.map((f) => (
          <span key={f.kind} className={`chip flag flag-${f.kind}`} title={f.detail}>
            ⚑ {flagLabel(f.kind)}
          </span>
        ))}
      </div>
      {detail && (
        // A card in To Apply with a detail is an edited resume below the threshold or failing Stage 0 (§11.5).
        <div className={`small status-detail${job.processingStatus === "ready" ? " banner" : ""}`}>{detail}</div>
      )}
      {job.sameCompanyCount > 0 && (
        <div className="muted small">
          Also at {job.company}: {job.sameCompanyCount} card{job.sameCompanyCount > 1 ? "s" : ""}
        </div>
      )}
      {(meta.closableFrom.includes(job.column) || restore.length > 0 || actions.length > 0) && (
        <div className="row card-actions" onClick={(e) => e.stopPropagation()}>
          {actions.map((a) => (
            <button key={a} className="link" onClick={() => onAction(a)}>
              {actionLabel(job, a)}
            </button>
          ))}
          {meta.closableFrom.includes(job.column) && (
            <button className="link" onClick={onClose}>
              Close…
            </button>
          )}
          {restore.map((to) => (
            <button key={to} className="link" onClick={() => onMove(to)}>
              {to === "queue" ? "Re-screen" : `Send to ${meta.labels[to]}`}
            </button>
          ))}
        </div>
      )}
    </article>
  );
}
