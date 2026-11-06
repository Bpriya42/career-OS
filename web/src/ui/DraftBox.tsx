import { Button } from "./Button";

function size(text: string, unit: "characters" | "words"): number {
  return unit === "characters" ? text.length : text.trim().split(/\s+/).filter(Boolean).length;
}

export function DraftBox({
  text, limit, unit, note, onCopy,
}: { text: string; limit?: number; unit: "characters" | "words"; note?: string; onCopy?: () => void }) {
  const n = size(text, unit);
  const over = limit !== undefined && n > limit;
  return (
    <div className="draft-box" data-testid="ui-draft-box">
      <div className="draft-text">{text}</div>
      <div className="draft-foot">
        <span className={`xs muted mono draft-count${over ? " over" : ""}`}>
          {limit !== undefined ? `${n} / ${limit} ${unit}` : `${n} ${unit}`}
        </span>
        {note && <span className="xs muted">{note}</span>}
        <span style={{ flex: 1 }} />
        {onCopy && <Button onClick={onCopy}>Copy</Button>}
      </div>
    </div>
  );
}
