// Job detail (FR-10): Overview, Screening, Kit, Resume (preview, download, editor, scorecard), Contacts, History.
import { useCallback, useEffect, useState } from "react";
import { apiBlob } from "../api";
import { callService, errorText } from "../messages";
import { fromLocalInput, toLocalInput } from "../popup/logic";
import type {
  Contact,
  ContactIn,
  ContactList,
  LegacyContactStatus,
  FitBreakdown,
  JobDetail,
  JobOut,
  JobPatch,
  Meta,
  WorkMode,
} from "../types";
import { actionLabel, actionsFor, fitBand, flagLabel, runAction, scoreText, STATUS_LABEL } from "./actions";
import { Modal } from "./Dialogs";
import { Regenerate, ResumeEditor } from "./ResumeEditor";

const TABS = ["Overview", "Screening", "Kit", "Resume", "Contacts", "History"] as const;
type Tab = (typeof TABS)[number];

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
        {data && tab === "Screening" && <Screening data={data} meta={props.meta} onChanged={reload} />}
        {data && tab === "History" && <History data={data} meta={props.meta} />}
        {data && tab === "Contacts" && <Contacts data={data} onChanged={reload} />}
        {data && tab === "Kit" && <Kit data={data} />}
        {data && tab === "Resume" && <Resume data={data} onChanged={reload} />}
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
      <Recommendation data={data} />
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

const GATE_LABEL: Record<string, string> = {
  seniority_title: "Seniority title",
  location: "Location",
  experience_required: "Experience required",
  work_authorization: "Work authorization",
};

function Screening({ data, meta, onChanged }: { data: JobDetail; meta: Meta; onChanged: () => void }) {
  const j = data.job;
  const [error, setError] = useState<string | null>(null);
  const actions = actionsFor(j);
  const detail = j.column === "removed" ? j.removalDetail : j.statusDetail;
  const status = STATUS_LABEL[j.processingStatus];
  const screened = j.gateResults.length > 0;

  return (
    <div className="screening">
      <div className="row">
        {status && <span className={`chip status-${j.processingStatus}`}>{status}</span>}
        {j.laneLabel && (
          <span className="chip">
            Lane: {j.laneLabel}
            {j.laneSecondaryLabel && ` (also ${j.laneSecondaryLabel})`}
          </span>
        )}
        {j.fitTotal != null && (
          <span className={`chip fit-${fitBand(j.fitTotal, meta)}`}>{scoreText(j.fitTotal, j.fitHigh)}/100</span>
        )}
      </div>
      {detail && <div className="notice status-detail">{detail}</div>}
      {j.reviewReasons.length > 0 && (
        <ul className="small">
          {j.reviewReasons.map((r) => (
            <li key={r}>{r}</li>
          ))}
        </ul>
      )}
      {actions.length > 0 && (
        <div className="row">
          {actions.map((a) => (
            <button
              key={a}
              className={a === "remove" ? "" : "primary"}
              onClick={async () => {
                const err = await runAction(j.id, a);
                setError(err);
                if (!err) onChanged();
              }}
            >
              {actionLabel(j, a)}
            </button>
          ))}
        </div>
      )}
      {error && <div className="notice error">{error}</div>}
      {!screened && <p className="muted">Not screened yet.</p>}

      {screened && (
        <>
          <h3>Gates</h3>
          <table className="history">
            <thead>
              <tr>
                <th>Gate</th>
                <th>Outcome</th>
                <th>Reading</th>
                <th>Quoted JD line</th>
              </tr>
            </thead>
            <tbody>
              {j.gateResults.map((g) => (
                <tr key={g.gate}>
                  <td>{GATE_LABEL[g.gate] ?? g.gate}</td>
                  <td>
                    <span className={`chip gate-${g.outcome}`}>{g.outcome}</span>
                  </td>
                  <td>
                    {g.category.replaceAll("_", " ")} <span className="muted">({g.decidedBy})</span>
                    {g.note && <div className="muted small">{g.note}</div>}
                  </td>
                  <td>{g.evidenceLine ? <q>{g.evidenceLine}</q> : <span className="muted">—</span>}</td>
                </tr>
              ))}
            </tbody>
          </table>

          <h3>Soft flags</h3>
          {j.softFlags.length === 0 && <p className="muted">None.</p>}
          <ul>
            {j.softFlags.map((f) => (
              <li key={f.kind}>
                <strong>{flagLabel(f.kind)}</strong> — {f.detail}
              </li>
            ))}
          </ul>
        </>
      )}

      {j.fitBreakdown?.version === "v2" && <CapabilityView b={j.fitBreakdown} />}
      {j.fitBreakdown?.version === "v1" && <LegacyFitView b={j.fitBreakdown} />}
    </div>
  );
}

