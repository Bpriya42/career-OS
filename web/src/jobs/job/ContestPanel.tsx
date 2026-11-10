import { useState } from "react";
import { money } from "@shared/format";
import type { ContestConfirmOut, ContestOut, EstimateOut, MasterSections } from "@shared/types";
import { ApiError, apiSend } from "../../lib/api";
import { Link } from "../../lib/router";
import { useApi } from "../../lib/useApi";
import { Button } from "../../ui/Button";
import { Panel } from "../../ui/Panel";
import { Progress } from "../../ui/Progress";
import { fileName } from "./SourceBox";

export type ContestTarget = { lineNo: number } | { gapKey: string };
export type ContestPhase = "form" | "checking" | "result" | "confirming";
type Problem = { kind: "spend_cap" | "stale" | "other"; text: string };

export const STALE_TEXT = "Your Master Resume changed since the check. Check again.";
const NEW = "new";
const MIN = 10;
const MAX = 1000;

function problemOf(e: unknown): Problem {
  if (e instanceof ApiError && e.status === 409 && e.code === "spend_cap") return { kind: "spend_cap", text: e.message };
  if (e instanceof ApiError && e.status === 409 && e.code === "stale") return { kind: "stale", text: STALE_TEXT };
  return { kind: "other", text: e instanceof Error ? e.message : String(e) };
}

/**
 * "I have this experience" / "Contest this gap". State machine:
 * form → checking → result (match | new_fact | rejected) → confirming → onConfirmed.
 * Edit (match, rejected) and Cancel go back to the form; "Edit wording" (new_fact) edits the addition in place.
 */
