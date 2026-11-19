import { useState } from "react";
import type { CompanyList } from "@shared/types";
import { Link } from "../lib/router";
import { useApi } from "../lib/useApi";
import { Hood } from "../ui/Hood";
import { Panel } from "../ui/Panel";
import { ErrorList } from "./ErrorList";
import type { PanelProps } from "./panel";

/** A stored JSON list ('["a","b"]') as the text a person edits: "a, b". Anything unparseable shows as stored. */
export function listText(stored: string): string {
  try {
    const v: unknown = JSON.parse(stored || "[]");
    if (Array.isArray(v)) return v.map(String).join(", ");
  } catch {
    /* fall through */
  }
  return stored;
}
/** The text back to a JSON list of trimmed, non-empty strings. */
export function listStored(text: string): string {
  return JSON.stringify(text.split(",").map((s) => s.trim()).filter(Boolean));
}
/** Scan times are a plain comma list "07:00,13:00". */
export function timesStored(text: string): string {
  return text.split(",").map((s) => s.trim()).filter(Boolean).join(",");
}

/** A comma-list field: keeps what the person typed, writes the normalised value to the draft. */
function ListField({
  label, id, initial, onChange, testId,
}: {
  label: string; id: string; initial: string; onChange: (v: string) => void; testId: string;
}) {
  const [text, setText] = useState(initial);
  return (
    <label className="f" htmlFor={id}>
      {label}
      <input
        id={id}
        value={text}
        data-testid={testId}
        onChange={(e) => {
          setText(e.target.value);
          onChange(e.target.value);
        }}
      />
    </label>
  );
}

export function ScanPanel({ value, set, errors }: PanelProps) {
  const { data } = useApi<CompanyList>("/companies");
  const cos = data?.companies ?? null;
  const boards = cos ? new Set(cos.map((c) => c.provider).filter(Boolean)).size : 0;

  return (
    <Panel className="settings-panel" data-testid="settings-scan">
      <h2>Scan</h2>
      <ListField
        label="Scan times" id="scan-times" testId="scan-times"
        initial={value("scan.times").split(",").map((s) => s.trim()).filter(Boolean).join(", ")}
        onChange={(t) => set("scan.times", timesStored(t))}
      />
      <ListField
        label="Titles to include" id="scan-titles-include" testId="scan-titlesInclude"
        initial={listText(value("scan.titlesInclude"))}
        onChange={(t) => set("scan.titlesInclude", listStored(t))}
      />
      <div className="xs muted">Leave empty to use the titles from your lanes.</div>
      <ListField
        label="Titles to exclude" id="scan-titles-exclude" testId="scan-titlesExclude"
        initial={listText(value("scan.titlesExclude"))}
        onChange={(t) => set("scan.titlesExclude", listStored(t))}
      />
      <ListField
        label="Location" id="scan-locations" testId="scan-locations"
        initial={listText(value("scan.locations"))}
        onChange={(t) => set("scan.locations", listStored(t))}
      />
      <div className="form">
        <label className="f" htmlFor="scan-years">
          Your years of experience
          <input
            id="scan-years" type="number" min={0} max={40}
            value={value("scan.yearsOfExperience")}
            data-testid="scan-yearsOfExperience"
            onChange={(e) => set("scan.yearsOfExperience", e.target.value)}
          />
        </label>
        <label className="f" htmlFor="scan-above">
          Roles above your band
          <select
            id="scan-above"
            value={value("scan.aboveBand") || "label"}
            data-testid="scan-aboveBand"
            onChange={(e) => set("scan.aboveBand", e.target.value)}
          >
            <option value="label">Label them</option>
            <option value="hide">Hide them</option>
          </select>
        </label>
      </div>
      <label className="row small" style={{ gap: 8 }}>
        <input
          type="checkbox"
          checked={(value("scan.remoteRocketship") || "true") === "true"}
          data-testid="scan-remoteRocketship"
          onChange={(e) => set("scan.remoteRocketship", String(e.target.checked))}
        />
        Also run my saved Remote Rocketship search
      </label>
      <div className="xs muted">
        Uses the key and search saved by the remote-jobs-finder skill in ~/.config/remoterocketship.
      </div>
      <div className="xs muted" data-testid="scan-companies-line">
        {cos === null ? (
          "Counting tracked companies…"
        ) : (
          <>
            {cos.length} tracked {cos.length === 1 ? "company" : "companies"} · {boards} job{" "}
            {boards === 1 ? "board" : "boards"} · edit them in <Link to={{ name: "jobs", tab: "companies" }}>Jobs › Companies</Link>.
          </>
        )}
      </div>
      <ErrorList errors={errors} />
      <Hood text="portals.yml is rewritten from these settings before every scan" />
    </Panel>
  );
}
