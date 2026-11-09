import { useEffect, useState } from "react";
import { Link } from "../lib/router";
import { Hood } from "../ui/Hood";
import { ErrorList } from "./ErrorList";
import type { PanelProps } from "./panel";
import "../shell/shell.css";

const RETENTION: { key: string; label: string }[] = [
  { key: "obs.payloadRetentionDays", label: "Keep model-call payloads (days)" },
  { key: "obs.logRetentionDays", label: "Keep log files (days)" },
  { key: "obs.eventsRetentionDays", label: "Keep background-task events (days)" },
  { key: "obs.logMaxMb", label: "Largest log file (MB)" },
  { key: "obs.maxDiskMb", label: "Most disk for logs and traces (MB)" },
];

export function DeveloperTogglePanel({ value, set, errors }: PanelProps) {
  const [open, setOpen] = useState(false);
  useEffect(() => {
    if (errors.length > 0) setOpen(true); // an error inside a closed panel would be invisible
  }, [errors]);
  return (
    <details
      className="panel dev-panel"
      open={open}
      data-testid="settings-developer"
      onToggle={(e) => setOpen(e.currentTarget.open)}
    >
      <summary>
        <b>Developer: runs and tuning</b>{" "}
        <span className="small muted">· off by default · everything stays on this computer</span>
      </summary>
      <div className="settings-panel" style={{ marginTop: 12 }}>
        <label className="row small" style={{ gap: 8 }}>
          <input
            type="checkbox"
            checked={value("dev.enabled") === "true"}
            data-testid="dev-enabled"
            onChange={(e) => set("dev.enabled", String(e.target.checked))}
          />
          Turn on the developer area
        </label>
        <div className="form">
          {RETENTION.map((r) => (
            <label className="f" key={r.key}>
              {r.label}
              <input
                type="number"
                value={value(r.key)}
                data-testid={`dev-${r.key}`}
                onChange={(e) => set(r.key, e.target.value)}
              />
            </label>
          ))}
        </div>
        <ErrorList errors={errors} />
        <div>
          <Link to={{ name: "settings-developer" }} data-testid="dev-link">Open runs and tuning</Link>
        </div>
        <Hood text="obs/ records every call, decision and feedback event in the background on every screen" />
      </div>
    </details>
  );
}
