import { money } from "@shared/format";
import type { Spend } from "@shared/types";
import { useApi } from "../lib/useApi";
import { Panel } from "../ui/Panel";
import { Hood } from "../ui/Hood";
import { ErrorList } from "./ErrorList";
import type { PanelProps } from "./panel";

export const GROUP_ROWS = [
  { group: "screening", label: "Screening" },
  { group: "research", label: "Company research" },
  { group: "kit", label: "Application kit" },
  { group: "resume", label: "Resume writing" },
  { group: "audit", label: "Truth audit" },
  { group: "outreach", label: "Outreach and answers" },
] as const;

export const EFFORTS = ["low", "medium", "high", "xhigh", "max"] as const;

export function ModelsPanel({ value, set, errors, settings }: PanelProps) {
  const { data: spend } = useApi<Spend>("/spend");
  const models: Record<string, string[]> = settings?.models ?? {};
  const providers = Object.keys(models);

  const setProvider = (group: string, provider: string) => {
    set(`provider.${group}`, provider);
    const list = models[provider] ?? [];
    if (!list.includes(value(`model.${group}`))) set(`model.${group}`, list[0] ?? "");
  };

  return (
    <Panel className="settings-panel" data-testid="settings-models">
      <h2>Models and spend</h2>
      {GROUP_ROWS.map(({ group, label }) => {
        const provider = value(`provider.${group}`);
        return (
          <div className="model-row" key={group} data-testid={`models-row-${group}`}>
            <b className="small">{label}</b>
            <label className="f">
              Provider
              <select
                aria-label={`${label} provider`}
                value={provider}
                data-testid={`models-provider-${group}`}
                onChange={(e) => setProvider(group, e.target.value)}
              >
                {providers.map((p) => <option key={p} value={p}>{p}</option>)}
              </select>
            </label>
            <label className="f">
              Model
              <select
                aria-label={`${label} model`}
                value={value(`model.${group}`)}
                data-testid={`models-model-${group}`}
                onChange={(e) => set(`model.${group}`, e.target.value)}
              >
                {(models[provider] ?? []).map((m) => <option key={m} value={m}>{m}</option>)}
              </select>
            </label>
            <label className="f">
              Effort
              <select
                aria-label={`${label} effort`}
                value={value(`effort.${group}`)}
                data-testid={`models-effort-${group}`}
                onChange={(e) => set(`effort.${group}`, e.target.value)}
              >
                {EFFORTS.map((x) => <option key={x} value={x}>{x}</option>)}
              </select>
            </label>
          </div>
        );
      })}
      <label className="f">
        Monthly AI spend cap (USD)
        <input
          type="number"
          min={0}
          step="any"
          value={value("spend.monthlyCapUsd")}
          data-testid="models-cap"
          onChange={(e) => set("spend.monthlyCapUsd", e.target.value)}
        />
      </label>
      <div className="xs muted">Generation stops, and says so, when the cap is reached.</div>
      {spend && (
        <div className="xs mono" data-testid="models-month-spend">
          This month so far: {money(spend.monthUsd)} · {spend.calls} {spend.calls === 1 ? "call" : "calls"}
        </div>
      )}
      <ErrorList errors={errors} />
      <Hood text="llm/client.py picks the provider and model per group from these settings; every call is traced" />
    </Panel>
  );
}
