import { useState } from "react";
import type { ScanResultRow } from "@shared/types";
import { ago, dayShort } from "@shared/format";
import { ApiError, apiSend } from "../../lib/api";
import { navigate } from "../../lib/router";
import { useToast } from "../../lib/toast";
import { Button } from "../../ui/Button";
import { Chip, type ChipTone } from "../../ui/Chip";
import { PostingLink } from "../../ui/PostingLink";
import { errText } from "./tasks";

const ORD = ["", "", "2nd", "3rd"];
const ordinal = (n: number) => ORD[n] || `${n}th`;

/** One signal chip by priority: warm path › trigger › repost › above band. */
export function signalChip(row: ScanResultRow): { text: string; tone: ChipTone } | null {
  const s = row.signals;
  if (s.warmCount > 0) return { text: `You know ${s.warmCount}`, tone: "camp" };
  if (s.triggerContactIds.length > 0) return { text: "A saved person is waiting", tone: "camp" };
  if (s.repostCount > 0) return { text: `Reposted · ${ordinal(s.repostCount + 1)} time`, tone: "warn" };
  if (s.aboveBand) return { text: "Asks 3+ yrs", tone: "warn" };
  return null;
}

export function ResultRow({
  row, onChanged, onError,
}: { row: ScanResultRow; onChanged: () => void; onError: (msg: string | null) => void }) {
  const [busy, setBusy] = useState<"evaluate" | "skip" | "restore" | null>(null);
  const toast = useToast();
  const sig = signalChip(row);
  const age = row.postedAt ? ago(row.postedAt) : `seen ${dayShort(row.firstSeen)}`;

  const evaluate = async () => {
    setBusy("evaluate");
    onError(null);
    try {
      const out = await apiSend<{ job: { id: number } }>("POST", `/discover/${row.id}/evaluate`);
      toast("Evaluating… screening costs about $0.01.");
      navigate({ name: "job", id: out.job.id, step: "decide" });
    } catch (e) {
      const body = e instanceof ApiError ? (e.body as { jobId?: unknown } | null) : null;
      if (e instanceof ApiError && e.status === 409 && typeof body?.jobId === "number") {
        toast("Already tracked. Opening it.");
        navigate({ name: "job", id: body.jobId, step: "decide" });
      } else {
        onError(errText(e));
        setBusy(null);
      }
    }
  };
  const move = async (kind: "skip" | "restore") => {
    setBusy(kind);
    onError(null);
    try {
      await apiSend("POST", `/discover/${row.id}/${kind}`, kind === "skip" ? {} : undefined);
      onChanged();
    } catch (e) {
      onError(errText(e));
    }
    setBusy(null);
  };

  return (
    <div className="item" data-testid={`discover-row-${row.id}`} title={row.groupReason || undefined}>
      <div className="grow">
        <b><PostingLink url={row.url}>{row.title}</PostingLink></b>
        <div className="small muted">
          {[row.company, row.location, row.companyTier ? `Tier ${row.companyTier}` : null, row.sourceLabel].filter(Boolean).join(" · ")}
        </div>
      </div>
      <Chip tone={row.fresh ? "ok" : "neutral"} data-testid={`discover-fresh-${row.id}`}>{age}</Chip>
      {sig && <Chip tone={sig.tone} data-testid={`discover-signal-${row.id}`}>{sig.text}</Chip>}
      {row.group !== "skip" && (
        <Button onClick={() => void evaluate()} busy={busy === "evaluate"} aria-label={`Evaluate ${row.title}`}>Evaluate</Button>
      )}
      {row.group === "skip" ? (
        <Button onClick={() => void move("restore")} busy={busy === "restore"} aria-label={`Restore ${row.title}`}>Restore</Button>
      ) : (
        <Button className="link" onClick={() => void move("skip")} busy={busy === "skip"} aria-label={`Skip ${row.title}`}>Skip</Button>
      )}
    </div>
  );
}
