import { useState } from "react";
import type { BulkCompaniesOut, CompanyIn, DiscoverBoardsResult } from "@shared/types";
import { apiSend } from "../../lib/api";
import { useToast } from "../../lib/toast";
import { Button } from "../../ui/Button";
import { Chip } from "../../ui/Chip";
import { Hood } from "../../ui/Hood";
import { Panel } from "../../ui/Panel";
import { Progress } from "../../ui/Progress";
import { useTask } from "./useTask";

/** One name per line; blanks dropped; repeats (ignoring case) dropped; at most 100 (TP §4.6). */
export function parseNames(text: string): string[] {
  const seen = new Set<string>();
  const out: string[] = [];
  for (const line of text.split(/\r?\n/)) {
    const n = line.trim();
    if (n && !seen.has(n.toLowerCase())) {
      seen.add(n.toLowerCase());
      out.push(n);
    }
  }
  return out.slice(0, 100);
}

export function AddCompaniesPanel({ onAdded, pollMs }: { onAdded: () => void; pollMs?: number }) {
  const toast = useToast();
  const [text, setText] = useState("");
  const [preview, setPreview] = useState<DiscoverBoardsResult | null>(null);
  const [urls, setUrls] = useState<Record<string, string>>({});
  const [adding, setAdding] = useState(false);
  const [addError, setAddError] = useState<string | null>(null);
  const task = useTask((t) => {
    setPreview(t.result as unknown as DiscoverBoardsResult);
    setUrls({});
  }, pollMs);

  const names = parseNames(text);
  const find = () => void task.start("/companies/discover", { names });
  const entries: CompanyIn[] = preview
    ? [
        ...preview.resolved.map((r) => ({
          name: r.name, careersUrl: r.careersUrl, apiUrl: r.apiUrl, provider: r.provider, tier: "B" as const,
        })),
        ...preview.unresolved
          .filter((u) => (urls[u.name] ?? "").trim() !== "")
          .map((u) => ({ name: u.name, careersUrl: urls[u.name].trim(), tier: "B" as const })),
      ]
    : [];

  const add = async () => {
    setAdding(true);
    setAddError(null);
    try {
      const out = await apiSend<BulkCompaniesOut>("POST", "/companies/bulk", { entries });
      const n = out.added.length;
      const skipped = out.skipped.length ? ` ${out.skipped.length} already tracked or skipped.` : "";
      toast(`${n} ${n === 1 ? "company" : "companies"} added. They are scanned from the next run.${skipped}`, "jobs");
      setPreview(null);
      setText("");
      onAdded();
    } catch (e) {
      setAddError(e instanceof Error ? e.message : String(e));
    } finally {
      setAdding(false);
    }
  };

  return (
    <Panel style={{ display: "flex", flexDirection: "column", gap: 10 }} data-testid="companies-add">
      <h2>Add companies</h2>
      {preview === null ? (
        <>
          <label className="f">
            Company names, one per line
            <textarea value={text} data-testid="companies-names" onChange={(e) => setText(e.target.value)} />
          </label>
          <div className="row">
            <Button
              variant="primary"
              busy={task.running}
              disabled={names.length === 0}
              data-testid="companies-find"
              onClick={find}
            >
              Find job boards
            </Button>
            <span className="xs muted">Preview first · $0.00</span>
          </div>
          {task.running && <Progress label="Finding job boards" />}
          {task.error && (
            <div className="error-box" role="alert" data-testid="companies-find-error">
              {task.error} <Button disabled={names.length === 0} onClick={find}>Retry</Button>
            </div>
          )}
        </>
      ) : (
        <>
          <div className="list" data-testid="companies-preview">
            {preview.resolved.map((r) => (
              <div className="item" key={r.name} data-testid={`companies-preview-${r.name}`}>
                <div className="grow">
                  <b>{r.name}</b>
                  <div className="small muted">
                    {r.provider} board found{r.openRoles != null ? ` · ${r.openRoles} open roles` : ""}
                  </div>
                </div>
                <Chip tone="ok">Ready</Chip>
              </div>
            ))}
            {preview.unresolved.map((u) => (
              <div className="item" key={u.name} data-testid={`companies-preview-${u.name}`}>
                <div className="grow">
                  <b>{u.name}</b>
                  <div className="small" style={{ color: "var(--warn)" }}>
                    No public job board found · add a careers URL instead
                  </div>
                  <label className="f co-preview-url">
                    <span className="xs">Careers URL for {u.name}</span>
                    <input
                      type="url"
                      value={urls[u.name] ?? ""}
                      placeholder="https://example.com/careers"
                      data-testid={`companies-url-${u.name}`}
                      onChange={(e) => setUrls((m) => ({ ...m, [u.name]: e.target.value }))}
                    />
                  </label>
                </div>
                <Chip tone="warn">Not found</Chip>
              </div>
            ))}
          </div>
          {addError && <div className="error-box" role="alert" data-testid="companies-add-error">{addError}</div>}
          <div className="row">
            <Button
              variant="primary"
              busy={adding}
              disabled={entries.length === 0}
              data-testid="companies-add-n"
              onClick={() => void add()}
            >
              Add {entries.length} to tracked companies
            </Button>
            <Button className="link" data-testid="companies-cancel" onClick={() => setPreview(null)}>
              Cancel
            </Button>
          </div>
        </>
      )}
      <Hood text="discover-ats.mjs (zero-token, preview by default)" />
    </Panel>
  );
}
