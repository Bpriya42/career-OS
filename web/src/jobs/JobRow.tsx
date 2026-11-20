import type { ReactNode } from "react";
import type { JobStep } from "@shared/routes";
import type { JobSummary, ProcessingStatus } from "@shared/types";
import { Link } from "../lib/router";
import { Chip, type ChipTone } from "../ui/Chip";
import { PostedChip } from "../ui/PostedChip";
import { PostingLink } from "../ui/PostingLink";

export const STATUS_LABEL: Partial<Record<ProcessingStatus, string>> = {
  awaiting_screening: "Waiting to screen",
  screening: "Screening",
  screening_failed: "Screening failed",
  needs_review: "Needs review",
  awaiting_generation: "Waiting to build",
  generating: "Building resume",
  generation_failed: "Build failed",
  needs_attention: "Needs attention",
  spend_cap_reached: "Paused: spend cap",
};
const BAD: ProcessingStatus[] = ["screening_failed", "generation_failed", "spend_cap_reached"];

export function JobRow({
  job, chip, tone, openStep, extra,
}: { job: JobSummary; chip?: string; tone?: ChipTone; openStep: JobStep; extra?: ReactNode }) {
  const status = STATUS_LABEL[job.processingStatus];
  return (
    <div className="item" data-testid={`job-row-${job.id}`}>
      <div className="grow">
        <b><PostingLink url={job.url}>{job.title}</PostingLink></b>
        <div className="small muted">{[job.company, job.location].filter(Boolean).join(" · ")}</div>
      </div>
      <PostedChip postedAt={job.postedAt} seenAt={job.capturedAt} data-testid={`job-posted-${job.id}`} />
      {chip && <Chip tone={tone}>{chip}</Chip>}
      {status && <Chip tone={BAD.includes(job.processingStatus) ? "bad" : "warn"}>{status}</Chip>}
      {extra}
      <Link className="btn" to={{ name: "job", id: job.id, step: openStep }} aria-label={`Open ${job.title}`}>
        Open
      </Link>
    </div>
  );
}
