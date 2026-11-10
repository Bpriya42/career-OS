import { useState } from "react";
import type { RegenerateBody, ResumeSection } from "@shared/types";
import { ApiError, apiSend } from "../../lib/api";
import { Button } from "../../ui/Button";
import { InlineConfirm } from "../../ui/InlineConfirm";

const SECTIONS: ResumeSection[] = ["EXPERIENCE", "PROJECTS", "SKILLS", "EDUCATION", "PUBLICATION"];

/** Regenerate the whole resume or one section. A manual edit is replaced only after an explicit confirmation. */
export function RegenerateDialog({ jobId, onQueued }: { jobId: number; onQueued: () => void }) {
  const [open, setOpen] = useState(false);
  const [scope, setScope] = useState<"all" | "section">("all");
  const [section, setSection] = useState<ResumeSection>("EXPERIENCE");
  const [pending, setPending] = useState<{ body: RegenerateBody; detail: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const send = async (body: RegenerateBody) => {
    setBusy(true);
    setError(null);
    try {
      await apiSend("POST", `/jobs/${jobId}/regenerate`, body);
      setPending(null);
      setOpen(false);
      onQueued();
    } catch (e) {
      const needs = e instanceof ApiError && (e.body as { needsConfirm?: unknown } | null)?.needsConfirm === true;
      if (needs && !body.confirmOverwrite) setPending({ body, detail: (e as ApiError).message });
      else setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  };

  if (!open) {
    return <Button data-testid="job-regenerate" onClick={() => setOpen(true)}>Regenerate</Button>;
  }
  const body: RegenerateBody = scope === "all" ? { scope: "all" } : { scope: "section", section };
  return (
    <div className="job-regen" data-testid="job-regen-dialog">
      <b>Regenerate</b>
      <label className="f">
        What to regenerate
        <select value={scope} data-testid="job-regen-scope" onChange={(e) => setScope(e.target.value as "all" | "section")}>
          <option value="all">Whole resume</option>
          <option value="section">One section</option>
        </select>
      </label>
      {scope === "section" && (
        <label className="f">
          Section
          <select value={section} data-testid="job-regen-section" onChange={(e) => setSection(e.target.value as ResumeSection)}>
            {SECTIONS.map((s) => <option key={s} value={s}>{s[0] + s.slice(1).toLowerCase()}</option>)}
          </select>
        </label>
      )}
      {pending ? (
        <InlineConfirm
          message={pending.detail}
          confirmLabel="Replace my edit"
          cancelLabel="Keep my edit"
          busy={busy}
          onConfirm={() => void send({ ...pending.body, confirmOverwrite: true })}
          onCancel={() => setPending(null)}
        />
      ) : (
        <div className="row">
          <Button variant="primary" busy={busy} data-testid="job-regen-go" onClick={() => void send({ ...body, confirmOverwrite: false })}>
            Regenerate
          </Button>
          <Button className="link" disabled={busy} onClick={() => setOpen(false)}>Cancel</Button>
        </div>
      )}
      {error && <div className="error-box" role="alert" data-testid="job-regen-error">{error}</div>}
    </div>
  );
}
