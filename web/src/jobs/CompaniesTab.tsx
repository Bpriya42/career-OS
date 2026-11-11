import { useState } from "react";
import type { CompanyList, CompanyPatch, CompanyRow, CompanyTier, SuggestionsOut } from "@shared/types";
import { apiSend } from "../lib/api";
import { useApi } from "../lib/useApi";
import { Button } from "../ui/Button";
import { Empty } from "../ui/Empty";
import { Skeleton } from "../ui/Skeleton";
import { AddCompaniesPanel } from "./companies/AddCompaniesPanel";
import { CompanyTable } from "./companies/CompanyTable";
import { SuggestionsPanel } from "./companies/SuggestionsPanel";
import "./companies/companies.css";

export function CompaniesTab({ pollMs }: { pollMs?: number } = {}) {
  const companies = useApi<CompanyList>("/companies");
  const suggestions = useApi<SuggestionsOut>("/company-suggestions");
  const [tierError, setTierError] = useState<string | null>(null);

  const setTier = async (c: CompanyRow, tier: CompanyTier) => {
    setTierError(null);
    try {
      await apiSend<CompanyRow>("PATCH", `/companies/${c.id}`, { tier } satisfies CompanyPatch);
    } catch (e) {
      setTierError(e instanceof Error ? e.message : String(e));
    }
    await companies.reload();
  };
  const reloadBoth = () => {
    void companies.reload();
    void suggestions.reload();
  };

  let table;
  if (companies.data === null && companies.error !== null)
    table = (
      <div className="error-box" role="alert" data-testid="companies-error">
        {companies.error} <Button onClick={() => void companies.reload()}>Retry</Button>
      </div>
    );
  else if (companies.data === null) table = <Skeleton rows={4} />;
  else if (companies.data.companies.length === 0)
    table = <Empty text="No tracked companies yet. Add some by name above." />;
  else table = <CompanyTable companies={companies.data.companies} onTier={(c, t) => void setTier(c, t)} />;

  let side;
  if (suggestions.data !== null)
    side = <SuggestionsPanel data={suggestions.data} onChanged={reloadBoth} pollMs={pollMs} />;
  else if (suggestions.error !== null)
    side = (
      <div className="error-box" role="alert" data-testid="companies-sug-load-error">
        {suggestions.error} <Button onClick={() => void suggestions.reload()}>Retry</Button>
      </div>
    );
  else side = <Skeleton rows={2} />;

  return (
    <div className="co-cols" data-testid="companies-tab">
      <div className="co-main">
        <AddCompaniesPanel onAdded={reloadBoth} pollMs={pollMs} />
        {tierError && <div className="error-box" role="alert" data-testid="companies-tier-error">{tierError}</div>}
        {table}
      </div>
      <div className="co-side">{side}</div>
    </div>
  );
}
