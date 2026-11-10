import { useState } from "react";
import type { ContestConfirmOut, EstimateOut, GapList, Job, Provenance, ResumeLine } from "@shared/types";
import { ApiError, apiSend } from "../../lib/api";
import { Link } from "../../lib/router";
import { useApi } from "../../lib/useApi";
import { useToast } from "../../lib/toast";
import { Button } from "../../ui/Button";
import { Panel } from "../../ui/Panel";
import { Skeleton } from "../../ui/Skeleton";
import { CandidatesPicker } from "./CandidatesPicker";
import { ContestPanel, STALE_TEXT, type ContestTarget } from "./ContestPanel";
import { GapsPanel } from "./GapsPanel";
import { TruthLine } from "./TruthLine";
import "./truth.css";

type Open = { kind: "contest"; target: ContestTarget } | { kind: "candidates"; lineNo: number } | null;

/** Lines still in the current version (resolved ones are hidden), grouped by section in resume order. */
export function groupBySection(lines: ResumeLine[]): { section: string; lines: ResumeLine[] }[] {
  const out: { section: string; lines: ResumeLine[] }[] = [];
  for (const l of lines) {
    if (l.resolution) continue;
    const g = out.find((x) => x.section === l.section);
    if (g) g.lines.push(l);
    else out.push({ section: l.section, lines: [l] });
  }
  return out;
}

export const stillNeedText = (n: number): string =>
  n === 0 ? "Every line traced. Download unlocked." : `Resume updated. ${n} ${n === 1 ? "line still needs" : "lines still need"} a source.`;

export const openRed = (p: Provenance): number => p.lines.filter((l) => l.class === "no_source" && !l.resolution).length;

export function TruthView({ job, onChanged }: { job: Job; onChanged?: () => void }) {
  const toast = useToast();
  const prov = useApi<Provenance>(`/jobs/${job.id}/resume/provenance`);
  const gaps = useApi<GapList>(`/jobs/${job.id}/gaps`);
  const p = prov.data;
  const red = p ? openRed(p) : 0;
  const est = useApi<EstimateOut>(red > 0 ? "/estimate?action=resume_edit" : null);
  const [open, setOpen] = useState<Open>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<{ text: string; stale: boolean; cap: boolean } | null>(null);

  const refresh = () => {
    void prov.reload();
    void gaps.reload();
    onChanged?.();
  };

  const fail = (e: unknown) => {
    const stale = e instanceof ApiError && e.status === 409 && e.code === "stale";
    const cap = e instanceof ApiError && e.status === 409 && e.code === "spend_cap";
    setError({ text: stale ? STALE_TEXT : e instanceof Error ? e.message : String(e), stale, cap });
  };

  const edit = async (path: string, body: unknown, done: string) => {
    setBusy(true);
    setError(null);
    try {
      await apiSend<Provenance>("POST", path, body);
      setOpen(null);
      toast(done);
      refresh();
    } catch (e) {
      fail(e);
    } finally {
      setBusy(false);
    }
  };

  const remove = (n: number) =>
    p && edit(`/jobs/${job.id}/resume/lines/${n}/remove`, { baseVersion: p.version }, "Line removed.");
  const replace = (n: number, sourcePath: string, sourceText: string) =>
    p && edit(`/jobs/${job.id}/resume/lines/${n}/replace`, { baseVersion: p.version, sourcePath, sourceText }, "Line replaced.");

  const confirmed = (out: ContestConfirmOut) => {
    setOpen(null);
    setError(null);
    toast(stillNeedText(openRed(out.provenance)));
    refresh();
  };

  if (!p) {
    if (prov.error) {
      return (
        <div className="error-box" role="alert" data-testid="truth-error">
          <span>{prov.error}</span>
          <Button onClick={() => void prov.reload()}>Retry</Button>
        </div>
      );
    }
    return <Skeleton rows={3} />;
  }

  const groups = groupBySection(p.lines);
  const contest = open?.kind === "contest" ? open : null;
  return (
    <>
      <Panel data-testid="truth-view">
        <div className="row between">
          <h2>Resume · truth view</h2>
          <span className="xs muted truth-legend" data-testid="truth-legend">
            <span className="lg-traced">green traced</span>
            <span className="lg-reworded">blue reworded</span>
            <span className="lg-red">red no source</span>
          </span>
        </div>
        {groups.map((g) => (
          <div className="truth-section" key={g.section} data-testid={`truth-section-${g.section}`}>
            <h3>{g.section}</h3>
            {g.lines.map((l) => (
              <TruthLine
                key={l.lineNo}
                line={l}
                removeEst={est.data?.usd ?? null}
                busy={busy}
                onRemove={() => void remove(l.lineNo)}
                onReplace={() => { setError(null); setOpen({ kind: "candidates", lineNo: l.lineNo }); }}
                onContest={() => { setError(null); setOpen({ kind: "contest", target: { lineNo: l.lineNo } }); }}
              />
            ))}
          </div>
        ))}
        {error && (
          <div className="contest-notice" role="alert" data-testid="truth-edit-error">
            <span>
              {error.text}
              {error.cap && <> Raise the cap or wait for next month in <Link to={{ name: "settings" }}>Settings</Link>.</>}
            </span>
            {error.stale && <Button onClick={() => { setError(null); refresh(); }}>Check again</Button>}
          </div>
        )}
      </Panel>
      {open?.kind === "candidates" && (
        <CandidatesPicker
          jobId={job.id}
          lineNo={open.lineNo}
          busy={busy}
          onPick={(path, text) => void replace(open.lineNo, path, text)}
          onCancel={() => setOpen(null)}
        />
      )}
      {contest && (
        <ContestPanel
          key={"lineNo" in contest.target ? `l${contest.target.lineNo}` : contest.target.gapKey}
          jobId={job.id}
          target={contest.target}
          onConfirmed={confirmed}
          onCancel={() => setOpen(null)}
        />
      )}
      <GapsPanel gaps={gaps.data} error={gaps.error} onRetry={() => void gaps.reload()} onContest={(gapKey) => { setError(null); setOpen({ kind: "contest", target: { gapKey } }); }} />
    </>
  );
}
