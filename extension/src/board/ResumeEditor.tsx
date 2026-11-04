// Resume editor (plan §12.6, D8): the LaTeX source in a plain monospace <textarea>, "Recompile & re-score"
// → PUT /jobs/{id}/resume. The service compiles, re-checks truthfulness and re-scores; this shows the result.
import { useState } from "react";
import { apiBlob } from "../api";
import { callService, errorText } from "../messages";
import type { Conflict, ResumeEditOut } from "../types";

interface Props {
  jobId: number;
  version: number; // current tex version: the edit's baseVersion
  onSaved: () => void;
}

export function ResumeEditor({ jobId, version, onSaved }: Props) {
  const [text, setText] = useState<string | null>(null);
  const [base, setBase] = useState(version);
  const [dirty, setDirty] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [conflict, setConflict] = useState<Conflict | null>(null);
  const [result, setResult] = useState<ResumeEditOut | null>(null);

  const load = async () => {
    setError(null);
    setConflict(null);
    try {
      const tex = await (await apiBlob(`/jobs/${jobId}/artifacts/tex`)).text();
      setText(tex);
      setBase(version);
      setDirty(false);
    } catch (e) {
      setError(errorText(e));
    }
  };

  const save = async (confirmPreamble = false) => {
    if (text == null) return;
    setBusy(true);
    setError(null);
    setConflict(null);
    const r = await callService<ResumeEditOut | Conflict>({
      path: `/jobs/${jobId}/resume`,
      method: "PUT",
      body: { tex: text, baseVersion: base, confirmPreamble },
    });
    setBusy(false);
    if (!r.ok) return setError(r.error);
    if ("version" in r.data) {
      setResult(r.data);
      setBase(r.data.version);
      setDirty(false);
      onSaved();
    } else setConflict(r.data); // 409: stale version, or the preamble needs a confirmation
  };

  if (text == null)
    return (
      <div className="editor">
        <button onClick={load}>Edit LaTeX</button>
        {error && <div className="notice error">{error}</div>}
      </div>
    );

  const preamble = conflict?.needsConfirm === "preamble";
  return (
    <div className="editor">
      <h3>
        Edit LaTeX <span className="muted small">based on version {base}</span>
      </h3>
      <textarea
        className="tex-editor"
        spellCheck={false}
        rows={24}
        value={text}
        onChange={(e) => {
          setText(e.target.value);
          setDirty(true);
        }}
      />
      <div className="row">
        <button className="primary" disabled={busy || !dirty} onClick={() => save(false)}>
          {busy ? "Recompiling and re-scoring…" : "Recompile & re-score"}
        </button>
        <button disabled={busy} onClick={() => setText(null)}>
          Close editor
        </button>
      </div>
      {error && <div className="notice error">{error}</div>}
      {conflict && preamble && (
        <div className="notice warn confirm-preamble">
          <p>{conflict.detail}</p>
          <button className="primary" disabled={busy} onClick={() => save(true)}>
            Keep my preamble and recompile
          </button>
        </div>
      )}
      {conflict && !preamble && (
        <div className="notice error stale">
          <p>{conflict.detail}</p>
          <button onClick={load}>Load the latest version (discards this edit)</button>
        </div>
      )}
      {(result?.warnings.length ?? 0) > 0 && (
        <div className="notice warn">
          Static checks:
          <ul>
            {result!.warnings.map((w) => (
              <li key={w}>{w}</li>
            ))}
          </ul>
        </div>
      )}
      {result && (
        <div className={`notice ${result.scorecard.banner ? "error" : "ok"} edit-result`}>
          Version {result.version}: {result.scorecard.total}/100, truthfulness {result.scorecard.truthfulness}
          {result.compile.pages != null && ` · ${result.compile.pages} page`}
          {result.compile.fill != null && `, ${Math.round(result.compile.fill * 100)}% fill`}
          {result.scorecard.banner && <div>{result.scorecard.banner}</div>}
          {result.failures.length > 0 && (
            <ul>
              {result.failures.map((f) => (
                <li key={f}>{f}</li>
              ))}
            </ul>
          )}
        </div>
      )}
    </div>
  );
}
