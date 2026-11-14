import { useState } from "react";
import type { JobDetail, Provenance } from "@shared/types";
import { Link } from "../../lib/router";
import { useApi } from "../../lib/useApi";
import { Button } from "../../ui/Button";
import { Empty } from "../../ui/Empty";
import { Panel } from "../../ui/Panel";
import { Progress } from "../../ui/Progress";
import { Skeleton } from "../../ui/Skeleton";
import { errMessage, fetchArtifact, saveBlob } from "./blob";
import { KitView } from "./KitView";
import { isBuilding, latestVersion, runJobAction } from "./logic";
import { RegenerateDialog } from "./RegenerateDialog";
import { ResumeEditor } from "./ResumeEditor";
import { ScorePanel } from "./ScorePanel";
import { TruthView } from "./TruthView";

const STEP_TEXT: Record<string, string> = {
  research: "Researching the company", kit: "Writing the application kit", resume: "Writing the resume",
  audit: "Checking every line against your Master Resume", score: "Scoring the resume", compile: "Compiling the PDF",
};

function BuildPanel({ detail }: { detail: JobDetail }) {
  const run = detail.runs[0];
  const step = run?.step ? (STEP_TEXT[run.step] ?? run.step.replaceAll("_", " ")) : "Waiting to start";
  return (
    <Panel data-testid="job-build">
      <b>Building the tailored resume</b>
      <p className="small muted" data-testid="job-build-step">
        {detail.job.processingStatus === "awaiting_generation" ? "Waiting for the agent to pick this up." : `${step}…`}
      </p>
      <Progress label="Resume build progress" />
    </Panel>
  );
}

function Failure({ detail, onChanged }: { detail: JobDetail; onChanged: () => void }) {
  const { job } = detail;
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const retry = async () => {
    setBusy(true);
    const err = await runJobAction(job.id, "retry");
    setBusy(false);
    if (err) setError(err);
    else onChanged();
  };
  const title: Record<string, string> = {
    generation_failed: "The resume could not be built",
    needs_attention: "This resume needs your attention",
    spend_cap_reached: "Paused: the monthly spend cap was reached",
  };
  const last = detail.runs.find((r) => r.error)?.error;
  return (
    <Panel attn data-testid="job-failure">
      <b>{title[job.processingStatus]}</b>
      <p className="small" data-testid="job-failure-detail">{job.statusDetail ?? last ?? "No further detail was recorded."}</p>
      {job.processingStatus === "spend_cap_reached" && (
        <p className="small">
          Raise the cap or wait for next month in <Link to={{ name: "settings" }}>Settings</Link>, then retry.
        </p>
      )}
      <div className="row">
        <Button variant="primary" busy={busy} data-testid="job-retry" onClick={() => void retry()}>Retry</Button>
      </div>
      {error && <div className="error-box" role="alert">{error}</div>}
    </Panel>
  );
}

export function PrepareStep({ detail, onChanged }: { detail: JobDetail; onChanged: () => void }) {
  const { job } = detail;
  const texVersion = latestVersion(detail, "tex");
  const hasResume = texVersion !== null;
  const prov = useApi<Provenance>(hasResume ? `/jobs/${job.id}/resume/provenance` : null);
  const [downloading, setDownloading] = useState(false);
  const [kitOpened, setKitOpened] = useState(false);
  const [dlError, setDlError] = useState<string | null>(null);
  const building = isBuilding(job.processingStatus);
  const failed = ["generation_failed", "needs_attention", "spend_cap_reached"].includes(job.processingStatus);

  const changed = () => {
    onChanged();
    void prov.reload();
  };

  const download = async () => {
    setDownloading(true);
    setDlError(null);
    try {
      const { blob, filename } = await fetchArtifact(`/jobs/${job.id}/artifacts/pdf`);
      saveBlob(blob, filename ?? `${job.stem ?? "resume"}_Resume.pdf`);
    } catch (e) {
      setDlError(errMessage(e));
      void prov.reload(); // the block may have appeared since the page loaded
    } finally {
      setDownloading(false);
    }
  };

  return (
    <div className="job-prepare" data-testid="job-prepare">
      {building && <BuildPanel detail={detail} />}
      {failed && <Failure detail={detail} onChanged={onChanged} />}
      {!hasResume && !building && !failed && (
        <Empty
          text={
            job.processingStatus === "ready"
              ? "No resume file was found for this job."
              : "No resume yet. It is built after you decide to generate one."
          }
          action={<Link className="btn" to={{ name: "job", id: job.id, step: "decide" }}>Back to Decide</Link>}
        />
      )}
      {hasResume && (
        <div className="cols">
          <div className="main">
            <TruthView job={job} onChanged={changed} />
            {!building && (
              <Panel>
                <ResumeEditor key={job.id} jobId={job.id} version={texVersion} onSaved={changed} />
              </Panel>
            )}
            <details className="job-kit-panel" data-testid="job-kit-panel" onToggle={(e) => e.currentTarget.open && setKitOpened(true)}>
              <summary data-testid="job-kit-toggle">Application kit · your notes for this role, not part of the resume</summary>
              {kitOpened && <KitView jobId={job.id} version={latestVersion(detail, "kit")} />}
            </details>
          </div>
          <div className="side">
            {prov.data ? (
              <ScorePanel provenance={prov.data} onDownload={() => void download()} downloading={downloading} error={dlError}>
                {!building && job.stem && ["queue", "to_apply"].includes(job.column) && (
                  <RegenerateDialog jobId={job.id} onQueued={changed} />
                )}
              </ScorePanel>
            ) : prov.error ? (
              <div className="error-box" role="alert">
                <span>{prov.error}</span>
                <Button onClick={() => void prov.reload()}>Retry</Button>
              </div>
            ) : (
              <Skeleton rows={2} />
            )}
          </div>
        </div>
      )}
    </div>
  );
}
