// Capture flow (plan §12.5): extract from the page, let the user fix gaps, save to Queue.
import { useEffect, useState } from "react";
import { viaBackground } from "../messages";
import type { JobDraft, JobSummary, Meta, WorkMode } from "../types";
import {
  duplicateMessage,
  fromLocalInput,
  manualDraft,
  missingFields,
  saveDraft,
  toLocalInput,
  type SaveResult,
} from "./logic";

const STORE_KEY = "popupDraft"; // chrome.storage.session: survives a closed popup, not a browser restart

// The board lives in the web UI (ADR-0017); the popup only opens it in a new tab on the configured port.
async function openTwin(path = "today") {
  const { port = 4317 } = await chrome.storage.local.get(["port"]);
  await chrome.tabs.create({ url: `http://127.0.0.1:${Number(port) || 4317}/app/${path}` });
}

async function extractFromTab(tab: chrome.tabs.Tab): Promise<JobDraft | null> {
  if (!tab.id || !/^https?:/.test(tab.url ?? "")) return null;
  const ask = () => chrome.tabs.sendMessage<{ type: "extract" }, JobDraft>(tab.id!, { type: "extract" });
  try {
    return await ask();
  } catch {
    // No content script on this site (Workday, career pages): inject it once, on this click only.
    try {
      await chrome.scripting.executeScript({ target: { tabId: tab.id }, files: ["content.js"] });
      return await ask();
    } catch {
      return null;
    }
  }
}

