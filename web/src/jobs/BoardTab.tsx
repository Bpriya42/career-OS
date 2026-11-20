// Board view (JOB-2): one column per stage, a Move to menu on every card, and a Closed toggle (port of Archive.tsx).
import { useState } from "react";
import type { ClosedOutcome, JobList, JobSummary, Meta, OfferOutcome, RejectionOutcome } from "@shared/types";
import { ApiError, apiSend } from "../lib/api";
import { Link } from "../lib/router";
import { useToast } from "../lib/toast";
import { useApi } from "../lib/useApi";
import { Button } from "../ui/Button";
import { Chip } from "../ui/Chip";
import { Empty } from "../ui/Empty";
import { Panel } from "../ui/Panel";
import { PostedChip } from "../ui/PostedChip";
import { PostingLink } from "../ui/PostingLink";
import { Skeleton } from "../ui/Skeleton";
import { MoveMenu, moveTargets, type MoveTarget } from "./MoveMenu";
import { OFFER_OUTCOMES, OutcomeDialog, REJECTED_FROM } from "./OutcomeDialog";

type Pending =
  | { kind: "rejected"; job: JobSummary; target: MoveTarget }
  | { kind: "offer"; job: JobSummary; target: MoveTarget }
  | { kind: "offer-decision"; job: JobSummary };

export const STALE_MESSAGE = "This job changed since you opened it. Reloaded.";

