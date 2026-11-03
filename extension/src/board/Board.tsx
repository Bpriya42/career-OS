// Seven columns with native drag-and-drop (plan §12.6). A drop is checked against meta.transitions first.
import { useState } from "react";
import type { Column, JobSummary, Meta } from "../types";
import { type Action, runAction } from "./actions";
import { Card } from "./Card";
import { CloseDialog, RejectDialog } from "./Dialogs";
import { canDrop, moveJob } from "./moves";

interface Props {
  meta: Meta;
  jobs: JobSummary[];
  onOpen: (id: number) => void;
  onChanged: () => void;
  onError: (msg: string | null) => void;
}

export function Board({ meta, jobs, onOpen, onChanged, onError }: Props) {
  const [dragging, setDragging] = useState<JobSummary | null>(null);
  const [rejecting, setRejecting] = useState<JobSummary | null>(null);
  const [closing, setClosing] = useState<JobSummary | null>(null);

  const move = async (job: JobSummary, to: Column, note?: string) => {
    const err = await moveJob(job.id, { to, note });
    onError(err);
    onChanged();
  };

  const act = async (job: JobSummary, action: Action) => {
    onError(await runAction(job.id, action));
    onChanged();
  };

  const drop = (to: Column) => {
    const job = dragging;
    setDragging(null);
    if (!job || !canDrop(meta, job.column, to)) return;
    if (to === "rejected") setRejecting(job);
    else move(job, to);
  };

  return (
    <div className="columns">
      {meta.columns.map((col) => {
        const allowed = dragging ? canDrop(meta, dragging.column, col) : false;
        const blocked = dragging && !allowed && dragging.column !== col;
        return (
          <section
            key={col}
            className={`column${allowed ? " drop-ok" : ""}${blocked ? " drop-no" : ""}`}
            title={blocked ? `Can't move ${meta.labels[dragging.column]} → ${meta.labels[col]}` : undefined}
            onDragOver={(e) => {
              if (allowed) e.preventDefault(); // only allowed columns accept the drop; others snap back
            }}
            onDrop={(e) => {
              e.preventDefault();
              drop(col);
            }}
          >
            <h2>
              {meta.labels[col]} <span className="muted">{jobs.filter((j) => j.column === col).length}</span>
            </h2>
            {jobs
              .filter((j) => j.column === col)
              .map((j) => (
                <Card
                  key={j.id}
                  job={j}
                  meta={meta}
                  onOpen={() => onOpen(j.id)}
                  onDragStart={() => setDragging(j)}
                  onDragEnd={() => setDragging(null)}
                  onClose={() => setClosing(j)}
                  onMove={(to) => move(j, to)}
                  onAction={(a) => act(j, a)}
                />
              ))}
          </section>
        );
      })}
      {rejecting && (
        <RejectDialog
          job={rejecting}
          meta={meta}
          onCancel={() => setRejecting(null)}
          onConfirm={async (note) => {
            await move(rejecting, "rejected", note || undefined);
            setRejecting(null);
          }}
        />
      )}
      {closing && (
        <CloseDialog
          job={closing}
          meta={meta}
          onCancel={() => setClosing(null)}
          onDone={(err) => {
            onError(err);
            setClosing(null);
            onChanged();
          }}
        />
      )}
    </div>
  );
}
