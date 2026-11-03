// One board card (plan §12.6). Shows what the service computed; decides nothing.
import type { Column, JobSummary, Meta } from "../types";

interface Props {
  job: JobSummary;
  meta: Meta;
  onOpen: () => void;
  onDragStart: () => void;
  onDragEnd: () => void;
  onClose: () => void;
  onMove: (to: Column) => void;
}

const STATUS_LABEL: Record<string, string> = {
  awaiting_screening: "awaiting screening",
  needs_review: "needs review",
  screening_failed: "screening failed",
  generation_failed: "generation failed — retry",
  awaiting_generation: "awaiting generation",
  spend_cap_reached: "spend cap reached",
  needs_attention: "needs attention",
};

export function postingAge(postedAt: string | null, now = Date.now()): { text: string; hours: number } | null {
  if (!postedAt) return null;
  const hours = (now - new Date(postedAt).getTime()) / 3_600_000;
  if (!Number.isFinite(hours)) return null;
  if (hours < 1) return { text: "Posted < 1 h ago", hours };
  if (hours < 48) return { text: `Posted ${Math.floor(hours)} h ago`, hours };
  return { text: `Posted ${Math.floor(hours / 24)} d ago`, hours };
}

export function Card({ job, meta, onOpen, onDragStart, onDragEnd, onClose, onMove }: Props) {
  const age = postingAge(job.postedAt);
  const fresh = age && age.hours <= (meta.thresholds.freshPostingHours ?? 24);
  const status = STATUS_LABEL[job.processingStatus];
  const restore = job.column === "removed" ? meta.transitions.removed : [];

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
        {job.fitTotal != null && <span className="chip">Fit {job.fitTotal}</span>}
        {job.verdict && <span className="chip">{job.verdict}</span>}
        {job.resumeScore != null && <span className="chip">Resume {job.resumeScore}</span>}
        {job.referralFirst && <span className="chip badge">Get referral first</span>}
        {job.contactCount > 0 && <span className="chip">{job.contactCount} contact{job.contactCount > 1 ? "s" : ""}</span>}
        {job.rejectionOutcome && <span className="chip">{meta.rejectionOutcomes[job.rejectionOutcome]}</span>}
        {age && <span className={`chip${fresh ? " fresh" : ""}`}>{age.text}</span>}
      </div>
      {job.sameCompanyCount > 0 && (
        <div className="muted small">
          Also at {job.company}: {job.sameCompanyCount} card{job.sameCompanyCount > 1 ? "s" : ""}
        </div>
      )}
      {(meta.closableFrom.includes(job.column) || restore.length > 0) && (
        <div className="row card-actions" onClick={(e) => e.stopPropagation()}>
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
