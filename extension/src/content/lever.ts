import type { JobDraft } from "../types";
import { fromJsonLd } from "./jsonld";
import { blockText, emptyDraft, textOf, workModeFrom } from "./text";

// jobs.lever.co/{company}/{id}: JSON-LD first, then the page. The company is the first path segment.
export function lever(doc: Document, url: URL): JobDraft {
  const ld = fromJsonLd(doc);
  const d = { ...emptyDraft(url.href, "lever"), ...ld, url: url.href, source: "lever" as const };
  d.title ||= textOf(doc, ".posting-headline h2", "h2");
  d.company ||= decodeURIComponent(url.pathname.split("/").filter(Boolean)[0] ?? "");
  d.location ||= textOf(doc, ".posting-categories .location");
  if (d.workMode === "unknown") d.workMode = workModeFrom(textOf(doc, ".posting-categories .workplaceTypes"));
  d.employmentType ||= textOf(doc, ".posting-categories .commitment");
  if (!d.jdText) {
    const parts = [blockText(doc.querySelector('[data-qa="job-description"]'))];
    for (const section of doc.querySelectorAll(".section-wrapper .section")) {
      if (section.querySelector("ul")) parts.push(blockText(section));
    }
    d.jdText = parts.filter(Boolean).join("\n\n");
  }
  return d;
}
