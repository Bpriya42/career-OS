import type { JobDraft } from "../types";
import { htmlToText } from "./text";

export function fromJsonLd(doc: Document): Omit<JobDraft, "source"> | null {
  for (const s of doc.querySelectorAll<HTMLScriptElement>('script[type="application/ld+json"]')) {
    let data: any;
    try { data = JSON.parse(s.textContent ?? ""); } catch { continue; }
    const items: any[] = Array.isArray(data) ? data : [data, ...(data?.["@graph"] ?? [])];
    const jp = items.find((x) => x?.["@type"] === "JobPosting");
    if (!jp) continue;
    const addr = [jp.jobLocation].flat()[0]?.address ?? {};
    const salary = jp.baseSalary?.value ?? {};
    const posted = jp.datePosted ? new Date(jp.datePosted) : null;
    return {
      title: String(jp.title ?? "").trim(),
      company: String(jp.hiringOrganization?.name ?? "").trim(),
      location: [addr.addressLocality, addr.addressRegion, addr.addressCountry]
        .map((p) => (typeof p === "object" && p ? p.name : p))
        .filter(Boolean)
        .join(", "),
      workMode: jp.jobLocationType === "TELECOMMUTE" ? "remote" : "unknown",
      url: location.href,
      jdText: htmlToText(String(jp.description ?? "")),
      salaryMin: num(salary.minValue ?? salary.value),
      salaryMax: num(salary.maxValue ?? salary.value),
      salaryCurrency: jp.baseSalary?.currency ?? null,
      postedAt: posted && !isNaN(posted.getTime()) ? posted.toISOString() : null,
      postedAtDateOnly: /^\d{4}-\d{2}-\d{2}$/.test(String(jp.datePosted ?? "")),
      signals: [jp.skills, jp.occupationalCategory].flat().filter(Boolean).join(", "),
      employmentType: [jp.employmentType].flat().filter(Boolean).join(", "),
    };
  }
  return null;
}

const num = (v: unknown): number | null => {
  const n = typeof v === "number" ? v : Number(String(v ?? "").replace(/[^\d.]/g, ""));
  return Number.isFinite(n) && n > 0 ? Math.round(n) : null;
};
