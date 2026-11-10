import { useEffect, useRef, useState } from "react";
import type { BoardHealthOut, BoardHealthRow, BoardStatus } from "@shared/types";
import { apiSend } from "../../lib/api";
import { useApi } from "../../lib/useApi";
import { Button } from "../../ui/Button";
import { Chip, type ChipTone } from "../../ui/Chip";
import { Hood } from "../../ui/Hood";
import { POLL_MS, errText } from "./tasks";

export const STATUS_LABEL: Record<BoardStatus, string> = {
  not_responding: "Not responding", retrying: "Retrying…", working: "Working", moved: "Moved",
};
const TONE: Record<BoardStatus, ChipTone> = { not_responding: "warn", retrying: "neutral", working: "ok", moved: "warn" };
/** How long "Retrying…" stays up after a click even if the task ends first (the reload then tells the truth). */
const HOLD_MS = 3000;

export function BoardHealthPanel({ version }: { version: number }) {
  const [retrying, setRetrying] = useState<Set<number>>(new Set());
  const [all, setAll] = useState(false);
  const [editing, setEditing] = useState<number | null>(null);
  const [url, setUrl] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [anyRetrying, setAnyRetrying] = useState(false);
  const health = useApi<BoardHealthOut>("/boards/health", { pollMs: anyRetrying ? POLL_MS : undefined });
  const reload = health.reload;
  const timers = useRef<ReturnType<typeof setTimeout>[]>([]);
  useEffect(() => () => timers.current.forEach(clearTimeout), []);
  useEffect(() => {
    if (version > 0) void reload();
  }, [version, reload]);
  const data = health.data;
  useEffect(() => {
    setAnyRetrying(retrying.size > 0 || (data?.failing.some((b) => b.status === "retrying") ?? false));
  }, [data, retrying]);

  const hold = (ids: number[]) => {
    setRetrying((s) => new Set([...s, ...ids]));
    timers.current.push(
      setTimeout(() => {
        setRetrying((s) => {
          const n = new Set(s);
          ids.forEach((i) => n.delete(i));
          return n;
        });
        void reload();
      }, HOLD_MS),
    );
  };
  const retry = async (id: number) => {
    setError(null);
    try {
      await apiSend("POST", `/boards/${id}/retry`);
      hold([id]);
      await reload();
    } catch (e) {
      setError(errText(e));
    }
  };
  const retryAll = async () => {
    setError(null);
    setAll(true);
    try {
      await apiSend("POST", "/boards/retry-all");
      hold(data?.failing.map((b) => b.companyId) ?? []);
      await reload();
    } catch (e) {
      setError(errText(e));
    }
    setAll(false);
  };
  const relink = async (id: number) => {
    setError(null);
    try {
      await apiSend("PATCH", `/companies/${id}`, { careersUrl: url.trim() });
      await apiSend("POST", `/boards/${id}/retry`);
      setEditing(null);
      setUrl("");
      hold([id]);
      await reload();
    } catch (e) {
      setError(errText(e));
    }
  };

  const status = (b: BoardHealthRow): BoardStatus => (retrying.has(b.companyId) ? "retrying" : b.status);

  return (
    <section className="panel small disc-boards" data-testid="discover-boards">
      <div className="row between">
        <b>Board health</b>
        {data && data.failing.length > 0 && (
          <Button busy={all} onClick={() => void retryAll()} data-testid="discover-retry-all">Retry all</Button>
        )}
      </div>
      {health.error && data === null && (
        <div className="error-box" role="alert">
          {health.error} <Button onClick={() => void reload()}>Retry</Button>
        </div>
      )}
      {error && <div className="xs" role="alert" data-testid="discover-boards-error">{error}</div>}
      {data && data.failing.length === 0 && (
        <div className="muted xs" data-testid="discover-boards-ok">All {data.working} boards are working.</div>
      )}
      {data?.failing.map((b) => {
        const st = status(b);
        return (
          <div key={b.companyId} className="disc-board" data-testid={`discover-board-${b.companyId}`}>
            <div className="row between">
              <b>{b.name}</b>
              <Chip tone={TONE[st]} data-testid={`discover-board-status-${b.companyId}`}>{STATUS_LABEL[st]}</Chip>
            </div>
            <div className="xs muted">{b.reason}</div>
            {(st === "not_responding" || st === "moved") && (
              <div className="row">
                <Button onClick={() => void retry(b.companyId)} aria-label={`Retry ${b.name}`}>Retry</Button>
                {st === "moved" && editing !== b.companyId && (
                  <Button className="link" onClick={() => { setEditing(b.companyId); setUrl(""); }}>Update board link</Button>
                )}
              </div>
            )}
            {editing === b.companyId && (
              <div className="row">
                <input
                  type="url" aria-label={`New careers link for ${b.name}`} placeholder="https://…" value={url}
                  onChange={(e) => setUrl(e.target.value)} data-testid={`discover-board-url-${b.companyId}`}
                />
                <Button variant="primary" disabled={!url.trim()} onClick={() => void relink(b.companyId)}>Save and retry</Button>
                <Button className="link" onClick={() => setEditing(null)}>Cancel</Button>
              </div>
            )}
          </div>
        );
      })}
      <Hood text="portal health log · validate-portals · dead-board detection" />
    </section>
  );
}
