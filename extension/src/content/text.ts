// Helpers shared by the extractors: readable text from HTML, and an empty draft for manual completion.
import type { JobDraft, Source, WorkMode } from "../types";

const BLOCK = new Set(["P", "DIV", "UL", "OL", "H1", "H2", "H3", "H4", "H5", "H6", "SECTION", "TR", "TABLE", "PRE"]);
const SKIP = new Set(["SCRIPT", "STYLE", "NOSCRIPT", "TEMPLATE"]);

/** Text of an element with paragraph breaks and "- " bullets, so the JD stays readable. */
export function blockText(root: Node | null | undefined): string {
  if (!root) return "";
  const out: string[] = [];
  const walk = (node: Node) => {
    for (const child of Array.from(node.childNodes)) {
      if (child.nodeType === 3) {
        out.push((child.textContent ?? "").replace(/\s+/g, " "));
        continue;
      }
      if (child.nodeType !== 1) continue;
      const tag = (child as Element).tagName;
      if (SKIP.has(tag)) continue;
      if (tag === "BR") {
        out.push("\n");
        continue;
      }
      const block = BLOCK.has(tag) || tag === "LI";
      if (tag === "LI") out.push("\n- ");
      else if (block) out.push("\n");
      walk(child);
      if (block && tag !== "LI") out.push("\n");
    }
  };
  walk(root);
  return out
    .join("")
    .split("\n")
    .map((l) => l.trim())
    .join("\n")
    .replace(/\n{3,}/g, "\n\n")
    .trim();
}

/**
 * JSON-LD descriptions are HTML, and some ATSs (Greenhouse) escape it a second time ("&lt;p&gt;").
 * DOMParser builds an inert document: nothing in the description runs or loads.
 */
export function htmlToText(html: string): string {
  const parse = (s: string) => new DOMParser().parseFromString(s, "text/html").body;
  let body = parse(html);
  if (/<\/?(p|li|ul|ol|br|div|h\d|strong|em)\b/i.test(body.textContent ?? "")) body = parse(body.textContent ?? "");
  return blockText(body);
}

export function workModeFrom(text: string | null | undefined): WorkMode {
  const t = (text ?? "").toLowerCase();
  if (/\bhybrid\b/.test(t)) return "hybrid";
  if (/\bremote\b/.test(t)) return "remote";
  if (/\bon-?site\b|\bin[- ]office\b/.test(t)) return "onsite";
  return "unknown";
}

export const textOf = (doc: Document, ...selectors: string[]): string => {
  for (const sel of selectors) {
    const t = doc.querySelector(sel)?.textContent?.replace(/\s+/g, " ").trim();
    if (t) return t;
  }
  return "";
};

export const emptyDraft = (url: string, source: Source, title = ""): JobDraft => ({
  title,
  company: "",
  location: "",
  workMode: "unknown",
  url,
  jdText: "",
  salaryMin: null,
  salaryMax: null,
  salaryCurrency: null,
  postedAt: null,
  postedAtDateOnly: false,
  signals: "",
  source,
  employmentType: "",
});
