import type { JobDraft } from "../types";
import { fromJsonLd } from "./jsonld";
import { blockText, emptyDraft, textOf } from "./text";

// jobs.ashbyhq.com: everything comes from JSON-LD; the description block is the fallback.
export function ashby(doc: Document, url: URL): JobDraft {
  const ld = fromJsonLd(doc);
  const d = { ...emptyDraft(url.href, "ashby"), ...ld, url: url.href, source: "ashby" as const };
  d.title ||= textOf(doc, "h1");
  d.jdText ||= blockText(doc.querySelector('[class*="_descriptionText"]'));
  return d;
}