export function Popup() {
  const [draft, setDraft] = useState<JobDraft | null>(null);
  const [pageUrl, setPageUrl] = useState("");
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<SaveResult | null>(null);
  const [labels, setLabels] = useState<Meta["labels"] | undefined>();

  useEffect(() => {
    (async () => {
      const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
      const url = tab?.url ?? "";
      setPageUrl(url);
      const stored = (await chrome.storage.session.get(STORE_KEY))[STORE_KEY] as
        | { forUrl: string; draft: JobDraft }
        | undefined;
      if (stored && stored.forUrl === url) return setDraft(stored.draft); // keep what was typed
      const extracted = tab ? await extractFromTab(tab) : null;
      setDraft(extracted ?? { ...manualDraft(), url: /^https?:/.test(url) ? url : null, title: "" });
    })();
  }, []);

  useEffect(() => {
    if (draft) chrome.storage.session.set({ [STORE_KEY]: { forUrl: pageUrl, draft } });
  }, [draft, pageUrl]);

  if (!draft) return <p className="page muted">Reading the page…</p>;

  const set = <K extends keyof JobDraft>(k: K, v: JobDraft[K]) => setDraft({ ...draft, [k]: v });
  const missing = missingFields(draft);

  const save = async (force: boolean) => {
    setBusy(true);
    const res = await saveDraft(draft, force);
    setBusy(false);
    setResult(res);
    if (res.kind === "saved") await chrome.storage.session.remove(STORE_KEY);
    if (res.kind === "duplicate" && !labels) {
      const meta = await viaBackground<Meta>("/meta");
      if (meta.ok) setLabels(meta.data.labels);
    }
  };

  const manualAdd = () => {
    setResult(null);
    setDraft(manualDraft());
  };

  if (result?.kind === "saved") {
    return (
      <main className="page popup">
        <div className="notice ok">Saved. Screening will start automatically.</div>
        <div className="row">
          <button className="primary" onClick={() => openTwin(`jobs/${result.job.id}`)}>
            Open twin
          </button>
          <button onClick={manualAdd}>Add another by hand</button>
        </div>
      </main>
    );
  }

  return (
    <main className="page popup">
      <div className="row spread">
        <h1>Save job</h1>
        <span className="chip" title="Where this draft came from">
          {draft.source}
        </span>
      </div>
      {draft.source === "manual" && !draft.title && (
        <p className="muted">Nothing to read on this page. Fill in the job by hand and paste the description.</p>
      )}

      <label>
        Title
        <input className={missing.includes("title") ? "missing" : ""} value={draft.title} onChange={(e) => set("title", e.target.value)} />
      </label>
      <label>
        Company
        <input className={missing.includes("company") ? "missing" : ""} value={draft.company} onChange={(e) => set("company", e.target.value)} />
      </label>
      <div className="grid2">
        <label>
          Location
          <input value={draft.location} onChange={(e) => set("location", e.target.value)} />
        </label>
        <label>
          Work mode
          <select value={draft.workMode} onChange={(e) => set("workMode", e.target.value as WorkMode)}>
            <option value="unknown">Unknown</option>
            <option value="remote">Remote</option>
            <option value="hybrid">Hybrid</option>
            <option value="onsite">On-site</option>
          </select>
        </label>
      </div>
      <label>
        Job URL
        <input value={draft.url ?? ""} placeholder="https://…" onChange={(e) => set("url", e.target.value)} />
      </label>
      <div className="grid2">
        <label>
          Posted (your time)
          <input
            type="datetime-local"
            value={toLocalInput(draft.postedAt, draft.postedAtDateOnly)}
            onChange={(e) => setDraft({ ...draft, postedAt: fromLocalInput(e.target.value), postedAtDateOnly: false })}
          />
        </label>
        <label>
          Employment type
          <input value={draft.employmentType} onChange={(e) => set("employmentType", e.target.value)} />
        </label>
      </div>
      {draft.postedAtDateOnly && <p className="muted small">The page gave a date without a time.</p>}
      <div className="grid3">
        <label>
          Salary min
          <input inputMode="numeric" value={draft.salaryMin ?? ""} onChange={(e) => set("salaryMin", toInt(e.target.value))} />
        </label>
        <label>
          Salary max
          <input inputMode="numeric" value={draft.salaryMax ?? ""} onChange={(e) => set("salaryMax", toInt(e.target.value))} />
        </label>
        <label>
          Currency
          <input maxLength={3} value={draft.salaryCurrency ?? ""} placeholder="USD" onChange={(e) => set("salaryCurrency", e.target.value || null)} />
        </label>
      </div>
      <label>
        Key signals (skills, tags)
        <input value={draft.signals} onChange={(e) => set("signals", e.target.value)} />
      </label>
      <label>
        Job description
        <textarea rows={6} value={draft.jdText} onChange={(e) => set("jdText", e.target.value)} />
      </label>

      {result?.kind === "duplicate" && <DuplicateNotice dups={result.duplicates} labels={labels} onForce={() => save(true)} />}
      {(result?.kind === "offline" || result?.kind === "error") && (
        <div className="notice error" role="alert">
          {result.message}
          {result.kind === "offline" && <div className="small">Your draft is kept; reopen this popup once it is running.</div>}
        </div>
      )}

      <div className="row">
        <button className="primary" disabled={busy || missing.length > 0} onClick={() => save(false)}>
          {busy ? "Saving…" : "Save to Queue"}
        </button>
        <button onClick={manualAdd} title="Start an empty draft with no page (FR-4)">
          Manual add
        </button>
        <button className="link" onClick={() => openTwin("today")}>
          Open twin
        </button>
      </div>
    </main>
  );
}

function DuplicateNotice(props: { dups: JobSummary[]; labels?: Meta["labels"]; onForce: () => void }) {
  return (
    <div className="notice warn" role="alert">
      {props.dups.map((d) => (
        <div key={d.id} className="row spread">
          <span>{duplicateMessage(d, props.labels)}</span>
          <button className="link" onClick={() => openTwin(`jobs/${d.id}`)}>
            Open card
          </button>
        </div>
      ))}
      <button onClick={props.onForce}>Save anyway</button>
    </div>
  );
}

const toInt = (v: string): number | null => {
  const n = parseInt(v.replace(/[^\d]/g, ""), 10);
  return Number.isFinite(n) && n > 0 ? n : null;
};