export function BoardTab({ onChanged }: { onChanged: () => void }) {
  const metaQ = useApi<Meta>("/meta");
  const jobsQ = useApi<JobList>("/jobs?view=all");
  const toast = useToast();
  const [pending, setPending] = useState<Pending | null>(null);
  const [busy, setBusy] = useState(false);
  const [showClosed, setShowClosed] = useState(false);

  const meta = metaQ.data;
  const jobs = jobsQ.data?.jobs ?? null;
  if (meta === null || jobs === null) {
    const error = metaQ.error ?? jobsQ.error;
    if (error !== null)
      return (
        <div className="error-box" role="alert">
          {error}{" "}
          <Button onClick={() => { void metaQ.reload(); void jobsQ.reload(); }}>Retry</Button>
        </div>
      );
    return <Skeleton rows={4} />;
  }

  const open = jobs.filter((j) => j.closedOutcome === null);
  const closed = jobs.filter((j) => j.closedOutcome !== null);

  const refresh = async () => {
    await jobsQ.reload();
    onChanged();
  };

  const run = async (call: () => Promise<unknown>, done: string | null) => {
    setBusy(true);
    try {
      await call();
      if (done) toast(done, "jobs");
    } catch (e) {
      if (e instanceof ApiError && e.status === 409) toast(STALE_MESSAGE, "jobs");
      else toast(e instanceof Error ? e.message : String(e), "jobs");
    } finally {
      setBusy(false);
      setPending(null);
      await refresh();
    }
  };

  const move = (job: JobSummary, body: Record<string, unknown>, label: string) =>
    run(() => apiSend("POST", `/jobs/${job.id}/move`, body), `Moved ${job.title} to ${label}.`);

  const pick = (job: JobSummary, target: MoveTarget) => {
    if (target.to === "rejected") setPending({ kind: "rejected", job, target });
    else if (target.to === "offer") setPending({ kind: "offer", job, target });
    else void move(job, { to: target.to }, target.label);
  };

  const confirm = (value: string) => {
    if (!pending) return;
    if (pending.kind === "rejected")
      void move(pending.job, { to: "rejected", rejectionOutcome: value as RejectionOutcome }, "Rejected");
    else if (pending.kind === "offer")
      void move(pending.job, { to: "offer", offerOutcome: value as OfferOutcome }, "Offer");
    else
      void run(
        () => apiSend("POST", `/jobs/${pending.job.id}/offer`, { outcome: value }),
        `Offer ${value}.`,
      );
  };

  const outcomeChip = (j: JobSummary) => {
    if (j.column === "offer") return <Chip tone="ok">Offer · {j.offerOutcome ?? "pending"}</Chip>;
    if (j.column === "rejected" && j.rejectionOutcome)
      return <Chip tone="bad">{meta.rejectionOutcomes[j.rejectionOutcome]}</Chip>;
    return null;
  };

  const closedOutcomes = Object.keys(meta.closedOutcomes) as ClosedOutcome[];

  return (
    <>
      <div className="xs muted">
        Move a card with its menu (works on phone too). Moving to Rejected asks where it was rejected; moving to
        Offer asks for the outcome.
      </div>
      <div className="row between" style={{ margin: "8px 0" }}>
        <span className="small muted">{open.length} on the board</span>
        <Button aria-expanded={showClosed} data-testid="board-closed-toggle" onClick={() => setShowClosed((v) => !v)}>
          Closed ({closed.length})
        </Button>
      </div>
      {showClosed && (
        <Panel data-testid="board-closed" style={{ marginBottom: 12 }}>
          {closed.length === 0 && <div className="muted small">No closed jobs yet.</div>}
          {closedOutcomes.map((o) => {
            const group = closed.filter((j) => j.closedOutcome === o);
            if (group.length === 0) return null;
            return (
              <section key={o} data-outcome={o}>
                <h3 style={{ margin: "6px 0" }}>
                  {meta.closedOutcomes[o]} <span className="mono xs">{group.length}</span>
                </h3>
                {group.map((j) => (
                  <div key={j.id} className="item" data-testid={`board-closed-${j.id}`}>
                    <div className="grow">
                      <b><PostingLink url={j.url}>{j.title}</PostingLink></b> · {j.company}
                      <div className="xs muted">from {meta.labels[j.column]}</div>
                    </div>
                    <PostedChip postedAt={j.postedAt} seenAt={j.capturedAt} data-testid={`board-posted-${j.id}`} />
                    <Link className="btn" to={{ name: "job", id: j.id, step: j.nextStep }}>Open</Link>
                  </div>
                ))}
              </section>
            );
          })}
        </Panel>
      )}
      <div className="jobs-board-scroll" data-testid="board-scroll">
        <div className="jobs-board-grid">
          {meta.boardColumns.map((stage) => {
            const cards = open.filter((j) => meta.stageOf[j.column] === stage);
            const label = meta.stageLabels[stage];
            return (
              <Panel key={stage} className="jobs-col" aria-label={label} data-testid={`board-col-${stage}`}>
                <div className="row between">
                  <h2>{label}</h2>
                  <span className="mono xs" data-testid={`board-count-${stage}`}>{cards.length}</span>
                </div>
                {cards.length === 0 && <div className="xs muted">Empty</div>}
                {cards.map((j) => (
                  <div key={j.id} className="jobs-card" data-testid={`board-card-${j.id}`}>
                    <b className="small"><PostingLink url={j.url}>{j.title}</PostingLink></b>
                    <div className="xs muted">{j.company}</div>
                    <PostedChip postedAt={j.postedAt} seenAt={j.capturedAt} data-testid={`board-posted-${j.id}`} />
                    {outcomeChip(j)}
                    {j.column === "offer" && j.offerOutcome === "pending" && (
                      <Button className="link" onClick={() => setPending({ kind: "offer-decision", job: j })}>
                        Offer outcome…
                      </Button>
                    )}
                    <MoveMenu id={j.id} title={j.title} targets={moveTargets(meta, j.column)} onPick={(t) => pick(j, t)} />
                  </div>
                ))}
              </Panel>
            );
          })}
        </div>
      </div>
      {jobs.length === 0 && <Empty text="Nothing on the board yet." />}
      {pending?.kind === "rejected" && (
        <OutcomeDialog
          title="Rejected from?"
          options={REJECTED_FROM}
          initial={meta.rejectionFrom[pending.job.column] ?? "rejected_direct"}
          busy={busy}
          onConfirm={confirm}
          onCancel={() => setPending(null)}
        />
      )}
      {(pending?.kind === "offer" || pending?.kind === "offer-decision") && (
        <OutcomeDialog
          title="Offer outcome?"
          options={OFFER_OUTCOMES.map((o) => ({ value: o.value, label: meta.offerOutcomes[o.value] ?? o.label }))}
          initial="pending"
          busy={busy}
          onConfirm={confirm}
          onCancel={() => setPending(null)}
        />
      )}
    </>
  );
}