const span = (low: number, high: number | null) => (high == null || high === low ? `${low}` : `${low}–${high}`);

function CapabilityView({ b }: { b: FitBreakdown }) {
  return (
    <>
      <h3>Capability</h3>
      <table className="history">
        <thead>
          <tr>
            <th>Criterion</th>
            <th>Points</th>
            <th>Why</th>
          </tr>
        </thead>
        <tbody>
          {b.criteria.map((c) => (
            <tr key={c.key}>
              <td>{c.label}</td>
              <td className="nowrap">
                {span(c.points, c.high)} / {c.max}
              </td>
              <td>{c.justification}</td>
            </tr>
          ))}
          <tr>
            <td>
              <strong>Capability</strong>
            </td>
            <td className="nowrap">
              <strong>{span(b.total, b.high)} / 100</strong>
            </td>
            <td className="small">
              {b.insufficient
                ? "No requirement could be checked against the JD; the range is wide on purpose."
                : b.high != null && b.high !== b.total
                  ? "The upper end is uncertainty (Unknown or Unverified evidence), not earned credit."
                  : ""}
            </td>
          </tr>
        </tbody>
      </table>

      <h3>Evidence map</h3>
      {b.requirements.length === 0 ? (
        <p className="muted small">No requirements quoted from the JD.</p>
      ) : (
        <table className="history">
          <thead>
            <tr>
              <th>Requirement</th>
              <th>Importance</th>
              <th>Evidence</th>
              <th>Proof / gap</th>
            </tr>
          </thead>
          <tbody>
            {b.requirements.map((r, i) => (
              <tr key={i} className={`evidence-${r.label.toLowerCase()}`}>
                <td>{r.requirement}</td>
                <td>{r.importance}</td>
                <td title={r.note || undefined}>{r.label}</td>
                <td className="small">
                  {r.provingQuote && <q>{r.provingQuote}</q>}
                  {r.gapNote && <div>{r.gapNote}</div>}
                  {r.note && <div className="muted">{r.note}</div>}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      {b.thin && (
        <p className="muted small">
          This JD lists few firm requirements, so its preferred items were counted too, at reduced weight.
        </p>
      )}
      {b.droppedRequirements.length > 0 && (
        <p className="muted small">Not in the JD, so not scored: {b.droppedRequirements.join("; ")}</p>
      )}

      <h3>Preferences</h3>
      <p className="muted small">Shown for choosing between jobs; they never change capability or routing.</p>
      <table className="history">
        <tbody>
          {b.preferences.map((p) => (
            <tr key={p.key}>
              <td>{p.label}</td>
              <td className={`nowrap pref-${p.rating.split(" ")[0].toLowerCase()}`}>{p.rating}</td>
              <td>{p.justification}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </>
  );
}

function LegacyFitView({ b }: { b: FitBreakdown }) {
  return (
    <>
      <h3>Fit breakdown</h3>
      <p className="muted small">Scored under the previous policy.</p>
      <table className="history">
        <thead>
          <tr>
            <th>Criterion</th>
            <th>Points</th>
            <th>Why</th>
          </tr>
        </thead>
        <tbody>
          {b.criteria.map((c) => (
            <tr key={c.key}>
              <td>{c.label}</td>
              <td className="nowrap">
                {c.points} / {c.max}
              </td>
              <td>{c.justification}</td>
            </tr>
          ))}
          <tr>
            <td>
              <strong>Total</strong>
            </td>
            <td>
              <strong>{b.total} / 100</strong>
            </td>
            <td />
          </tr>
        </tbody>
      </table>
    </>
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

const STATUSES: [LegacyContactStatus, string][] = [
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

/** Verdict, outlook, access badge and first move: computed by the service (scoring v2, D16). */
function Recommendation({ data }: { data: JobDetail }) {
  const j = data.job;
  const c = j.card;
  if (!c || !j.verdict) return null;
  return (
    <section className="recommendation">
      <p>
        <strong>{j.verdict}</strong> — {c.verdictReason}
      </p>
      <p className="muted">
        Outlook: {c.outlookBand}
        {c.outlookReasons.length > 0 && ` (${c.outlookReasons.join("; ")})`} · {c.accessLabel}
        {j.referralFirst && <span className="chip badge">Referral helpful</span>}
        {c.fresh && <span className="chip fresh">Fresh posting</span>}
      </p>
      {j.firstMove && (
        <p>
          First move ({c.companyTypeLabel}): {j.firstMove.move}{" "}
          <span className="muted">· frame: {j.firstMove.frame}</span>
        </p>
      )}
      <p className="muted small">Who to contact, in order: {c.targetOrder.join(" → ")}</p>
      {c.outreachHook && (
        <p>
          <em>Outreach hook:</em> {c.outreachHook}
        </p>
      )}
    </section>
  );
}

/** Fetches an artifact with the token. `version` is the latest version of that kind: when it changes (an edit
 * or a regeneration landed) the file is fetched again, so the preview never shows an older copy. */
function useArtifact(jobId: number, kind: string, version: number | null, as: "text" | "url") {
  const [value, setValue] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    if (version == null) return;
    let url: string | null = null;
    let live = true;
    setError(null);
    apiBlob(`/jobs/${jobId}/artifacts/${kind}`)
      .then(async (b) => {
        if (!live) return;
        if (as === "url") {
          url = URL.createObjectURL(b);
          setValue(url);
        } else setValue(await b.text());
      })
      .catch((e) => {
        if (live) setError(errorText(e));
      });
    return () => {
      live = false;
      if (url) URL.revokeObjectURL(url);
    };
  }, [jobId, kind, version, as]);
  return { value, error };
}

function has(data: JobDetail, kind: string): boolean {
  return data.artifacts.some((a) => a.kind === kind);
}

/** The current (highest) version of one artifact kind, or null when there is none. */
export function latestVersion(data: JobDetail, kind: string): number | null {
  const vs = data.artifacts.filter((a) => a.kind === kind).map((a) => a.version);
  return vs.length ? Math.max(...vs) : null;
}

function Kit({ data }: { data: JobDetail }) {
  const present = has(data, "kit");
  const kit = useArtifact(data.job.id, "kit", latestVersion(data, "kit"), "text");
  if (!present) return <p className="muted">No application kit yet: it is written during generation.</p>;
  if (kit.error) return <div className="notice error">{kit.error}</div>;
  return <pre className="artifact kit">{kit.value ?? "Loading…"}</pre>;
}

function Resume({ data, onChanged }: { data: JobDetail; onChanged: () => void }) {
  const j = data.job;
  const pdf = useArtifact(j.id, "pdf", latestVersion(data, "pdf"), "url");
  const card = useArtifact(j.id, "scorecard", latestVersion(data, "scorecard"), "text");
  const tex = latestVersion(data, "tex");
  const busy = j.processingStatus === "generating" || j.processingStatus === "awaiting_generation";
  if (!has(data, "pdf") && !has(data, "scorecard") && tex == null)
    return <p className="muted">No resume yet{j.processingStatus === "generating" ? ": generating…" : "."}</p>;
  return (
    <div className="resume">
      {j.processingStatus === "ready" && j.statusDetail && <div className="notice error banner">{j.statusDetail}</div>}
      {(pdf.error || card.error) && <div className="notice error">{pdf.error ?? card.error}</div>}
      {pdf.value && (
        <div className="row">
          <a className="button primary" href={pdf.value} download={`${j.stem ?? "resume"}_Resume.pdf`}>
            Download PDF
          </a>
          <span className="muted small">version {latestVersion(data, "pdf")}</span>
        </div>
      )}
      {pdf.value && <iframe className="pdf" title="Resume PDF" src={pdf.value} />}
      {tex != null && !busy && <ResumeEditor key={`${j.id}`} jobId={j.id} version={tex} onSaved={onChanged} />}
      {j.stem && !busy && (j.column === "queue" || j.column === "to_apply") && (
        <Regenerate jobId={j.id} onQueued={onChanged} />
      )}
      {card.value && <pre className="artifact scorecard">{card.value}</pre>}
    </div>
  );
}
