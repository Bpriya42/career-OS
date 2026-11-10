import type { ResumeLine } from "@shared/types";

export const fileName = (path: string | null): string => (path ? (path.split("/").pop() ?? path) : "");

/** "Wording only · number unchanged · keyword added", assembled from numbersOk and keywordsAdded. */
export function footerText(line: Pick<ResumeLine, "numbersOk" | "keywordsAdded">): string {
  const parts = [line.numbersOk ? "Wording only" : "A number differs from the source"];
  if (line.numbersOk) parts.push("number unchanged");
  const n = line.keywordsAdded.length;
  if (n > 0) parts.push(n === 1 ? "keyword added" : "keywords added");
  return parts.join(" · ");
}

/** The source of a reworded line: file name, the word diff (old struck through, new in green), the footer. */
export function SourceBox({ line }: { line: ResumeLine }) {
  return (
    <div className="truth-src" data-testid={`truth-line-${line.lineNo}-source`}>
      <div className="muted">Source · {fileName(line.sourcePath)}</div>
      <div className="mono" data-testid={`truth-line-${line.lineNo}-diff`}>
        {(line.diff ?? []).map((t, i) => {
          const sp = i > 0 ? " " : "";
          if (t.op === "del") return <span key={i}>{sp}<del>{t.text}</del></span>;
          if (t.op === "ins") return <span key={i}>{sp}<ins>{t.text}</ins></span>;
          return <span key={i}>{sp}{t.text}</span>;
        })}
      </div>
      <div className="muted xs" data-testid={`truth-line-${line.lineNo}-footer`}>{footerText(line)}</div>
    </div>
  );
}
