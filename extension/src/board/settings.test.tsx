// @vitest-environment jsdom
// Settings page (plan §12.6, brief §7.8): /health status, thresholds + spend cap via PATCH /settings with the
// service's own error sentence, spend by step and model, and the paused banner on the board.
import { act } from "react";
import { createRoot } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { Health, SettingsOut, Spend } from "../types";
import { Settings } from "./Settings";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

const values = {
  "fit.passCutoff": "75",
  "fit.reviewBandFloor": "55",
  "resume.sendThreshold": "85",
  "verdict.freshPostingHours": "24",
  "spend.monthlyCapUsd": "0",
  "provider.screening": "anthropic",
  "model.screening": "claude-haiku-5-5",
  "effort.screening": "low",
  "provider.research": "anthropic",
  "model.research": "claude-haiku-5-5",
  "effort.research": "medium",
  "provider.kit": "anthropic",
  "model.kit": "claude-haiku-5-5",
  "effort.kit": "medium",
  "provider.resume": "anthropic",
  "model.resume": "claude-opus-5-5",
  "effort.resume": "high",
  "provider.audit": "anthropic",
  "model.audit": "claude-opus-5-5",
  "effort.audit": "high",
  "provider.outreach": "anthropic",
  "model.outreach": "claude-haiku-5-5",
  "effort.outreach": "low",
};
const settings: SettingsOut = {
  values,
  models: { anthropic: ["claude-haiku-5-5", "claude-opus-5-5"], openai: ["gpt-6-luna"] },
  keys: { anthropic: true, openai: false },
};
const health: Health = {
  ok: true,
  profile: "ok",
  latex: "not found",
  apiKey: true,
  openaiKey: false,
  rules: "ok",
  twin: { ok: true, root: "(synthetic)", gitRepo: true, detail: "ok" },
  node: { ok: false, version: null },
  careerOps: { ok: false, commit: null, nodeModules: false, playwright: false },
  web: { built: false },
};
const spend: Spend = {
  monthUsd: 0.4321,
  capUsd: 40,
  calls: 3,
  byStep: [
    { step: "research", provider: "anthropic", model: "claude-opus-5-5", calls: 1, usd: 0.41 },
    { step: "screening", provider: "anthropic", model: "claude-haiku-5-5", calls: 2, usd: 0.0221 },
  ],
};

