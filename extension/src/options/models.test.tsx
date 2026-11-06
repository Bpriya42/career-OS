// @vitest-environment jsdom
// Provider/model switcher (plan §10.1a): one click moves both steps to a provider; Save sends one PATCH.
import { act } from "react";
import { createRoot } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { SettingsOut } from "../types";
import { Models, pickModel } from "./Models";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

const settings: SettingsOut = {
  values: {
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
  },
  models: { anthropic: ["claude-haiku-5-5", "claude-opus-5-5"], openai: ["gpt-6-luna", "gpt-6.1-sol", "gpt-6.1-terra"] },
  keys: { anthropic: false, openai: true },
};

describe("pickModel", () => {
  it("keeps a valid choice, else suggests cheap for screening and strong for resume and audit", () => {
    expect(pickModel(settings, "screening", "openai")).toBe("gpt-6-luna");
    expect(pickModel(settings, "resume", "openai")).toBe("gpt-6.1-sol");
    expect(pickModel(settings, "audit", "openai", "gpt-6.1-terra")).toBe("gpt-6.1-terra");
    expect(pickModel(settings, "screening", "anthropic", "gpt-6-luna")).toBe("claude-haiku-5-5");
  });
});

describe("Models", () => {
  let root: ReturnType<typeof createRoot>;
  let host: HTMLDivElement;
  const fetchMock = vi.fn();
  let patched: Record<string, string> | null = null;

  beforeEach(() => {
    vi.stubGlobal("chrome", { storage: { local: { get: async () => ({ port: 4317, token: "t" }) } } });
    vi.stubGlobal("fetch", fetchMock);
    fetchMock.mockImplementation(async (_url: string, init?: RequestInit) => {
      if (init?.method === "PATCH") {
        patched = JSON.parse(String(init.body));
        return new Response(JSON.stringify({ ...settings, values: { ...settings.values, ...patched } }), { status: 200 });
      }
      return new Response(JSON.stringify(settings), { status: 200 });
    });
    host = document.createElement("div");
    document.body.appendChild(host);
    root = createRoot(host);
    patched = null;
  });

  afterEach(() => {
    act(() => root.unmount());
    host.remove();
    vi.unstubAllGlobals();
    fetchMock.mockReset();
  });

  const settle = () => act(async () => void (await new Promise((r) => setTimeout(r, 0))));
  const button = (text: string) => [...host.querySelectorAll("button")].find((b) => b.textContent === text)!;

  it("switches everything to OpenAI in one click and saves all six groups", async () => {
    await act(async () => root.render(<Models />));
    await settle();
    expect(host.textContent).toContain(
      "No API key for the provider chosen for screening, research, kit, resume, audit, outreach",
    );
    await act(async () => button("Use OpenAI for everything").click());
    expect(host.textContent).not.toContain("No API key");
    await act(async () => button("Save models").click());
    await settle();
    expect(patched).toEqual({
      "provider.screening": "openai",
      "model.screening": "gpt-6-luna",
      "effort.screening": "low",
      "provider.research": "openai",
      "model.research": "gpt-6-luna",
      "effort.research": "medium",
      "provider.kit": "openai",
      "model.kit": "gpt-6-luna",
      "effort.kit": "medium",
      "provider.resume": "openai",
      "model.resume": "gpt-6.1-sol",
      "effort.resume": "high",
      "provider.audit": "openai",
      "model.audit": "gpt-6.1-sol",
      "effort.audit": "high",
      "provider.outreach": "openai",
      "model.outreach": "gpt-6-luna",
      "effort.outreach": "low",
    });
    expect(host.textContent).toContain("Saved.");
  });
});
