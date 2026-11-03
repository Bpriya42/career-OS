// Picks the extractor by hostname and answers "extract" messages from the popup (plan §12.4).
// Injected on demand by the popup on sites outside the manifest's matches, so it must tolerate
// being loaded twice in one page.
import type { JobDraft } from "../types";
import { ashby } from "./ashby";
import { greenhouse } from "./greenhouse";
import { fromJsonLd } from "./jsonld";
import { lever } from "./lever";
import { emptyDraft } from "./text";

const on = (host: string, domain: string) => host === domain || host.endsWith(`.${domain}`);

export function extract(doc: Document, url: URL): JobDraft {
  const host = url.hostname;
  if (on(host, "greenhouse.io")) return greenhouse(doc, url);
  if (on(host, "lever.co")) return lever(doc, url);
  if (on(host, "ashbyhq.com")) return ashby(doc, url);
  // D7: no LinkedIn capture in v1 — the user completes the draft by hand.
  if (on(host, "linkedin.com")) return emptyDraft(url.href, "manual");
  const source = on(host, "myworkdayjobs.com") ? "workday" : "jsonld";
  const ld = fromJsonLd(doc);
  if (ld) return { ...ld, url: url.href, source };
  return emptyDraft(url.href, source === "workday" ? "workday" : "manual", doc.title.trim());
}

export interface ExtractRequest {
  type: "extract";
}

declare global {
  interface Window {
    __careerOsContent?: boolean;
  }
}

if (typeof chrome !== "undefined" && chrome.runtime?.onMessage && !window.__careerOsContent) {
  window.__careerOsContent = true;
  chrome.runtime.onMessage.addListener((msg: ExtractRequest, _sender, reply) => {
    if (msg?.type !== "extract") return false;
    reply(extract(document, new URL(location.href)));
    return false;
  });
}