describe("Settings", () => {
  let root: ReturnType<typeof createRoot>;
  let host: HTMLDivElement;
  const fetchMock = vi.fn();
  let patches: Record<string, string>[] = [];
  let reply: () => Response;

  beforeEach(() => {
    vi.stubGlobal("chrome", { storage: { local: { get: async () => ({ port: 4317, token: "t" }) } } });
    vi.stubGlobal("fetch", fetchMock);
    patches = [];
    reply = () => new Response(JSON.stringify({ ...settings, resumed: 2 }), { status: 200 });
    fetchMock.mockImplementation(async (url: string, init?: RequestInit) => {
      const path = url.replace("http://127.0.0.1:4317", "");
      if (path === "/health") return new Response(JSON.stringify(health), { status: 200 });
      if (init?.method === "PATCH") {
        patches.push(JSON.parse(String(init.body)));
        return reply();
      }
      return new Response(JSON.stringify(settings), { status: 200 });
    });
    host = document.createElement("div");
    document.body.appendChild(host);
    root = createRoot(host);
  });

  afterEach(() => {
    act(() => root.unmount());
    host.remove();
    vi.unstubAllGlobals();
    fetchMock.mockReset();
  });

  const flush = () => act(async () => await new Promise((r) => setTimeout(r, 0)));
  const render = async () => {
    await act(async () => root.render(<Settings spend={spend} onChanged={() => {}} />));
    await flush();
  };
  const type = async (key: string, v: string) => {
    const input = host.querySelector<HTMLInputElement>(`input[aria-label="${key}"]`)!;
    await act(async () => {
      Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")!.set!.call(input, v);
      input.dispatchEvent(new Event("input", { bubbles: true }));
    });
  };
  const click = async (text: string) => {
    const b = [...host.querySelectorAll("button")].find((x) => x.textContent === text)!;
    await act(async () => b.click());
    await flush();
  };

  it("shows profile, LaTeX and API-key status from /health", async () => {
    await render();
    const t = host.querySelector("[data-testid=health]")!.textContent!;
    expect(t).toContain("Profileok");
    expect(t).toContain("LaTeXnot found");
    expect(t).toContain("Anthropic API keyset");
  });

  it("saves only changed values and says how many paused jobs resumed", async () => {
    await render();
    expect(host.querySelector<HTMLInputElement>('input[aria-label="fit.passCutoff"]')!.value).toBe("75");
    await type("spend.monthlyCapUsd", "25");
    await click("Save thresholds");
    expect(patches).toEqual([{ "spend.monthlyCapUsd": "25" }]);
    expect(host.textContent).toContain("Saved. The next run uses these values. 2 jobs paused by the cap resumed.");
  });

  it("shows the service's sentence when a value is invalid", async () => {
    reply = () =>
      new Response(JSON.stringify({ detail: "fit.reviewBandFloor must be below fit.passCutoff, both 0–100." }), {
        status: 422,
      });
    await render();
    await type("fit.reviewBandFloor", "80");
    await click("Save thresholds");
    expect(host.querySelector("[role=status]")!.textContent).toBe(
      "fit.reviewBandFloor must be below fit.passCutoff, both 0–100.",
    );
  });

  it("lists month-to-date spend by step and model", async () => {
    await render();
    const rows = [...host.querySelectorAll("[data-testid=spend] tbody tr")].map((r) =>
      [...r.querySelectorAll("td")].map((c) => c.textContent),
    );
    expect(rows).toEqual([
      ["research", "claude-opus-5-5", "1", "$0.41"],
      ["screening", "claude-haiku-5-5", "2", "$0.02"],
    ]);
    expect(host.textContent).toContain("$0.43 of $40.00 cap · 3 model calls");
  });
});

describe("board with the cap reached", () => {
  it("shows why runs are paused and links to Settings", async () => {
    const { App } = await import("./App");
    const meta = {
      columns: ["queue"],
      labels: { queue: "Queue" },
      transitions: { queue: [] },
      closableFrom: [],
      closedOutcomes: {},
      rejectionOutcomes: {},
      rejectionFrom: {},
      thresholds: {},
    };
    vi.stubGlobal("chrome", { storage: { local: { get: async () => ({ port: 4317, token: "t" }) } } });
    vi.stubGlobal(
      "fetch",
      vi.fn(async (url: string) => {
        const path = url.replace("http://127.0.0.1:4317", "");
        const replies: Record<string, unknown> = {
          "/meta": meta,
          "/jobs": { jobs: [] },
          "/settings": settings,
          "/health": health,
          "/spend": { monthUsd: 0, capUsd: 0, calls: 0, byStep: [] },
        };
        const body = replies[path];
        return new Response(JSON.stringify(body), { status: 200 });
      }),
    );
    const host = document.createElement("div");
    document.body.appendChild(host);
    const root = createRoot(host);
    await act(async () => root.render(<App />));
    await act(async () => await new Promise((r) => setTimeout(r, 0)));
    expect(host.textContent).toContain("Spend cap reached: $0.00 of $0.00 this month. New model runs are paused");
    const open = [...host.querySelectorAll("button")].find((b) => b.textContent === "Open Settings")!;
    await act(async () => open.click());
    await act(async () => await new Promise((r) => setTimeout(r, 0)));
    expect(location.hash).toBe("#settings");
    expect(host.textContent).toContain("Thresholds and spend cap");
    act(() => root.unmount());
    host.remove();
    vi.unstubAllGlobals();
    history.replaceState(null, "", location.pathname);
  });
});
