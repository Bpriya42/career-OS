import { useState } from "react";
import type { AlertImportOut } from "@shared/types";
import { apiSend } from "../../lib/api";
import { useToast } from "../../lib/toast";
import { Button } from "../../ui/Button";
import { Hood } from "../../ui/Hood";
import { errText, plural } from "./tasks";

export function alertToast(out: AlertImportOut): string {
  if (out.added === 0 && out.already === 0) return out.message || "No jobs found in that email.";
  return `${plural(out.added, "job", "jobs")} added · ${out.already} already tracked`;
}

export function AlertPanel({ onClose, onDone }: { onClose: () => void; onDone: () => void }) {
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const toast = useToast();

  const submit = async () => {
    setBusy(true);
    setError(null);
    try {
      const out = await apiSend<AlertImportOut>("POST", "/discover/linkedin-alert", { text });
      toast(alertToast(out));
      onDone();
      onClose();
    } catch (e) {
      setError(errText(e));
      setBusy(false);
    }
  };

  return (
    <div className="panel disc-alert" data-testid="discover-alert">
      <h2>Paste a LinkedIn job alert</h2>
      <label className="f" htmlFor="disc-alert-text">
        The alert email, as you received it
        <textarea id="disc-alert-text" className="disc-alert-text" value={text} onChange={(e) => setText(e.target.value)} />
      </label>
      {error && <div className="error-box" role="alert" data-testid="discover-alert-error">{error}</div>}
      <div className="row">
        <Button variant="primary" busy={busy} disabled={!text.trim()} onClick={() => void submit()} data-testid="discover-alert-submit">
          Add jobs to Discover
        </Button>
        <Button className="link" onClick={onClose}>Cancel</Button>
        <span className="xs muted">No Google account needed · $0.00</span>
      </div>
      <Hood text="linkedin-import.mjs" />
    </div>
  );
}
