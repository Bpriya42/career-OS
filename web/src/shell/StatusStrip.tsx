// Status strip (TOD-4): agent state, month spend against the cap, and the "nothing sent" promise. Polls /status.
import { OFFLINE_MESSAGE } from "@shared/http";
import { money } from "@shared/format";
import type { AgentState, StatusOut } from "@shared/types";
import { useApi } from "../lib/useApi";

export const STATUS_POLL_MS = 5000;

export function agentText(a: StatusOut["agent"]): string {
  const text: Record<AgentState, string> = {
    idle: "Agent idle",
    scanning: "Scanning…",
    building: a.detail ?? "Building resume…",
    screening: "Screening…",
    working: "Working…",
  };
  return text[a.state];
}

export function StatusStrip() {
  const { data, error } = useApi<StatusOut>("/status", { pollMs: STATUS_POLL_MS });

  if (error !== null && (data === null || error === OFFLINE_MESSAGE)) {
    return (
      <div className="status" data-testid="shell-status" data-state="offline">
        <span className="chip c-warn" role="status">{error === OFFLINE_MESSAGE ? OFFLINE_MESSAGE : error}</span>
      </div>
    );
  }
  if (data === null) {
    return (
      <div className="status" data-testid="shell-status" data-state="loading" aria-busy="true">
        <span>Checking the service…</span>
      </div>
    );
  }
  const { monthUsd, capUsd } = data.spend;
  const capped = monthUsd >= capUsd;
  return (
    <div className="status" data-testid="shell-status" data-state={data.agent.state}>
      <span data-testid="status-agent">
        <span className="dot" aria-hidden="true" />
        {agentText(data.agent)}
      </span>
      <span className={capped ? "mono chip c-warn" : "mono"} data-testid="status-spend">
        AI spend {money(monthUsd)} / ${capUsd} this month
      </span>
      <span data-testid="status-nothing-sent">Nothing sent · nothing submitted</span>
    </div>
  );
}
