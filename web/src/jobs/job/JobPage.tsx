import { useEffect, useState } from "react";
import { href, type JobStep } from "@shared/routes";
import type { JobDetail } from "@shared/types";
import { Link, navigate } from "../../lib/router";
import { useApi } from "../../lib/useApi";
import { Button } from "../../ui/Button";
import { PostingLink } from "../../ui/PostingLink";
import { Skeleton } from "../../ui/Skeleton";
import { ApplyStep } from "./ApplyStep";
import { DecideStep } from "./DecideStep";
import { FollowupStep } from "./FollowupStep";
import { backTab, isBusy, postedAge } from "./logic";
import { PrepareStep } from "./PrepareStep";
import { ReachStep } from "./ReachStep";
import { Stepper } from "./Stepper";
import "./job.css";

/** `/app/jobs/<id>` (no step in the path) opens the job's next step. */
const BARE = /^\/app\/jobs\/\d+\/?$/;

export function JobPage({ id, step }: { id: number; step: JobStep }) {
  const [poll, setPoll] = useState<number | undefined>(undefined);
  const { data: detail, error, loading, reload } = useApi<JobDetail>(`/jobs/${id}`, { pollMs: poll });
  const job = detail?.job;
  // Poll every 3 s while the service is working on this job.
  const status = job?.processingStatus;
  useEffect(() => setPoll(status && isBusy(status) ? 3000 : undefined), [status]);

  useEffect(() => {
    if (!job || !BARE.test(window.location.pathname)) return;
    window.history.replaceState(null, "", href({ name: "job", id, step: job.nextStep }));
    window.dispatchEvent(new PopStateEvent("popstate"));
  }, [job, id]);

  if (!detail || !job) {
    if (error) {
      return (
        <div className="error-box" role="alert" data-testid="job-error">
          <span>{error}</span>
          <Button onClick={() => void reload()}>Retry</Button>
        </div>
      );
    }
    return loading ? <Skeleton rows={4} /> : null;
  }

  return (
    <div className="job-page" data-testid="job-page">
      <div>
        <Link to={{ name: "jobs", tab: backTab(job) }} className="job-back" data-testid="job-back">‹ Jobs</Link>
      </div>
      <header className="job-head">
        <h1 data-testid="job-title"><PostingLink url={job.url}>{job.title}</PostingLink></h1>
        <div className="muted small" data-testid="job-meta">
          {[job.company, job.location, postedAge(job), job.source].filter(Boolean).join(" · ")}
        </div>
      </header>
      <Stepper steps={job.steps} onPick={(s) => navigate({ name: "job", id, step: s })} />
      {error && <div className="error-box" role="alert">{error}</div>}
      {step === "decide" && <DecideStep detail={detail} onChanged={() => void reload()} />}
      {step === "prepare" && <PrepareStep detail={detail} onChanged={() => void reload()} />}
      {step === "reach" && <ReachStep />}
      {step === "apply" && <ApplyStep />}
      {step === "followup" && <FollowupStep />}
    </div>
  );
}
