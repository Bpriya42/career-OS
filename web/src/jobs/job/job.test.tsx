// WP A11: Decide tiles, ScorePanel (blocked / unblocked), ResumeEditor stale handling.
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { JobDetail, Provenance } from "@shared/types";
import fixture from "../../test/fixtures/job_detail.json";
import { DecideStep } from "./DecideStep";
import { decideActions } from "./logic";
import { ResumeEditor } from "./ResumeEditor";
import { ScorePanel } from "./ScorePanel";

const base = fixture as unknown as JobDetail;
const withJob = (patch: Partial<JobDetail["job"]>, rest: Partial<JobDetail> = {}): JobDetail => ({
  ...base, ...rest, job: { ...base.job, ...patch },
});

let root: Root | null = null;
let host: HTMLElement | null = null;
function mount(el: React.ReactElement): HTMLElement {
  host = document.createElement("div");
  document.body.appendChild(host);
  root = createRoot(host);
  act(() => root!.render(el));
  return host;
}
const flush = () => act(async () => { await new Promise((r) => setTimeout(r, 0)); });
const q = (id: string) => host!.querySelector(`[data-testid=${id}]`);
const text = (id: string) => q(id)?.textContent ?? null;
const json = (b: unknown, status = 200) => new Response(JSON.stringify(b), { status });

afterEach(() => {
  act(() => root?.unmount());
  host?.remove();
  root = host = null;
  vi.unstubAllGlobals();
});

describe("Decide tiles", () => {
  it("shows a passing job: gates, range with main gap, preference, cold access, verdict", () => {
    mount(<DecideStep detail={base} onChanged={() => {}} />);
    expect(text("job-tile-eligibility")).toContain("Pass · 4/4");
    expect(text("job-tile-capability")).toContain("72–80");
    expect(text("job-tile-capability")).toContain("Gap: Kubernetes in production");
    expect(text("job-tile-preference")).toContain("4/10");
    expect(text("job-tile-access")).toContain("Cold");
    expect(q("job-tile-access")?.className).toContain("tile-warn");
    expect(text("job-tile-action")).toContain("Apply now");
    expect(q("job-actions")).toBeNull();
  });

  it("shows the failing gate with its JD evidence line and offers the override actions", () => {
    const gates = base.job.gateResults.map((g) =>
      g.gate === "location"
        ? { ...g, outcome: "fail" as const, evidenceLine: "Must be onsite in Berlin." }
        : g,
    );
    const d = withJob({ gateResults: gates, column: "removed", processingStatus: "none", removalReason: "gate_failed", verdict: null });
    mount(<DecideStep detail={d} onChanged={() => {}} />);
    expect(text("job-tile-eligibility")).toContain("Fail · Location");
    expect(text("job-tile-eligibility")).toContain("Must be onsite in Berlin.");
    expect(text("job-action-override")).toBe("Generate anyway (override)");
    expect(text("job-action-rescreen")).toBe("Re-screen");
  });

  it("needs review offers Generate anyway and Remove; Generate anyway posts /approve", async () => {
    const fetchMock = vi.fn(async () => json({ job: base.job }));
    vi.stubGlobal("fetch", fetchMock);
    const onChanged = vi.fn();
    const d = withJob({ column: "queue", processingStatus: "needs_review", reviewReasons: ["gate_unclear:location"] });
    mount(<DecideStep detail={d} onChanged={onChanged} />);
    expect(text("job-action-approve")).toBe("Generate anyway");
    expect(text("job-action-remove")).toBe("Remove");
    await act(async () => (q("job-action-approve") as HTMLButtonElement).click());
    await flush();
    const [url, init] = fetchMock.mock.calls[0] as unknown as [string, RequestInit];
    expect(url).toBe("/jobs/7/approve");
    expect(init.method).toBe("POST");
    expect(onChanged).toHaveBeenCalled();
  });

  it("a failed screening offers Retry only", () => {
    expect(decideActions({ column: "queue", processingStatus: "screening_failed", removalReason: null })).toEqual(["retry"]);
  });
});

