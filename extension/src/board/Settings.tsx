// Settings page (plan §12.6, brief §7.8): status from /health, thresholds and the spend cap, models per step,
// and month-to-date spend by step and model. The service validates every value and owns the settings table;
// a change applies to the next run without a restart.
import { useEffect, useState } from "react";
import { callService } from "../messages";
import { Models } from "../options/Models";
import type { Health, SettingsOut, Spend } from "../types";

/** Editable keys on this form, with the label and hint the user sees. Models/effort live in <Models>. */
export const FIELDS: { key: string; label: string; hint: string; step?: string }[] = [
  { key: "fit.passCutoff", label: "Generate at capability ≥", hint: "Lower end of the range; below it the job goes to review." },
  { key: "fit.reviewBandFloor", label: "Review band starts at", hint: "Below this the job is removed as low score." },
  { key: "resume.sendThreshold", label: "Resume send threshold", hint: "Scorecard total a resume needs to reach To Apply." },
  { key: "verdict.freshPostingHours", label: "Fresh posting (hours)", hint: "Postings younger than this show in green." },
  {
    key: "spend.monthlyCapUsd",
    label: "Monthly spend cap ($)",
    hint: "At or above the cap, new model calls pause as “Spend cap reached”. 0 pauses everything.",
    step: "0.01",
  },
];

export const money = (x: number) => `$${x.toFixed(2)}`;

function Status() {
  const [h, setH] = useState<Health | null>(null);
  const [err, setErr] = useState<string | null>(null);
  useEffect(() => {
    callService<Health>({ path: "/health" }).then((r) => (r.ok ? setH(r.data) : setErr(r.error)));
  }, []);
  if (err) return <div className="notice error">{err}</div>;
  if (!h) return null;
  const rows: [string, string, boolean][] = [
    ["Profile", h.profile, h.profile === "ok"],
    ["LaTeX", h.latex, h.latex !== "not found"],
    ["Anthropic API key", h.apiKey ? "set" : "not set", h.apiKey],
    ["OpenAI API key", h.openaiKey ? "set" : "not set (only needed if a step uses OpenAI)", true],
    ["Rules", h.rules, h.rules === "ok"],
  ];
  return (
    <table className="history status-table" data-testid="health">
      <tbody>
        {rows.map(([k, v, ok]) => (
          <tr key={k}>
            <th>{k}</th>
            <td className={ok ? "" : "bad"}>{v}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

function Thresholds({ onSaved }: { onSaved: () => void }) {
  const [values, setValues] = useState<Record<string, string> | null>(null);
  const [saved, setSaved] = useState<Record<string, string>>({});
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null);

  useEffect(() => {
    callService<SettingsOut>({ path: "/settings" }).then((r) => {
      if (!r.ok) return setMsg({ ok: false, text: r.error });
      setValues(r.data.values);
      setSaved(r.data.values);
    });
  }, []);
  if (!values) return msg ? <div className="notice error">{msg.text}</div> : null;

  const save = async () => {
    const body = Object.fromEntries(FIELDS.filter((f) => values[f.key] !== saved[f.key]).map((f) => [f.key, values[f.key]]));
    if (Object.keys(body).length === 0) return setMsg({ ok: true, text: "Nothing changed." });
    const r = await callService<SettingsOut>({ path: "/settings", method: "PATCH", body });
    if (!r.ok) return setMsg({ ok: false, text: r.error });
    setValues(r.data.values);
    setSaved(r.data.values);
    const resumed = r.data.resumed ?? 0;
    setMsg({
      ok: true,
      text:
        "Saved. The next run uses these values." +
        (resumed ? ` ${resumed} job${resumed > 1 ? "s" : ""} paused by the cap resumed.` : ""),
    });
    onSaved();
  };

  return (
    <section>
      <h2>Thresholds and spend cap</h2>
      <div className="grid2">
        {FIELDS.map((f) => (
          <label key={f.key}>
            {f.label}
            <input
              aria-label={f.key}
              inputMode="decimal"
              type="number"
              step={f.step ?? "1"}
              value={values[f.key] ?? ""}
              onChange={(e) => setValues({ ...values, [f.key]: e.target.value })}
            />
            <span className="small">{f.hint}</span>
          </label>
        ))}
      </div>
      {msg && (
        <div className={`notice ${msg.ok ? "ok" : "error"}`} role="status">
          {msg.text}
        </div>
      )}
      <button className="primary" onClick={save}>
        Save thresholds
      </button>
    </section>
  );
}

export function SpendTable({ spend }: { spend: Spend | null }) {
  if (!spend) return null;
  const over = spend.monthUsd >= spend.capUsd;
  return (
    <section>
      <h2>Spend this month</h2>
      <p>
        <strong>{money(spend.monthUsd)}</strong> of {money(spend.capUsd)} cap · {spend.calls} model call
        {spend.calls === 1 ? "" : "s"}
        {over && <span className="chip status-spend_cap_reached"> cap reached — new runs paused</span>}
      </p>
      {spend.byStep.length === 0 ? (
        <p className="muted">No model calls yet this month.</p>
      ) : (
        <table className="history" data-testid="spend">
          <thead>
            <tr>
              <th>Step</th>
              <th>Model</th>
              <th>Calls</th>
              <th>Cost</th>
            </tr>
          </thead>
          <tbody>
            {spend.byStep.map((r) => (
              <tr key={`${r.step}/${r.provider}/${r.model}`}>
                <td>{r.step}</td>
                <td>{r.model}</td>
                <td>{r.calls}</td>
                <td>{money(r.usd)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      <p className="muted small">UTC calendar month, from the recorded token counts and rules/pricing.json.</p>
    </section>
  );
}

export function Settings({ spend, onChanged }: { spend: Spend | null; onChanged: () => void }) {
  return (
    <div className="settings page">
      <section>
        <h2>Status</h2>
        <Status />
      </section>
      <Thresholds onSaved={onChanged} />
      <Models />
      <SpendTable spend={spend} />
    </div>
  );
}