export function ContestPanel({
  jobId, target, onConfirmed, onCancel,
}: {
  jobId: number;
  target: ContestTarget;
  onConfirmed: (out: ContestConfirmOut) => void;
  onCancel: () => void;
}) {
  const sections = useApi<MasterSections>("/master-resume/sections");
  const est = useApi<EstimateOut>("/estimate?action=contest");
  const [phase, setPhase] = useState<ContestPhase>("form");
  const [what, setWhat] = useState("");
  const [where, setWhere] = useState<string | null>(null); // null = the first section, or "new" when there are none
  const [proof, setProof] = useState("");
  const [result, setResult] = useState<ContestOut | null>(null);
  const [editing, setEditing] = useState(false);
  const [edited, setEdited] = useState("");
  const [problem, setProblem] = useState<Problem | null>(null);

  const options = sections.data?.sections ?? [];
  const whereValue = where ?? options[0]?.key ?? NEW;
  const len = what.trim().length;
  const valid = len >= MIN && len <= MAX;

  const check = async () => {
    setPhase("checking");
    setProblem(null);
    setEditing(false);
    try {
      const body = {
        ..."lineNo" in target ? { lineNo: target.lineNo } : { gapKey: target.gapKey },
        whatYouDid: what.trim(),
        where: whereValue,
        proofUrl: proof.trim() || null,
      };
      const out = await apiSend<ContestOut>("POST", `/jobs/${jobId}/contests`, body);
      setResult(out);
      setEdited(out.proposedAddition?.text ?? "");
      setPhase("result");
    } catch (e) {
      setProblem(problemOf(e));
      setPhase("form");
    }
  };

  const confirm = async () => {
    if (!result) return;
    setPhase("confirming");
    setProblem(null);
    try {
      const body = result.result === "new_fact" && editing && edited.trim() ? { editedText: edited.trim() } : {};
      onConfirmed(await apiSend<ContestConfirmOut>("POST", `/contests/${result.id}/confirm`, body));
    } catch (e) {
      setProblem(problemOf(e));
      setPhase("result");
    }
  };

  const backToForm = () => {
    setPhase("form");
    setProblem(null);
    setEditing(false);
  };

  const notice = problem && (
    <div className="contest-notice" role="alert" data-testid={`contest-${problem.kind === "other" ? "error" : problem.kind}`}>
      {problem.kind === "spend_cap" ? (
        <span>
          {problem.text} Raise the cap or wait for next month in <Link to={{ name: "settings" }}>Settings</Link>.
        </span>
      ) : (
        <span>{problem.text}</span>
      )}
      {problem.kind === "stale" && (
        <Button variant="primary" data-testid="contest-check-again" onClick={() => void check()}>Check again</Button>
      )}
    </div>
  );

  if (phase === "checking") {
    return (
      <Panel data-testid="contest-panel" data-state="checking">
        <b>Checking your cached Master Resume…</b>
        <Progress label="Checking against your Master Resume" />
      </Panel>
    );
  }

  if ((phase === "result" || phase === "confirming") && result) {
    const busy = phase === "confirming";
    const r = result.result;
    return (
      <Panel className={`contest-panel is-${r}`} data-testid="contest-panel" data-state={r}>
        {r === "match" && (
          <>
            <b className="contest-title-match">Match found in your Master Resume</b>
            <div className="truth-src">
              <div className="muted">{fileName(result.matchedPath)}</div>
              <div className="mono" data-testid="contest-matched">{result.matchedText}</div>
            </div>
            <div className="small muted">The resume line will use your wording. Any number has to appear in that source line.</div>
            <div className="row">
              <Button variant="primary" busy={busy} data-testid="contest-apply" onClick={() => void confirm()}>Update resume</Button>
              <Button className="link" disabled={busy} data-testid="contest-edit" onClick={backToForm}>Edit</Button>
            </div>
          </>
        )}
        {r === "new_fact" && result.proposedAddition && (
          <>
            <b className="contest-title-new_fact">Not in your Master Resume yet</b>
            <div className="small">Add it as a new fact? This changes your source of truth, so future resumes can use it too.</div>
            <div className="truth-src mono">
              {editing ? (
                <label className="f">
                  Edit wording
                  <textarea data-testid="contest-edit-text" value={edited} onChange={(e) => setEdited(e.target.value)} />
                </label>
              ) : (
                <ins data-testid="contest-addition">+ {result.proposedAddition.text}</ins>
              )}
              <div className="muted" data-testid="contest-addition-meta">
                Section: {result.proposedAddition.section} · added by you today{proof.trim() ? ` · proof: ${proof.trim()}` : ""}
              </div>
            </div>
            <div className="row">
              <Button
                variant="primary"
                busy={busy}
                disabled={editing && !edited.trim()}
                data-testid="contest-add"
                onClick={() => void confirm()}
              >
                Add to Master Resume and update resume
              </Button>
              {!editing && (
                <Button className="link" disabled={busy} data-testid="contest-edit" onClick={() => setEditing(true)}>Edit wording</Button>
              )}
            </div>
          </>
        )}
        {r === "rejected" && (
          <>
            <b className="contest-title-rejected">This needs a change before it can be added</b>
            <div className="small" data-testid="contest-reason">{result.reason}</div>
            {result.numberProblems.length > 0 && (
              <ul className="small" data-testid="contest-number-problems">
                {result.numberProblems.map((n) => <li key={n}>{n}</li>)}
              </ul>
            )}
            <div className="row">
              <Button data-testid="contest-edit" onClick={backToForm}>Edit</Button>
            </div>
          </>
        )}
        {notice}
      </Panel>
    );
  }

  return (
    <Panel className="contest-panel" data-testid="contest-panel" data-state="form">
      <h2>I have this experience</h2>
      <div className="small muted">
        Say what you did and where. It is checked against your cached Master Resume before anything on the resume changes.
      </div>
      <label className="f">
        What did you do?
        <textarea
          data-testid="contest-what"
          value={what}
          maxLength={MAX}
          onChange={(e) => setWhat(e.target.value)}
        />
      </label>
      <label className="f">
        Where?
        <select data-testid="contest-where" value={whereValue} onChange={(e) => setWhere(e.target.value)}>
          {options.map((s) => <option key={s.key} value={s.key}>{s.heading}</option>)}
          <option value={NEW}>Not on my Master Resume yet</option>
        </select>
      </label>
      <label className="f">
        Proof link (optional)
        <input data-testid="contest-proof" placeholder="Repo, demo or write-up" value={proof} onChange={(e) => setProof(e.target.value)} />
      </label>
      {sections.error && <div className="small job-bad" role="alert">{sections.error}</div>}
      <div className="row">
        <Button variant="primary" disabled={!valid} data-testid="contest-check" onClick={() => void check()}>
          Check against Master Resume{est.data ? ` · est. ${money(est.data.usd)}` : ""}
        </Button>
        <Button className="link" data-testid="contest-cancel" onClick={onCancel}>Cancel</Button>
      </div>
      {!valid && len > 0 && <div className="xs muted">Write at least {MIN} characters.</div>}
      {notice}
    </Panel>
  );
}
