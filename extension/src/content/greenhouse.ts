import type { JobDraft } from "../types";
import { fromJsonLd } from "./jsonld";
import { blockText, emptyDraft, textOf } from "./text";

// boards.greenhouse.io and job-boards.greenhouse.io: JSON-LD first, then the page.
export function greenhouse(doc: Document, url: URL): JobDraft {
  const ld = fromJsonLd(doc);
  const d = { ...emptyDraft(url.href, "greenhouse"), ...ld, url: url.href, source: "greenhouse" as const };
  d.title ||= textOf(doc, "h1.app-title", "h1.section-header", "h1");
  d.company ||= textOf(doc, ".company-name").replace(/^at\s+/i, "");
  d.location ||= textOf(doc, ".location", ".job__location");
  d.jdText ||= blockText(doc.querySelector("#content, .job__description"));
  return d;
}
