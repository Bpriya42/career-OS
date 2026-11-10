import type { LineCandidates } from "@shared/types";
import { useApi } from "../../lib/useApi";
import { Button } from "../../ui/Button";
import { Panel } from "../../ui/Panel";
import { Skeleton } from "../../ui/Skeleton";
import { fileName } from "./SourceBox";

/** The closest true bullets for a red line (up to 5, best first). Choosing one replaces the line. */
export function CandidatesPicker({
  jobId, lineNo, busy, onPick, onCancel,
}: {
  jobId: number; lineNo: number; busy?: boolean;
  onPick: (sourcePath: string, sourceText: string) => void; onCancel: () => void;
}) {
  const c = useApi<LineCandidates>(`/jobs/${jobId}/resume/lines/${lineNo}/candidates`);
  return (
    <Panel data-testid="truth-candidates">
      <b>Closest true bullets</b>
      {c.loading && <Skeleton rows={2} />}
      {c.error && (
        <div className="error-box" role="alert">
          <span>{c.error}</span>
          <Button onClick={() => void c.reload()}>Retry</Button>
        </div>
      )}
      {c.data && c.data.candidates.length === 0 && (
        <p className="small muted" data-testid="truth-candidates-empty">
          Nothing in your Master Resume is close to this line. Remove it, or say what you did.
        </p>
      )}
      {c.data && c.data.candidates.length > 0 && (
        <ul className="cand-list">
          {c.data.candidates.map((x, i) => (
            <li className="cand" key={`${x.sourcePath}:${i}`} data-testid={`truth-candidate-${i}`}>
              <div>{x.text}</div>
              <div className="xs muted">Source · {fileName(x.sourcePath)}</div>
              <div>
                <Button variant="primary" busy={busy} onClick={() => onPick(x.sourcePath, x.text)}>Use this bullet</Button>
              </div>
            </li>
          ))}
        </ul>
      )}
      <div className="row"><Button className="link" onClick={onCancel}>Cancel</Button></div>
    </Panel>
  );
}
