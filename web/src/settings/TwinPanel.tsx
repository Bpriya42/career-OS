import type { Health } from "@shared/types";
import { useApi } from "../lib/useApi";
import { Hood } from "../ui/Hood";
import { Panel } from "../ui/Panel";
import { ErrorList } from "./ErrorList";
import type { PanelProps } from "./panel";

export function TwinPanel({ value, set, errors }: PanelProps) {
  const { data: health } = useApi<Health>("/health");
  return (
    <Panel className="settings-panel" data-testid="settings-twin">
      <h2>Twin and developer</h2>
      <label className="f">
        Twin folder
        <input value={value("twin.root")} data-testid="twin-root" onChange={(e) => set("twin.root", e.target.value)} />
      </label>
      <div className="xs muted">Every step reads your facts and rules from here. View and edit them in Memory.</div>
      {health && (
        <div className="xs mono" data-testid="twin-detail">{health.twin.detail}</div>
      )}
      <label className="row small" style={{ gap: 8 }}>
        <input
          type="checkbox"
          checked={value("twin.gitCommit") === "true"}
          data-testid="twin-git-commit"
          onChange={(e) => set("twin.gitCommit", String(e.target.checked))}
        />
        Commit app changes to Twin's git
      </label>
      <label className="row small" style={{ gap: 8 }}>
        <input
          type="checkbox"
          checked={value("ui.underTheHood") === "true"}
          data-testid="twin-hood"
          onChange={(e) => set("ui.underTheHood", String(e.target.checked))}
        />
        Show "Under the hood" labels (which code each part comes from)
      </label>
      <div className="xs muted">Developer setting, off by default.</div>
      <ErrorList errors={errors} />
      <Hood text="twin_paths.py resolves the folder; twin_write.py is the only writer" />
    </Panel>
  );
}
