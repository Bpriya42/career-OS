// Rejection (FR-17) and Close… (D9) dialogs. The outcome shown is the one the service will record.
import { useState, type ReactNode } from "react";
import type { ClosedOutcome, JobSummary, Meta } from "../types";
import { closeJob } from "./moves";

export function Modal(props: { title: string; children: ReactNode; onCancel: () => void }) {
  return (
    <div className="overlay" onClick={props.onCancel}>
      <div className="dialog" role="dialog" aria-label={props.title} onClick={(e) => e.stopPropagation()}>
        <h2>{props.title}</h2>
        {props.children}
      </div>
    </div>
  );
}

export function RejectDialog(props: {
  job: JobSummary;
  meta: Meta;
  onCancel: () => void;
  onConfirm: (note: string) => Promise<void>;
}) {
  const [note, setNote] = useState("");
  const outcome = props.meta.rejectionFrom[props.job.column];
  return (
    <Modal title={`Reject: ${props.job.title}`} onCancel={props.onCancel}>
      <p>
        Rejected from {props.meta.labels[props.job.column]} → recorded as <code>{outcome}</code>
        {outcome && <span className="muted"> ({props.meta.rejectionOutcomes[outcome]})</span>}
      </p>
      <label>
        Note (optional)
        <textarea rows={3} value={note} onChange={(e) => setNote(e.target.value)} />
      </label>
      <div className="row">
        <button className="primary" onClick={() => props.onConfirm(note)}>
          Move to Rejected
        </button>
        <button onClick={props.onCancel}>Cancel</button>
      </div>
    </Modal>
  );
}

export function CloseDialog(props: {
  job: JobSummary;
  meta: Meta;
  onCancel: () => void;
  onDone: (error: string | null) => void;
}) {
  const outcomes = Object.entries(props.meta.closedOutcomes) as [ClosedOutcome, string][];
  const [outcome, setOutcome] = useState<ClosedOutcome>(outcomes[0][0]);
  const [note, setNote] = useState("");
  return (
    <Modal title={`Close: ${props.job.title}`} onCancel={props.onCancel}>
      <p className="muted">The card leaves the board and goes to the Archive.</p>
      {outcomes.map(([key, label]) => (
        <label key={key} className="radio">
          <input type="radio" name="outcome" checked={outcome === key} onChange={() => setOutcome(key)} />
          {label}
        </label>
      ))}
      <label>
        Note (optional)
        <textarea rows={3} value={note} onChange={(e) => setNote(e.target.value)} />
      </label>
      <div className="row">
        <button className="primary" onClick={async () => props.onDone(await closeJob(props.job.id, outcome, note))}>
          Close card
        </button>
        <button onClick={props.onCancel}>Cancel</button>
      </div>
    </Modal>
  );
}
