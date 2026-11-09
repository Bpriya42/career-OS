import { useState } from "react";
import { money } from "@shared/format";
import type { Conflict, EstimateOut, ResumeEditOut } from "@shared/types";
import { ApiError, apiSend } from "../../lib/api";
import { useApi } from "../../lib/useApi";
import { Button } from "../../ui/Button";
import { errMessage, fetchArtifactText } from "./blob";

/** Raw LaTeX editor. Save → PUT /jobs/{id}/resume; the service compiles, re-checks truth and re-scores. */
export function ResumeEditor({ jobId, version, onSaved }: { jobId: number; version: number; onSaved: () => void }) {
  const [text, setText] = useState<string | null>(null);
  const [base, setBase] = useState(version);
  const [dirty, setDirty] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [conflict, setConflict] = useState<Conflict | null>(null);
  const [result, setResult] = useState<ResumeEditOut | null>(null);
  const est = useApi<EstimateOut>(text === null ? null : "/estimate?action=resume_edit");

  const load = async () => {
    setError(null);
    setConflict(null);
    try {
      setText(await fetchArtifactText(`/jobs/${jobId}/artifacts/tex`));
      setBase(version);
      setDirty(false);
    } catch (e) {
      setError(errMessage(e));
    }
  };

  const save = async (confirmPreamble: boolean) => {
    if (text === null) return;
    setBusy(true);
    setError(null);
    setConflict(null);
    try {
      const out = await apiSend<ResumeEditOut>("PUT", `/jobs/${jobId}/resume`, { tex: text, baseVersion: base, confirmPreamble });
      setResult(out);
      setBase(out.version);
      setDirty(false);
      onSaved();
    } catch (e) {
      if (e instanceof ApiError && e.status === 409) {
        const b = (e.body ?? {}) as Partial<Conflict>;
        setConflict({ detail: b.detail ?? e.message, needsConfirm: b.needsConfirm ?? null, warnings: b.warnings });
      } else setError(errMessage(e));
    } finally {
      setBusy(false);
    }
  };

  if (text === null) {
    return (
      <div className="job-editor" data-testid="job-editor">
        <Button data-testid="job-edit-open" onClick={() => void load()}>Edit LaTeX</Button>
        {error && <div className="error-box" role="alert" data-testid="job-editor-error">{error}</div>}
      </div>
    );
  }
  const preamble = conflict?.needsConfirm === "preamble";
  return (
    <div className="job-editor" data-testid="job-editor">
      <div className="row between">
        <h2>Edit resume</h2>
        <span className="muted small" data-testid="job-editor-base">based on version {base}</span>
      </div>
      <textarea
        className="job-tex"
        aria-label="Resume LaTeX source"
        data-testid="job-tex"
        spellCheck={false}
        rows={24}
        value={text}
        onChange={(e) => { setText(e.target.value); setDirty(true); }}
      />
      <div className="row">
        <Button variant="primary" busy={busy} disabled={!dirty} data-testid="job-save" onClick={() => void save(false)}>
          {busy ? "Recompiling and re-scoring…" : `Save · recompile and re-score${est.data ? ` · est. ${money(est.data.usd)}` : ""}`}
        </Button>
        <Button className="link" disabled={busy} onClick={() => { setText(null); setConflict(null); }}>Close editor</Button>
      </div>
      {error && <div className="error-box" role="alert" data-testid="job-editor-error">{error}</div>}
      {conflict && preamble && (
        <div className="job-note" data-testid="job-conflict-preamble">
          <p>{conflict.detail}</p>
          <Button variant="primary" busy={busy} onClick={() => void save(true)}>Keep my preamble and recompile</Button>
        </div>
      )}
      {conflict && !preamble && (
        <div className="error-box" role="alert" data-testid="job-conflict-stale">
          <span>{conflict.detail}</span>
          <Button onClick={() => void load()}>Load the latest version (discards this edit)</Button>
        </div>
      )}
      {result && result.warnings.length > 0 && (
        <div className="job-note" data-testid="job-edit-warnings">
          Static checks:
          <ul>{result.warnings.map((w) => <li key={w}>{w}</li>)}</ul>
        </div>
      )}
      {result && (
        <div className="job-note" data-testid="job-edit-result">
          Version {result.version}: {result.scorecard.total}/100, truthfulness {result.scorecard.truthfulness}
          {result.compile.pages != null && ` · ${result.compile.pages} page`}
          {result.compile.fill != null && `, ${Math.round(result.compile.fill * 100)}% fill`}
          {result.scorecard.banner && <div>{result.scorecard.banner}</div>}
          {result.failures.length > 0 && <ul>{result.failures.map((f) => <li key={f}>{f}</li>)}</ul>}
        </div>
      )}
    </div>
  );
}
