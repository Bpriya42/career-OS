import { JOBS_TABS, type JobsTab } from "@shared/routes";
import type { DiscoverOut, JobList } from "@shared/types";
import { Link } from "../lib/router";
import { useApi } from "../lib/useApi";
import { Button } from "../ui/Button";
import { Skeleton } from "../ui/Skeleton";
import { AppliedTab } from "./AppliedTab";
import { BoardTab } from "./BoardTab";
import { CompaniesTab } from "./CompaniesTab";
import { DiscoverTab } from "./DiscoverTab";
import { InProgressTab } from "./InProgressTab";
import "./jobs.css";

const LABEL: Record<JobsTab, string> = {
  discover: "Discover", "in-progress": "In progress", applied: "Applied", board: "Board view", companies: "Companies",
};

export function JobsPage({ tab }: { tab: JobsTab }) {
  const inProgress = useApi<JobList>("/jobs?view=in_progress");
  const applied = useApi<JobList>("/jobs?view=applied");
  const discover = useApi<DiscoverOut>("/discover?days=7");
  const reloadAll = () => {
    void inProgress.reload();
    void applied.reload();
  };
  const appliedRows = applied.data?.jobs.filter((j) => j.importStatus !== "unknown") ?? null;
  const counts: Partial<Record<JobsTab, number | null>> = {
    discover: discover.data ? discover.data.groups.worth.length + discover.data.groups.maybe.length : null,
    "in-progress": inProgress.data?.jobs.length ?? null,
    applied: appliedRows?.length ?? null,
  };

  const list = tab === "in-progress" ? inProgress : applied;
  let body;
  if (tab === "discover") body = <DiscoverTab onChanged={() => { void discover.reload(); reloadAll(); }} />;
  else if (tab === "companies") body = <CompaniesTab />;
  else if (tab === "board") body = <BoardTab onChanged={reloadAll} />;
  else if (list.data === null && list.error !== null)
    body = (
      <div className="error-box" role="alert">
        {list.error} <Button onClick={() => void list.reload()}>Retry</Button>
      </div>
    );
  else if (list.data === null) body = <Skeleton rows={3} />;
  else if (tab === "in-progress") body = <InProgressTab jobs={list.data.jobs} />;
  else body = <AppliedTab jobs={list.data.jobs} onChanged={reloadAll} />;

  return (
    <>
      <h1>Jobs</h1>
      <div className="subtabs jobs-subtabs" role="tablist" data-testid="jobs-subtabs">
        {JOBS_TABS.map((t) => (
          <Link key={t} to={{ name: "jobs", tab: t }} role="tab" aria-selected={t === tab} data-testid={`jobs-tab-${t}`}>
            {LABEL[t]}
            {counts[t] != null && <span className="mono xs" style={{ marginLeft: 6 }}>{counts[t]}</span>}
          </Link>
        ))}
      </div>
      {body}
    </>
  );
}
