// Provider and model per model group (plan §10.1a, D21; six groups since TP ADR-0023). The service validates
// and owns the values.
import { useEffect, useState } from "react";
import { callService } from "../messages";
import type { Provider, SettingsOut } from "../types";

const STEPS = ["screening", "research", "kit", "resume", "audit", "outreach"] as const;
type Step = (typeof STEPS)[number];
const PROVIDERS: [Provider, string][] = [
  ["anthropic", "Anthropic"],
  ["openai", "OpenAI"],
];
const EFFORTS = ["low", "medium", "high", "xhigh", "max"];

const CHEAP: Record<Provider, string> = { anthropic: "claude-haiku-5-5", openai: "gpt-6-luna" };
const STRONG: Record<Provider, string> = { anthropic: "claude-opus-5-5", openai: "gpt-6.1-sol" };
const LABELS: Record<Step, string> = {
  screening: "Screening (cheap)",
  research: "Research (cheap, web search)",
  kit: "Application kit (cheap)",
  resume: "Resume (strong)",
  audit: "Audit and scoring (strong)",
  outreach: "Outreach (cheap)",
};

/** Model picked when a group switches provider: cheap for most groups, strong for resume and audit (D5). */
export const SUGGESTED: Record<Step, Record<Provider, string>> = {
  screening: CHEAP,
  research: CHEAP,
  kit: CHEAP,
  resume: STRONG,
  audit: STRONG,
  outreach: CHEAP,
};

type Choice = Record<Step, { provider: Provider; model: string; effort: string }>;

export function pickModel(s: SettingsOut, step: Step, provider: Provider, current?: string): string {
  const priced = s.models[provider] ?? [];
  if (current && priced.includes(current)) return current;
  return priced.includes(SUGGESTED[step][provider]) ? SUGGESTED[step][provider] : (priced[0] ?? "");
}

const fromValues = (v: Record<string, string>): Choice =>
  Object.fromEntries(
    STEPS.map((step) => [
      step,
      { provider: v[`provider.${step}`] as Provider, model: v[`model.${step}`], effort: v[`effort.${step}`] },
    ]),
  ) as Choice;

export function Models() {
  const [settings, setSettings] = useState<SettingsOut | null>(null);
  const [choice, setChoice] = useState<Choice | null>(null);
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null);

  const load = async () => {
    const r = await callService<SettingsOut>({ path: "/settings" });
    if (!r.ok) return setMsg({ ok: false, text: r.error });
    setSettings(r.data);
    setChoice(fromValues(r.data.values));
  };
  useEffect(() => void load(), []);

  if (!settings || !choice) return msg ? <div className="notice error">{msg.text}</div> : null;

  const setProvider = (step: Step, provider: Provider) =>
    setChoice({ ...choice, [step]: { ...choice[step], provider, model: pickModel(settings, step, provider) } });
  const useEverywhere = (provider: Provider) =>
    setChoice(
      Object.fromEntries(
        STEPS.map((step) => [step, { ...choice[step], provider, model: pickModel(settings, step, provider) }]),
      ) as Choice,
    );

  const save = async () => {
    const body: Record<string, string> = {};
    for (const step of STEPS) {
      body[`provider.${step}`] = choice[step].provider;
      body[`model.${step}`] = choice[step].model;
      body[`effort.${step}`] = choice[step].effort;
    }
    const r = await callService<SettingsOut>({ path: "/settings", method: "PATCH", body });
    if (!r.ok) return setMsg({ ok: false, text: r.error });
    setSettings(r.data);
    setChoice(fromValues(r.data.values));
    setMsg({ ok: true, text: "Saved. New model calls use these settings; Retry failed jobs to re-run them." });
  };

  const missingKey = STEPS.filter((step) => !settings.keys[choice[step].provider]);

  return (
    <section className="models">
      <h2>Models</h2>
      <div className="row">
        {PROVIDERS.map(([p, label]) => (
          <button key={p} onClick={() => useEverywhere(p)}>
            Use {label} for everything
          </button>
        ))}
      </div>
      {STEPS.map((step) => (
        <fieldset key={step}>
          <legend>{LABELS[step]}</legend>
          <div className="grid3">
            <label>
              Provider
              <select
                aria-label={`${step} provider`}
                value={choice[step].provider}
                onChange={(e) => setProvider(step, e.target.value as Provider)}
              >
                {PROVIDERS.map(([p, label]) => (
                  <option key={p} value={p}>
                    {label}
                    {settings.keys[p] ? "" : " (no key in .env)"}
                  </option>
                ))}
              </select>
            </label>
            <label>
              Model
              <select
                aria-label={`${step} model`}
                value={choice[step].model}
                onChange={(e) => setChoice({ ...choice, [step]: { ...choice[step], model: e.target.value } })}
              >
                {settings.models[choice[step].provider].map((m) => (
                  <option key={m} value={m}>
                    {m}
                  </option>
                ))}
              </select>
            </label>
            <label>
              Effort
              <select
                aria-label={`${step} effort`}
                value={choice[step].effort}
                onChange={(e) => setChoice({ ...choice, [step]: { ...choice[step], effort: e.target.value } })}
              >
                {EFFORTS.map((x) => (
                  <option key={x} value={x}>
                    {x}
                  </option>
                ))}
              </select>
            </label>
          </div>
        </fieldset>
      ))}
      {missingKey.length > 0 && (
        <div className="notice error">
          No API key for the provider chosen for {missingKey.join(", ")}. Add it to <code>.env</code> and restart
          the service.
        </div>
      )}
      <p className="muted small">Only models with a price in rules/pricing.json are listed, so spend tracking stays exact.</p>
      {msg && <div className={`notice ${msg.ok ? "ok" : "error"}`}>{msg.text}</div>}
      <button className="primary" onClick={save}>
        Save models
      </button>
    </section>
  );
}
