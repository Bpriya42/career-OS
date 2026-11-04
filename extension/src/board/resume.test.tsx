// @vitest-environment jsdom
// Phase 4 resume review: banner, editor (Recompile & re-score), preamble confirmation, stale version.
// The service decides everything; the UI sends the edit and shows the result. Synthetic data only.
import { act } from "react";
import { createRoot } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { Job } from "../types";
import { App } from "./App";
import { job as baseJob, meta } from "./testData";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

const TEX = "\\documentclass{article}\n\\begin{document}\nOld line\n\\end{document}\n";

const art = (kind: string, version: number, origin = "generated") => ({
  id: version * 10 + kind.length,
  kind,
  version,
  origin,
  createdAt: "2026-11-04T10:00:00Z",
});

describe("resume review", () => {
  let root: ReturnType<typeof createRoot>;
  let host: HTMLDivElement;
  const fetchMock = vi.fn();
  let job: Job;
  let version: number;
  let putReplies: Response[];
  const puts: unknown[] = [];
  let regenReplies: Response[];
  const regens: unknown[] = [];

  beforeEach(() => {
    job = { ...baseJob };
    version = 1;
    putReplies = [];
    puts.length = 0;
    regenReplies = [];
    regens.length = 0;
    vi.stubGlobal("chrome", { storage: { local: { get: async () => ({ port: 4317, token: "t" }) } } });
    vi.stubGlobal("fetch", fetchMock);
    vi.stubGlobal("URL", Object.assign(URL, { createObjectURL: () => "blob:pdf", revokeObjectURL: () => {} }));
    fetchMock.mockImplementation(async (url: string, init?: RequestInit) => {
      const path = url.replace("http://127.0.0.1:4317", "");
      const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status });
      if (path === "/meta") return json(meta);
      if (path === "/spend") return json({ monthUsd: 0, capUsd: 40, calls: 0 });
      if (path === "/jobs") return json({ jobs: [job] });
      if (path === "/jobs/7") {
        const artifacts = ["kit", "tex", "pdf", "scorecard"].flatMap((k) =>
          Array.from({ length: k === "kit" ? 1 : version }, (_, i) => art(k, i + 1, i ? "manual_edit" : "generated")),
        );
        return json({ job, stageEvents: [], contacts: [], artifacts, runs: [] });
      }
      if (path === "/jobs/7/resume" && init?.method === "PUT") {
        puts.push(JSON.parse(String(init.body)));
        return putReplies.shift()!;
      }
      if (path === "/jobs/7/regenerate" && init?.method === "POST") {
        regens.push(JSON.parse(String(init.body)));
        return regenReplies.shift()!;
      }
      if (path === "/jobs/7/artifacts/tex") return new Response(TEX);
      if (path === "/jobs/7/artifacts/scorecard") return new Response(`RESUME SCORECARD v${version}\n`);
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

  const settle = async () => {
    for (let i = 0; i < 3; i++) await act(async () => void (await new Promise((r) => setTimeout(r, 0))));
  };
  const button = (text: string) =>
    [...host.querySelectorAll("button")].find((b) => b.textContent?.startsWith(text)) as HTMLButtonElement;
  const click = async (text: string) => {
    await act(async () => button(text).click());
    await settle();
  };
  const openResume = async () => {
    await act(async () => root.render(<App />));
    await settle();
    const tab = [...host.querySelectorAll(".tab")].find((t) => t.textContent === "Resume") as HTMLButtonElement;
    await act(async () => tab.click());
    await settle();
  };
  const type = async (value: string) => {
    const area = host.querySelector("textarea.tex-editor") as HTMLTextAreaElement;
    const setter = Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, "value")!.set!;
    await act(async () => {
      setter.call(area, value);
      area.dispatchEvent(new Event("input", { bubbles: true }));
    });
  };
  const edited = TEX.replace("Old line", "New line");
  const success = (total: number, banner: string | null) =>
    new Response(
      JSON.stringify({
        version: 2,
        compile: { ok: true, pages: 1, fill: 0.958, overflow: false, bottomWhitespaceIn: 0.43 },
        scorecard: {
          version: 2,
          total,
          threshold: 85,
          truthfulness: "PASS",
          banner,
          rows: { ats: 20, evidence: 18, impact: 14, relevance: 14, verbs: 9, format: 10 },
        },
        warnings: ["entry with 6 bullets (allowed 2–5)"],
        failures: [],
      }),
    );

  it("Recompile & re-score sends the edit with its base version and shows the new score", async () => {
    await openResume();
    await click("Edit LaTeX");
    expect((host.querySelector("textarea.tex-editor") as HTMLTextAreaElement).value).toBe(TEX);
    expect(button("Recompile & re-score").disabled).toBe(true); // nothing changed yet
    await type(edited);
    putReplies.push(success(83, "Edited resume: 83/100 — below 85"));
    job = { ...job, statusDetail: "Edited resume: 83/100 — below 85" };
    version = 2;
    await click("Recompile & re-score");
    expect(puts).toEqual([{ tex: edited, baseVersion: 1, confirmPreamble: false }]);
    expect(host.querySelector(".edit-result")?.textContent).toContain("Version 2: 83/100, truthfulness PASS");
    expect(host.querySelector(".edit-result")?.textContent).toContain("Edited resume: 83/100 — below 85");
    expect(host.textContent).toContain("entry with 6 bullets (allowed 2–5)");
    // the detail reloads: the red banner, the new scorecard and the new PDF version
    expect(host.querySelector(".notice.banner")?.textContent).toBe("Edited resume: 83/100 — below 85");
    expect(host.querySelector(".artifact.scorecard")?.textContent).toContain("RESUME SCORECARD v2");
    expect(host.textContent).toContain("version 2");
    const pdfFetches = fetchMock.mock.calls.filter(([u]) => String(u).endsWith("/artifacts/pdf"));
    expect(pdfFetches.length).toBe(2); // refetched after the edit: the download is the latest version
  });

  it("a preamble difference asks before recompiling with confirmPreamble", async () => {
    await openResume();
    await click("Edit LaTeX");
    await type(edited);
    putReplies.push(
      new Response(
        JSON.stringify({
          detail: "The preamble differs from the template (fonts, margins or macros). Confirm to keep yours.",
          needsConfirm: "preamble",
          warnings: ["preamble differs from the template"],
        }),
        { status: 409 },
      ),
      success(90, null),
    );
    await click("Recompile & re-score");
    expect(host.querySelector(".confirm-preamble")?.textContent).toContain("The preamble differs from the template");
    expect(host.querySelector(".edit-result")).toBeNull();
    await click("Keep my preamble and recompile");
    expect(puts).toEqual([
      { tex: edited, baseVersion: 1, confirmPreamble: false },
      { tex: edited, baseVersion: 1, confirmPreamble: true },
    ]);
    expect(host.querySelector(".edit-result")?.textContent).toContain("Version 2: 90/100");
  });

  it("a stale version offers to load the latest one", async () => {
    await openResume();
    await click("Edit LaTeX");
    await type(edited);
    putReplies.push(new Response(JSON.stringify({ detail: "resume changed since version 1; reload" }), { status: 409 }));
    await click("Recompile & re-score");
    expect(host.querySelector(".stale")?.textContent).toContain("resume changed since version 1; reload");
    await click("Load the latest version");
    expect((host.querySelector("textarea.tex-editor") as HTMLTextAreaElement).value).toBe(TEX);
  });

  it("a compile error is shown and nothing else changes", async () => {
    await openResume();
    await click("Edit LaTeX");
    await type(edited);
    putReplies.push(
      new Response(JSON.stringify({ detail: "LaTeX did not compile: ! Undefined control sequence." }), { status: 422 }),
    );
    await click("Recompile & re-score");
    expect(host.querySelector(".editor .notice.error")?.textContent).toBe(
      "LaTeX did not compile: ! Undefined control sequence.",
    );
    expect((host.querySelector("textarea.tex-editor") as HTMLTextAreaElement).value).toBe(edited);
  });

  const queued = () =>
    new Response(JSON.stringify({ job: { ...job, column: "queue", processingStatus: "awaiting_generation" } }));
  const needsConfirm = () =>
    new Response(
      JSON.stringify({
        detail: "Version 2 is your manual edit. Regenerating replaces it as the current resume; your edit stays in the version history.",
        needsConfirm: true,
      }),
      { status: 409 },
    );

  it("FR-15: regenerating over a manual edit asks first and sends confirmOverwrite only on an explicit click", async () => {
    version = 2; // v2 is a manual edit
    await openResume();
    regenReplies.push(needsConfirm());
    await click("Regenerate whole resume");
    expect(regens).toEqual([{ scope: "all", confirmOverwrite: false }]);
    expect(host.querySelector(".confirm-overwrite")?.textContent).toContain("Version 2 is your manual edit");
    await click("Keep my edit"); // cancel: nothing else is sent
    expect(regens.length).toBe(1);
    expect(host.querySelector(".confirm-overwrite")).toBeNull();

    regenReplies.push(needsConfirm(), queued());
    const select = host.querySelector(".regenerate select") as HTMLSelectElement;
    await act(async () => {
      select.value = "SKILLS";
      select.dispatchEvent(new Event("change", { bubbles: true }));
    });
    await click("Regenerate section");
    job = { ...job, column: "queue", processingStatus: "awaiting_generation" };
    await click("Replace my edit");
    expect(regens).toEqual([
      { scope: "all", confirmOverwrite: false },
      { scope: "section", section: "SKILLS", confirmOverwrite: false },
      { scope: "section", section: "SKILLS", confirmOverwrite: true },
    ]);
    expect(host.querySelector(".confirm-overwrite")).toBeNull();
    expect(host.querySelector(".regenerate")).toBeNull(); // generating: no second request from this view
  });

  it("regenerating a generated resume needs no confirmation", async () => {
    await openResume();
    regenReplies.push(queued());
    await click("Regenerate whole resume");
    expect(regens).toEqual([{ scope: "all", confirmOverwrite: false }]);
    expect(host.querySelector(".confirm-overwrite")).toBeNull();
  });
});
