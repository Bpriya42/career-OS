// Job detail (FR-10): Overview, History and Contacts now; Screening, Kit and Resume arrive in later phases.
import { useCallback, useEffect, useState } from "react";
import { callService } from "../messages";
import { fromLocalInput, toLocalInput } from "../popup/logic";
import type { Contact, ContactIn, ContactList, ContactStatus, JobDetail, JobOut, JobPatch, Meta, WorkMode } from "../types";
import { Modal } from "./Dialogs";

const TABS = ["Overview", "Screening", "Kit", "Resume", "Contacts", "History"] as const;
type Tab = (typeof TABS)[number];
const LATER: Partial<Record<Tab, string>> = {
  Screening: "Not yet — gates, flags and the fit breakdown arrive with auto-screening (Phase 2).",
  Kit: "Not yet — the application kit arrives with generation (Phase 3).",
  Resume: "Not yet — the resume preview and editor arrive with generation (Phases 3–4).",
};

export function Detail(props: { id: number; meta: Meta; onClose: () => void; onChanged: () => void }) {
  const [data, setData] = useState<JobDetail | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [tab, setTab] = useState<Tab>("Overview");

  const load = useCallback(async () => {
    const r = await callService<JobDetail>({ path: `/jobs/${props.id}` });
    if (r.ok) setData(r.data);
    else setError(r.error);
  }, [props.id]);
  useEffect(() => void load(), [load]);

  const reload = async () => {
    await load();
    props.onChanged();
  };

  return (
    <Modal title={data ? `${data.job.title} · ${data.job.company}` : "Job"} onCancel={props.onClose}>
      <div className="detail">
        <nav className="tabs">
          {TABS.map((t) => (
            <button key={t} className={t === tab ? "tab active" : "tab"} onClick={() => setTab(t)}>
              {t}
            </button>
          ))}
          <button className="link close-x" onClick={props.onClose} aria-label="Close">
            ✕
          </button>
        </nav>
        {error && <div className="notice error">{error}</div>}
        {data && tab === "Overview" && <Overview data={data} meta={props.meta} onSaved={reload} />}
        {data && tab === "History" && <History data={data} meta={props.meta} />}
        {data && tab === "Contacts" && <Contacts data={data} onChanged={reload} />}
        {LATER[tab] && <p className="muted">{LATER[tab]}</p>}
      </div>
    </Modal>
  );
}

function Overview({ data, meta, onSaved }: { data: JobDetail; meta: Meta; onSaved: () => void }) {
  const j = data.job;
  const [form, setForm] = useState<JobPatch>({});
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null);
  const v = <K extends keyof JobPatch>(k: K) => (k in form ? form[k] : (j as unknown as JobPatch)[k]);
  const set = <K extends keyof JobPatch>(k: K, value: JobPatch[K]) => setForm({ ...form, [k]: value });

  const save = async () => {
    const body = { ...form };
    if (body.url === "") body.url = null;
    const r = await callService<JobOut>({ path: `/jobs/${j.id}`, method: "PATCH", body });
    setMsg(r.ok ? { ok: true, text: "Saved." } : { ok: false, text: r.error });
    if (r.ok) {
      setForm({});
      onSaved();
    }
  };

  return (
    <div>
      <p className="muted">
        {meta.labels[j.column]} · {j.processingStatus.replaceAll("_", " ")} · source {j.source}
        {j.closedOutcome && ` · closed: ${meta.closedOutcomes[j.closedOutcome]}`}
        {j.rejectionOutcome && ` · ${meta.rejectionOutcomes[j.rejectionOutcome]}`}
      </p>
      <div className="grid2">
        <label>
          Title
          <input value={String(v("title") ?? "")} onChange={(e) => set("title", e.target.value)} />
        </label>
        <label>
          Company
          <input value={String(v("company") ?? "")} onChange={(e) => set("company", e.target.value)} />
        </label>
        <label>
          Location
          <input value={String(v("location") ?? "")} onChange={(e) => set("location", e.target.value)} />
        </label>
        <label>
          Work mode
          <select value={String(v("workMode"))} onChange={(e) => set("workMode", e.target.value as WorkMode)}>
            <option value="unknown">Unknown</option>
            <option value="remote">Remote</option>
            <option value="hybrid">Hybrid</option>
            <option value="onsite">On-site</option>
          </select>
        </label>
        <label>
          Posted (your time)
          <input
            type="datetime-local"
            value={toLocalInput((v("postedAt") as string | null) ?? null, Boolean(v("postedAtDateOnly")))}
            onChange={(e) => setForm({ ...form, postedAt: fromLocalInput(e.target.value), postedAtDateOnly: false })}
          />
        </label>
        <label>
          Employment type
          <input value={String(v("employmentType") ?? "")} onChange={(e) => set("employmentType", e.target.value)} />
        </label>
        <label>
          Salary min / max / currency
          <span className="row nowrap">
            <input value={v("salaryMin") == null ? "" : String(v("salaryMin"))} onChange={(e) => set("salaryMin", toInt(e.target.value))} />
            <input value={v("salaryMax") == null ? "" : String(v("salaryMax"))} onChange={(e) => set("salaryMax", toInt(e.target.value))} />
            <input
              className="w-currency"
              maxLength={3}
              value={String(v("salaryCurrency") ?? "")}
              onChange={(e) => set("salaryCurrency", e.target.value.toUpperCase() || null)}
            />
          </span>
        </label>
        <label>
          URL
          <input value={String(v("url") ?? "")} onChange={(e) => set("url", e.target.value)} />
        </label>
      </div>
      <label>
        Key signals
        <input value={String(v("signals") ?? "")} onChange={(e) => set("signals", e.target.value)} />
      </label>
      <label>
        Notes
        <textarea rows={2} value={String(v("notes") ?? "")} onChange={(e) => set("notes", e.target.value)} />
      </label>
      <label>
        Job description
        <textarea rows={10} value={String(v("jdText") ?? "")} onChange={(e) => set("jdText", e.target.value)} />
      </label>
      {msg && <div className={`notice ${msg.ok ? "ok" : "error"}`}>{msg.text}</div>}
      <div className="row">
        <button className="primary" disabled={Object.keys(form).length === 0} onClick={save}>
          Save changes
        </button>
        {j.url && (
          <a href={j.url} target="_blank" rel="noreferrer">
            Open posting
          </a>
        )}
      </div>
    </div>
  );
}

