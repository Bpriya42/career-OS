import type { CompanyRow, CompanyTier } from "@shared/types";
import { Chip } from "../../ui/Chip";
import { Hood } from "../../ui/Hood";
import { Panel } from "../../ui/Panel";

const TIERS: CompanyTier[] = ["A", "B", "C"];

/** The health chip for a company's board; "Found on next scan" when no board is known yet. */
export function boardLabel(c: CompanyRow): { text: string; tone: "ok" | "bad" | "neutral" } {
  if (!c.provider) return { text: "Found on next scan", tone: "neutral" };
  if (c.health === "failing") return { text: "not responding", tone: "bad" };
  if (c.health === "ok") return { text: "ok", tone: "ok" };
  return { text: "not checked yet", tone: "neutral" };
}

export function CompanyTable({
  companies,
  onTier,
}: {
  companies: CompanyRow[];
  onTier: (company: CompanyRow, tier: CompanyTier) => void;
}) {
  return (
    <Panel data-testid="companies-table-panel">
      <div className="tbl">
        <table className="co-table" data-testid="companies-table">
          <thead>
            <tr>
              <th>Company</th>
              <th>Tier</th>
              <th>Open roles</th>
              <th>People you know</th>
              <th>Board</th>
            </tr>
          </thead>
          <tbody>
            {companies.map((c) => {
              const b = boardLabel(c);
              return (
                <tr key={c.id} data-testid={`companies-row-${c.id}`}>
                  <td><b>{c.name}</b></td>
                  <td>
                    <select
                      aria-label={`Tier for ${c.name}`}
                      value={c.tier}
                      data-testid={`companies-tier-${c.id}`}
                      onChange={(e) => onTier(c, e.target.value as CompanyTier)}
                    >
                      {TIERS.map((t) => <option key={t} value={t}>{t}</option>)}
                    </select>
                  </td>
                  <td className="mono">{c.openRoles}</td>
                  <td className="small">{c.peopleCount}</td>
                  <td className="small">
                    {c.provider && <span>{c.provider} </span>}
                    <Chip tone={b.tone} title={c.healthReason ?? undefined}>{b.text}</Chip>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <Hood text="portals.yml is generated from this table by the bridge" />
    </Panel>
  );
}