const PROV: Provenance = {
  jobId: 7, artifactId: 2, version: 1, lines: [], counts: { traced: 5, reworded: 1, noSource: 0 },
  downloadBlocked: false, score: 88, threshold: 80, pageFillPct: 97, keywordPct: 84,
};

describe("ScorePanel", () => {
  it("unblocked: score, fill, keywords, every line traced, enabled download", () => {
    const onDownload = vi.fn();
    mount(<ScorePanel provenance={PROV} onDownload={onDownload} />);
    expect(text("job-score")).toContain("88");
    expect(text("job-score-line")).toBe("1 page · 97% full · keywords 84%");
    expect(text("job-truth-status")).toContain("Every line traced");
    const btn = q("job-download") as HTMLButtonElement;
    expect(btn.textContent).toBe("Download PDF");
    expect(btn.disabled).toBe(false);
    act(() => btn.click());
    expect(onDownload).toHaveBeenCalledOnce();
  });

  it("blocked: names the lines without a source and disables the download", () => {
    const line = (n: number) => ({
      lineNo: n, section: "EXPERIENCE", text: "x", class: "no_source" as const, sourcePath: null, sourceText: null,
      diff: null, numbersOk: true, keywordsAdded: [], resolution: null,
    });
    mount(<ScorePanel provenance={{ ...PROV, downloadBlocked: true, lines: [line(0), line(1)] }} onDownload={() => {}} />);
    expect(text("job-truth-status")).toContain("2 lines have no source");
    const btn = q("job-download") as HTMLButtonElement;
    expect(btn.textContent).toBe("Download PDF (blocked)");
    expect(btn.disabled).toBe(true);
  });
});

describe("ResumeEditor", () => {
  const route = (put: () => Response) =>
    vi.fn(async (url: string, init?: RequestInit) => {
      if (url.startsWith("/estimate")) return json({ action: "resume_edit", count: 1, usd: 0.012, perItemUsd: 0.012, model: "fake", basis: "typical" });
      if (init?.method === "PUT") return put();
      return new Response("\\documentclass{article}", { status: 200 });
    });

  it("a stale 409 shows the service's sentence and reloads the latest version on request", async () => {
    const stale = "Version 2 exists; your edit is based on version 1.";
    vi.stubGlobal("fetch", route(() => json({ detail: stale, needsConfirm: null, warnings: [] }, 409)));
    mount(<ResumeEditor jobId={7} version={1} onSaved={() => {}} />);
    await act(async () => (q("job-edit-open") as HTMLButtonElement).click());
    await flush();
    const ta = q("job-tex") as HTMLTextAreaElement;
    expect(ta.value).toContain("documentclass");
    expect(text("job-save")).toContain("est. $0.01");
    await act(async () => {
      const set = Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, "value")!.set!;
      set.call(ta, ta.value + " edit");
      ta.dispatchEvent(new Event("input", { bubbles: true }));
    });
    await act(async () => (q("job-save") as HTMLButtonElement).click());
    await flush();
    expect(text("job-conflict-stale")).toContain(stale);
    expect(host!.textContent).toContain("Load the latest version");
    expect(q("job-edit-result")).toBeNull();
  });

  it("a preamble 409 offers the confirmation instead", async () => {
    vi.stubGlobal("fetch", route(() => json({ detail: "The preamble changed.", needsConfirm: "preamble" }, 409)));
    mount(<ResumeEditor jobId={7} version={1} onSaved={() => {}} />);
    await act(async () => (q("job-edit-open") as HTMLButtonElement).click());
    await flush();
    const ta = q("job-tex") as HTMLTextAreaElement;
    await act(async () => {
      Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, "value")!.set!.call(ta, "changed");
      ta.dispatchEvent(new Event("input", { bubbles: true }));
    });
    await act(async () => (q("job-save") as HTMLButtonElement).click());
    await flush();
    expect(text("job-conflict-preamble")).toContain("Keep my preamble and recompile");
    expect(q("job-conflict-stale")).toBeNull();
  });
});