function History({ data, meta }: { data: JobDetail; meta: Meta }) {
  const label = (c: string | null) => (c ? (meta.labels as Record<string, string>)[c] ?? c : "—");
  return (
    <table className="history">
      <thead>
        <tr>
          <th>When</th>
          <th>Move</th>
          <th>By</th>
          <th>Outcome / reason</th>
          <th>Note</th>
        </tr>
      </thead>
      <tbody>
        {data.stageEvents.map((e) => (
          <tr key={e.id}>
            <td>{new Date(e.at).toLocaleString()}</td>
            <td>
              {e.closedOutcome ? `Closed in ${label(e.toColumn)}` : `${e.fromColumn ? label(e.fromColumn) + " → " : ""}${label(e.toColumn)}`}
            </td>
            <td>{e.actor}</td>
            <td>
              {(e.rejectionOutcome && meta.rejectionOutcomes[e.rejectionOutcome]) ||
                (e.closedOutcome && meta.closedOutcomes[e.closedOutcome]) ||
                e.reason ||
                ""}
            </td>
            <td>{e.note ?? ""}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

const STATUSES: [ContactStatus, string][] = [
  ["not_contacted", "Not contacted"],
  ["messaged", "Messaged"],
  ["replied", "Replied"],
  ["referral_committed", "Referral committed"],
];

function Contacts({ data, onChanged }: { data: JobDetail; onChanged: () => void }) {
  const [editing, setEditing] = useState<Contact | "new" | null>(null);
  const [error, setError] = useState<string | null>(null);

  const submit = async (c: ContactIn) => {
    const r =
      editing === "new"
        ? await callService<ContactList>({ path: `/jobs/${data.job.id}/contacts`, method: "POST", body: { contact: c } })
        : await callService({ path: `/contacts/${(editing as Contact).id}`, method: "PATCH", body: c });
    if (!r.ok) return setError(r.error);
    setError(null);
    setEditing(null);
    onChanged();
  };

  return (
    <div>
      {data.contacts.length === 0 && <p className="muted">No contacts on this job yet.</p>}
      {data.contacts.map((c) => (
        <div key={c.id} className="contact">
          <div className="row spread">
            <strong>{c.name}</strong>
            <span className="chip">{STATUSES.find(([k]) => k === c.status)?.[1]}</span>
          </div>
          <div className="muted">{[c.title, c.company].filter(Boolean).join(" · ")}</div>
          {c.profileUrl && (
            <a href={c.profileUrl} target="_blank" rel="noreferrer">
              Profile
            </a>
          )}
          {c.notes && <div className="small">{c.notes}</div>}
          <button className="link" onClick={() => setEditing(c)}>
            Edit
          </button>
        </div>
      ))}
      {error && <div className="notice error">{error}</div>}
      {editing ? (
        <ContactForm
          initial={editing === "new" ? { ...EMPTY, company: data.job.company } : editing}
          onCancel={() => setEditing(null)}
          onSubmit={submit}
        />
      ) : (
        <button onClick={() => setEditing("new")}>Add contact</button>
      )}
    </div>
  );
}

const EMPTY: ContactIn = { name: "", title: "", company: "", profileUrl: "", notes: "", status: "not_contacted" };

function ContactForm(props: { initial: ContactIn; onCancel: () => void; onSubmit: (c: ContactIn) => void }) {
  const [c, setC] = useState<ContactIn>({
    name: props.initial.name,
    title: props.initial.title,
    company: props.initial.company,
    profileUrl: props.initial.profileUrl,
    notes: props.initial.notes,
    status: props.initial.status,
  });
  const set = (k: keyof ContactIn, value: string) => setC({ ...c, [k]: value });
  return (
    <div className="contact-form">
      <div className="grid2">
        <label>
          Name
          <input className={c.name.trim() ? "" : "missing"} value={c.name} onChange={(e) => set("name", e.target.value)} />
        </label>
        <label>
          Title / role
          <input value={c.title} onChange={(e) => set("title", e.target.value)} />
        </label>
        <label>
          Company
          <input value={c.company} onChange={(e) => set("company", e.target.value)} />
        </label>
        <label>
          Status
          <select value={c.status} onChange={(e) => set("status", e.target.value)}>
            {STATUSES.map(([k, l]) => (
              <option key={k} value={k}>
                {l}
              </option>
            ))}
          </select>
        </label>
      </div>
      <label>
        Profile URL
        <input value={c.profileUrl} placeholder="https://www.linkedin.com/in/…" onChange={(e) => set("profileUrl", e.target.value)} />
      </label>
      <label>
        Relationship / notes
        <textarea rows={2} value={c.notes} onChange={(e) => set("notes", e.target.value)} />
      </label>
      <div className="row">
        <button className="primary" disabled={!c.name.trim()} onClick={() => props.onSubmit(c)}>
          Save contact
        </button>
        <button onClick={props.onCancel}>Cancel</button>
      </div>
    </div>
  );
}

const toInt = (s: string): number | null => {
  const n = parseInt(s.replace(/[^\d]/g, ""), 10);
  return Number.isFinite(n) && n > 0 ? n : null;
};
