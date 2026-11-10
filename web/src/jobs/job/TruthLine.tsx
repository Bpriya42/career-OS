import type { ReactNode } from "react";
import { money } from "@shared/format";
import type { ResumeLine } from "@shared/types";
import { Button } from "../../ui/Button";
import { SourceBox, fileName } from "./SourceBox";

const esc = (s: string): string => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");

/** The line text with each added keyword in bold. */
export function highlight(text: string, keywords: string[]): ReactNode {
  const ks = keywords.filter(Boolean);
  if (ks.length === 0) return text;
  const re = new RegExp(`(${ks.map(esc).join("|")})`, "gi");
  return text.split(re).map((part, i) => (i % 2 === 1 ? <b key={i}>{part}</b> : part));
}

export const NO_SOURCE_TEXT = "No source in your Master Resume or lane files. Download is blocked.";

export function TruthLine({
  line, removeEst, busy, onRemove, onReplace, onContest,
}: {
  line: ResumeLine;
  removeEst: number | null;
  busy?: boolean;
  onRemove: () => void;
  onReplace: () => void;
  onContest: () => void;
}) {
  const n = line.lineNo;
  const cls = line.class === "traced" ? "line-traced" : line.class === "reworded" ? "line-reworded" : "line-red";
  return (
    <div className={`truth-line ${cls}`} data-testid={`truth-line-${n}`} data-class={line.class}>
      <div>{line.class === "reworded" ? highlight(line.text, line.keywordsAdded) : line.text}</div>
      {line.class === "traced" && line.sourcePath && (
        <div className="xs muted" data-testid={`truth-line-${n}-source`}>Source · {fileName(line.sourcePath)}</div>
      )}
      {line.class === "reworded" && <SourceBox line={line} />}
      {line.class === "no_source" && (
        <>
          <div className="small truth-block">{NO_SOURCE_TEXT}</div>
          <div className="truth-actions">
            <Button variant="danger" busy={busy} data-testid={`truth-remove-${n}`} onClick={onRemove}>
              Remove line{removeEst != null ? ` · est. ${money(removeEst)}` : ""}
            </Button>
            <Button busy={busy} data-testid={`truth-replace-${n}`} onClick={onReplace}>Replace with closest true bullet</Button>
            <Button busy={busy} data-testid={`truth-contest-${n}`} onClick={onContest}>I have this experience</Button>
          </div>
        </>
      )}
    </div>
  );
}
