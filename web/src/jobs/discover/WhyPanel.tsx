import { useEffect, useState } from "react";
import type { FilteredOut } from "@shared/types";
import { apiSend } from "../../lib/api";
import { useApi } from "../../lib/useApi";
import { Button } from "../../ui/Button";
import { PostedChip } from "../../ui/PostedChip";
import { PostingLink } from "../../ui/PostingLink";
import { errText } from "./tasks";

/** "Why didn't I see…?": how many the filters removed, why, and the rows (restorable). */
export function WhyPanel({
  filteredCount, version, onChanged,
}: { filteredCount: number; version: number; onChanged: () => void }) {
  const filtered = useApi<FilteredOut>("/discover/filtered");
  const [open, setOpen] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<number | null>(null);
  const reload = filtered.reload;
  useEffect(() => {
    if (version > 0) void reload();
  }, [version, reload]);

  const restore = async (id: number) => {
    setBusyId(id);
    setError(null);
    try {
      await apiSend("POST", `/discover/${id}/restore`);
      onChanged();
      await reload();
    } catch (e) {
      setError(errText(e));
    }
    setBusyId(null);
  };

  const data = filtered.data;
  return (
    <section className="panel small disc-why" data-testid="discover-why">
      <b>Why didn't I see…?</b>
      <div className="muted" data-testid="discover-why-count">{filteredCount} filtered out this scan</div>
      {filtered.error && data === null && (
        <div className="error-box" role="alert">
          {filtered.error} <Button onClick={() => void reload()}>Retry</Button>
        </div>
      )}
      {data && data.reasons.length > 0 && (
        <div className="mono xs disc-reasons" data-testid="discover-why-reasons">
          {data.reasons.map((r) => (
            <span key={r.status} className="disc-reason">
              <span>{r.label}</span>
              <span>{r.count}</span>
            </span>
          ))}
        </div>
      )}
      {filteredCount > 0 && (
        <Button onClick={() => setOpen(!open)} aria-expanded={open} data-testid="discover-show-filtered">
          {open ? "Hide filtered" : "Show filtered"}
        </Button>
      )}
      {error && <div className="xs" role="alert">{error}</div>}
      {open && data && (
        <div className="list" data-testid="discover-filtered-list">
          {data.rows.length === 0 && <div className="muted xs">Nothing filtered.</div>}
          {data.rows.map((r) => (
            <div key={r.id} className="item disc-filtered" data-testid={`discover-filtered-${r.id}`}>
              <div className="grow">
                <b><PostingLink url={r.url}>{r.title}</PostingLink></b>
                <div className="xs muted">{[r.company, r.location].filter(Boolean).join(" · ")}</div>
                {r.groupReason && <div className="xs muted">{r.groupReason}</div>}
              </div>
              <PostedChip postedAt={r.postedAt} seenAt={r.firstSeen} fresh={r.fresh} data-testid={`discover-filtered-posted-${r.id}`} />
              <Button busy={busyId === r.id} onClick={() => void restore(r.id)} aria-label={`Restore ${r.title}`}>Restore</Button>
            </div>
          ))}
        </div>
      )}
    </section>
  );
}
