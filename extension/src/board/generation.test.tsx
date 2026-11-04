// @vitest-environment jsdom
// Phase 3 detail view: recommendation (verdict, outlook, badge, first move) and the Kit / Resume tabs.
// The service computes everything; the UI only shows it. Synthetic data ("Acme Robotics").
import { act } from "react";
import { createRoot } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { App } from "./App";
import { job, meta } from "./testData";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

const artifacts = ["kit", "tex", "pdf", "scorecard"].map((kind, i) => ({
  id: i + 1,
  kind,
  version: 1,
  origin: "generated",
  createdAt: "2026-11-03T10:00:00Z",
}));

describe("generation detail tabs", () => {
  let root: ReturnType<typeof createRoot>;
  let host: HTMLDivElement;
  const fetchMock = vi.fn();

  beforeEach(() => {
    vi.stubGlobal("chrome", { storage: { local: { get: async () => ({ port: 4317, token: "t" }) } } });
    vi.stubGlobal("fetch", fetchMock);
    vi.stubGlobal("URL", Object.assign(URL, { createObjectURL: () => "blob:pdf", revokeObjectURL: () => {} }));
    fetchMock.mockImplementation(async (url: string) => {
      const path = url.replace("http://127.0.0.1:4317", "");
      const json = (body: unknown) => new Response(JSON.stringify(body), { status: 200 });
      if (path === "/meta") return json(meta);
      if (path === "/spend") return json({ monthUsd: 0, capUsd: 40, calls: 0 });
      if (path === "/jobs") return json({ jobs: [job] });
      if (path === "/jobs/7") return json({ job, stageEvents: [], contacts: [], artifacts, runs: [] });
      if (path === "/jobs/7/artifacts/kit") return new Response("# Application kit\n\nVerdict: Apply now\n");
      if (path === "/jobs/7/artifacts/scorecard") return new Response("RESUME SCORECARD — Acme Robotics\n");
      if (path === "/jobs/7/artifacts/pdf") return new Response("%PDF-1.5 synthetic");
      return new Response("{}", { status: 404 });
    });
    host = document.createElement("div");
    document.body.appendChild(host);
    root = createRoot(host);
    history.replaceState(null, "", "#job=7");
  });

  afterEach(() => {
    act(() => root.unmount());
    host.remove();
    vi.unstubAllGlobals();
    fetchMock.mockReset();
    history.replaceState(null, "", location.pathname);
  });

  const settle = () => act(async () => void (await new Promise((r) => setTimeout(r, 0))));
  const openTab = async (name: string) => {
    const tab = [...host.querySelectorAll(".tab")].find((t) => t.textContent === name) as HTMLButtonElement;
    await act(async () => tab.click());
    await settle();
    await settle();
  };

  it("Overview shows the verdict, outlook, badge, first move and hook", async () => {
    await act(async () => root.render(<App />));
    await settle();
    const r = host.querySelector(".recommendation")!;
    expect(r.textContent).toContain("Apply now — Capability 100; core work supported.");
    expect(r.textContent).toContain("Outlook: favorable");
    expect(r.querySelector(".badge")?.textContent).toBe("Referral helpful");
    expect(r.textContent).toContain("First move (Big tech or high-profile AI lab): Apply, and pursue a referral");
    expect(r.textContent).toContain("Hiring manager / team lead → Engineers on the team");
    expect(r.textContent).toContain("Your fleet tools need the retrieval work I shipped.");
  });

  it("Kit and Resume tabs show the generated files", async () => {
    await act(async () => root.render(<App />));
    await settle();
    await openTab("Kit");
    expect(host.querySelector(".artifact.kit")?.textContent).toContain("Verdict: Apply now");
    await openTab("Resume");
    expect(host.querySelector("iframe.pdf")?.getAttribute("src")).toBe("blob:pdf");
    expect(host.querySelector(".artifact.scorecard")?.textContent).toContain("RESUME SCORECARD");
    const auth = fetchMock.mock.calls.find(([u]) => String(u).endsWith("/artifacts/pdf"))![1] as RequestInit;
    expect((auth.headers as Record<string, string>).authorization).toBe("Bearer t");
    expect(auth.cache).toBe("no-store");
  });

  it("Download PDF saves the current version as {stem}_Resume.pdf", async () => {
    await act(async () => root.render(<App />));
    await settle();
    await openTab("Resume");
    const link = host.querySelector("a.button") as HTMLAnchorElement;
    expect(link.textContent).toBe("Download PDF");
    expect(link.getAttribute("href")).toBe("blob:pdf");
    expect(link.getAttribute("download")).toBe(`${job.stem}_Resume.pdf`);
  });
});
