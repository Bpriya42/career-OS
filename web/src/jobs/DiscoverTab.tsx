import { useEffect, useRef, useState } from "react";
import type { DiscoverOut, TaskOut } from "@shared/types";
import { apiSend } from "../lib/api";
import { useApi } from "../lib/useApi";
import { Button } from "../ui/Button";
import { Empty } from "../ui/Empty";
import { Skeleton } from "../ui/Skeleton";
import { AlertPanel } from "./discover/AlertPanel";
import { BoardHealthPanel } from "./discover/BoardHealthPanel";
import { EvaluateAllButton } from "./discover/EvaluateAllButton";
import { ResultGroup } from "./discover/ResultGroup";
import { clock, nextScanLabel, ScanStrip } from "./discover/ScanStrip";
import { POLL_MS, busyTaskId, errText, waitForTask } from "./discover/tasks";
import { WhyPanel } from "./discover/WhyPanel";
import "./discover/discover.css";

export const DISCOVER_PATH = "/discover?days=7";

export function DiscoverTab({ onChanged }: { onChanged?: () => void } = {}) {
  const [scanning, setScanning] = useState(false);
  const [scanError, setScanError] = useState<string | null>(null);
  const [rowError, setRowError] = useState<string | null>(null);
  const [alertOpen, setAlertOpen] = useState(false);
  const [version, setVersion] = useState(0);
  const running = useRef(false);
  const stop = useRef({ cancelled: false });
  const [poll, setPoll] = useState(false);
  const discover = useApi<DiscoverOut>(DISCOVER_PATH, { pollMs: poll ? POLL_MS : undefined });
  const data = discover.data;
  const reload = discover.reload;

  useEffect(() => {
    const s = stop.current;
    s.cancelled = false;
    return () => { s.cancelled = true; };
  }, []);
  useEffect(() => setPoll(scanning || (data?.scan.running ?? false)), [scanning, data?.scan.running]);

  const refresh = () => {
    setVersion((v) => v + 1);
    void reload();
    onChanged?.();
  };

  const scanNow = async () => {
    if (running.current) return;
    running.current = true;
    setScanning(true);
    setScanError(null);
    try {
      let id: number | null;
      try {
        id = (await apiSend<TaskOut>("POST", "/scans", { trigger: "manual" })).id;
      } catch (e) {
        id = busyTaskId(e);
        if (id === null) throw e;
      }
      const t = await waitForTask(id, stop.current);
      if (t && t.status !== "succeeded") setScanError(t.error ?? "The scan did not finish. Try again.");
      if (t) refresh();
    } catch (e) {
      setScanError(errText(e));
    } finally {
      running.current = false;
      if (!stop.current.cancelled) setScanning(false);
    }
  };

  if (data === null && discover.error !== null)
    return (
      <div className="error-box" role="alert" data-testid="discover-error">
        {discover.error} <Button onClick={() => void reload()}>Retry</Button>
      </div>
    );
  if (data === null) return <Skeleton rows={4} />;

  const { groups, scan, evaluateAll } = data;
  const total = groups.worth.length + groups.maybe.length + groups.skip.length;
  const next = nextScanLabel(scan);
  const finished = scan.lastRun?.finishedAt ? new Date(scan.lastRun.finishedAt) : null;
  const since = finished && !Number.isNaN(finished.getTime()) ? clock(finished) : null;
  const emptyText = since
    ? `No new postings since ${since}.${next ? ` ${next}.` : ""}`
    : `No scan has run yet. Click Scan now.${next ? ` ${next}.` : ""}`;

  return (
    <div className="disc" data-testid="discover-tab">
      <ScanStrip scan={scan} scanning={scanning} error={scanError} onScan={() => void scanNow()} />
      <div className="row disc-actions">
        <EvaluateAllButton
          ids={groups.worth.map((r) => r.id)}
          count={evaluateAll.count}
          estimateUsd={evaluateAll.estimateUsd}
          onDone={refresh}
        />
        <Button onClick={() => setAlertOpen(!alertOpen)} aria-expanded={alertOpen} data-testid="discover-alert-open">
          Paste a LinkedIn job alert
        </Button>
      </div>
      {alertOpen && <AlertPanel onClose={() => setAlertOpen(false)} onDone={refresh} />}
      {rowError && <div className="error-box" role="alert" data-testid="discover-row-error">{rowError}</div>}
      <div className="cols">
        <div className="main">
          {total === 0 && <Empty text={emptyText} />}
          <ResultGroup id="worth" label="Worth a look" note="title and location match" rows={groups.worth} open onChanged={refresh} onError={setRowError} />
          <ResultGroup id="maybe" label="Maybe" note="partial match, or location needs a move" rows={groups.maybe} open onChanged={refresh} onError={setRowError} />
          <ResultGroup id="skip" label="Skip" note="kept so you can overrule" rows={groups.skip} open={false} onChanged={refresh} onError={setRowError} />
        </div>
        <div className="side">
          <WhyPanel filteredCount={data.filteredCount} version={version} onChanged={refresh} />
          <BoardHealthPanel version={version} />
        </div>
      </div>
    </div>
  );
}
