import { useMemo, useState } from "react";
import { Button } from "../ui/Button";
import { Skeleton } from "../ui/Skeleton";
import { ApiError, apiSend } from "../lib/api";
import { useSettings } from "../lib/settings";
import { useToast } from "../lib/toast";
import { DeveloperTogglePanel } from "./DeveloperTogglePanel";
import { ErrorList } from "./ErrorList";
import { ModelsPanel } from "./ModelsPanel";
import { panelOf, sentences, type PanelId, type PanelProps } from "./panel";
import { ScanPanel } from "./ScanPanel";
import { TargetsPanel } from "./TargetsPanel";
import { TierPanel } from "./TierPanel";
import { TwinPanel } from "./TwinPanel";
import "../shell/shell.css";

export function SettingsPage() {
  const { data, values, loading, error, reload } = useSettings();
  const toast = useToast();
  const [draft, setDraft] = useState<Record<string, string>>({});
  const [errors, setErrors] = useState<Partial<Record<PanelId, string[]>>>({});
  const [saving, setSaving] = useState(false);

  const value = (k: string) => draft[k] ?? values[k] ?? "";
  const set = (k: string, v: string) => setDraft((d) => ({ ...d, [k]: v }));
  const changed = useMemo(
    () => Object.fromEntries(Object.entries(draft).filter(([k, v]) => v !== values[k])),
    [draft, values],
  );

  const save = async () => {
    if (Object.keys(changed).length === 0) {
      toast("Nothing changed", "settings");
      return;
    }
    setSaving(true);
    setErrors({});
    try {
      await apiSend("PATCH", "/settings", changed);
      setDraft({});
      await reload();
      toast("Settings saved", "settings");
    } catch (e) {
      if (e instanceof ApiError && e.status === 422) {
        const by: Partial<Record<PanelId, string[]>> = {};
        for (const s of sentences(e.message)) (by[panelOf(s)] ??= []).push(s);
        setErrors(by);
      } else {
        setErrors({ page: [e instanceof Error ? e.message : String(e)] });
      }
    } finally {
      setSaving(false);
    }
  };

  const props = (id: PanelId): PanelProps => ({ value, set, errors: errors[id] ?? [], settings: data });

  return (
    <>
      <h1>Settings</h1>
      <div className="small muted">Saved on this computer.</div>
      {loading && data === null && <Skeleton rows={4} />}
      {error !== null && data === null && (
        <div className="error-box" role="alert">
          {error} <Button onClick={() => void reload()}>Retry</Button>
        </div>
      )}
      {data !== null && (
        <>
          <div className="settings-grid">
            <ModelsPanel {...props("models")} />
            <ScanPanel {...props("scan")} />
            <TargetsPanel {...props("targets")} />
            <TierPanel {...props("tier")} />
            <TwinPanel {...props("twin")} />
          </div>
          <DeveloperTogglePanel {...props("developer")} />
          <ErrorList errors={errors.page ?? []} />
          <div className="row">
            <Button variant="primary" busy={saving} onClick={() => void save()} data-testid="settings-save">
              Save settings
            </Button>
          </div>
        </>
      )}
    </>
  );
}
