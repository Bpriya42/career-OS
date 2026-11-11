import { useState } from "react";
import type { SuggestionRow, SuggestionsOut } from "@shared/types";
import { apiSend } from "../../lib/api";
import { useToast } from "../../lib/toast";
import { Button } from "../../ui/Button";
import { Hood } from "../../ui/Hood";
import { Panel } from "../../ui/Panel";
import { Progress } from "../../ui/Progress";
import { useTask } from "./useTask";

/** One plain line from the free-form `detail` object: roles seen and where, or round and date. */
export function detailLine(s: SuggestionRow): string {
  const d = s.detail;
  const parts: string[] = [];
  const put = (v: unknown, fmt: (x: string) => string = (x) => x) => {
    if (typeof v === "string" && v.trim()) parts.push(fmt(v));
    else if (typeof v === "number") parts.push(fmt(String(v)));
  };
  if (s.kind === "seen") {
    put(d.roles ?? d.rolesSeen, (x) => `${x} ${x === "1" ? "role" : "roles"} seen`);
    put(d.where ?? d.source);
  } else {
    put(d.round);
    put(d.amount);
    put(d.date, (x) => x.slice(0, 10));
  }
  return parts.join(" · ");
}

function List({
  kind, title, rows, note, onAct, busyId, hood,
}: {
  kind: "seen" | "funded";
  title: string;
  rows: SuggestionRow[];
  note?: string;
  onAct: (row: SuggestionRow, verb: "add" | "dismiss") => void;
  busyId: number | null;
  hood: string;
}) {
  return (
    <Panel className="small" style={{ display: "flex", flexDirection: "column", gap: 6 }} data-testid={`companies-sug-${kind}`}>
      <b>{title}</b>
      {rows.length === 0 && <div className="muted">Nothing new.</div>}
      {rows.map((s) => (
        <div className="co-sug-row" key={s.id} data-testid={`companies-sug-row-${s.id}`}>
          <div className="grow">
            <b>{s.name}</b>
            <div className="xs muted">{detailLine(s)}</div>
          </div>
          <Button busy={busyId === s.id} aria-label={`Add ${s.name}`} data-testid={`companies-sug-add-${s.id}`} onClick={() => onAct(s, "add")}>
            Add
          </Button>
          <Button className="link" disabled={busyId === s.id} aria-label={`Dismiss ${s.name}`} data-testid={`companies-sug-dismiss-${s.id}`} onClick={() => onAct(s, "dismiss")}>
            Dismiss
          </Button>
        </div>
      ))}
      {note && <div className="xs muted">{note}</div>}
      <Hood text={hood} />
    </Panel>
  );
}

export function SuggestionsPanel({
  data, onChanged, pollMs,
}: {
  data: SuggestionsOut;
  onChanged: () => void;
  pollMs?: number;
}) {
  const toast = useToast();
  const [busyId, setBusyId] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);
  const refresh = useTask(() => {
    toast("Suggestions refreshed", "jobs");
    onChanged();
  }, pollMs);

  const act = async (row: SuggestionRow, verb: "add" | "dismiss") => {
    setBusyId(row.id);
    setError(null);
    try {
      await apiSend("POST", `/company-suggestions/${row.id}/${verb}`, verb === "add" ? {} : undefined);
      toast(verb === "add" ? `${row.name} added to tracked companies` : `Dismissed ${row.name}`, "jobs");
      onChanged();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusyId(null);
    }
  };

  const err = error ?? refresh.error;
  return (
    <>
      <div className="row">
        <Button busy={refresh.running} data-testid="companies-refresh" onClick={() => void refresh.start("/company-suggestions/refresh")}>
          Refresh suggestions
        </Button>
      </div>
      {refresh.running && <Progress label="Refreshing suggestions" />}
      {err && <div className="error-box" role="alert" data-testid="companies-sug-error">{err}</div>}
      <List kind="seen" title="Seen by your scans, not tracked" rows={data.seen} onAct={(r, v) => void act(r, v)} busyId={busyId} hood="discover-new-companies.mjs" />
      <List
        kind="funded"
        title="Recently funded"
        rows={data.funded}
        note="Funding also wakes people saved for later at that company."
        onAct={(r, v) => void act(r, v)}
        busyId={busyId}
        hood="company-funded.mjs (structured public feeds, report only)"
      />
    </>
  );
}
