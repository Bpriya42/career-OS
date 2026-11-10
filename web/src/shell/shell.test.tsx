// WP A7: StatusStrip, ThemeSwitch, TabBar, Hood, ModelsPanel.
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { OFFLINE_MESSAGE } from "@shared/http";
import type { SettingsOut, Spend, StatusOut } from "@shared/types";
import { SettingsProvider } from "../lib/settings";
import { ModelsPanel } from "../settings/ModelsPanel";
import type { PanelProps } from "../settings/panel";
import { Hood } from "../ui/Hood";
import { StatusStrip } from "./StatusStrip";
import { TabBar } from "./TabBar";
import { ThemeSwitch } from "./ThemeSwitch";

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
const json = (b: unknown, status = 200) => new Response(JSON.stringify(b), { status });
const text = (h: HTMLElement, id: string) => h.querySelector(`[data-testid=${id}]`)?.textContent ?? null;

const STATUS = {
  agent: { state: "idle", detail: null },
  spend: { monthUsd: 3.1, capUsd: 15 },
  scan: { lastAt: null, nextAt: null, running: false },
  nothingSent: true,
} satisfies StatusOut;

const SETTINGS = {
  values: {
    "provider.screening": "fake", "model.screening": "fake", "effort.screening": "low",
    "provider.research": "fake", "model.research": "fake", "effort.research": "low",
    "provider.kit": "fake", "model.kit": "fake", "effort.kit": "low",
    "provider.resume": "fake", "model.resume": "fake", "effort.resume": "low",
    "provider.audit": "fake", "model.audit": "fake", "effort.audit": "low",
    "provider.outreach": "fake", "model.outreach": "fake", "effort.outreach": "low",
    "spend.monthlyCapUsd": "15", "ui.underTheHood": "false",
  },
  models: { anthropic: ["claude-haiku-5-5"], openai: ["gpt-x"], ...{ fake: ["fake"] } }, // fake only with CAREER_OS_ALLOW_FAKE=1
  keys: { anthropic: false, openai: false },
} satisfies SettingsOut;

const SPEND = { monthUsd: 3.1, capUsd: 15, calls: 4, byStep: [] } satisfies Spend;

beforeEach(() => {
  localStorage.clear();
  delete document.documentElement.dataset.theme;
});
afterEach(() => {
  act(() => root?.unmount());
  host?.remove();
  root = host = null;
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

describe("StatusStrip", () => {
  it("shows agent, spend and the nothing-sent promise", async () => {
    vi.stubGlobal("fetch", vi.fn().mockImplementation(async () => json(STATUS)));
    const h = mount(<StatusStrip />);
    await flush();
    expect(text(h, "status-agent")).toBe("Agent idle");
    expect(text(h, "status-spend")).toBe("AI spend $3.10 / $15 this month");
    expect(text(h, "status-nothing-sent")).toBe("Nothing sent · nothing submitted");
  });

  it("uses the building detail, and a warning tone at the cap", async () => {
    const s = { ...STATUS, agent: { state: "building", detail: "Building resume · Globex" }, spend: { monthUsd: 15, capUsd: 15 } } satisfies StatusOut;
    vi.stubGlobal("fetch", vi.fn().mockImplementation(async () => json(s)));
    const h = mount(<StatusStrip />);
    await flush();
    expect(text(h, "status-agent")).toBe("Building resume · Globex");
    expect(h.querySelector("[data-testid=status-spend]")!.className).toContain("c-warn");
  });

  it("falls back to the plain building text", async () => {
    const s = { ...STATUS, agent: { state: "building", detail: null } } satisfies StatusOut;
    vi.stubGlobal("fetch", vi.fn().mockImplementation(async () => json(s)));
    const h = mount(<StatusStrip />);
    await flush();
    expect(text(h, "status-agent")).toBe("Building resume…");
  });

  it("shows the offline message in warning tone when the service is down", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("down")));
    const h = mount(<StatusStrip />);
    await flush();
    const strip = h.querySelector("[data-testid=shell-status]")!;
    expect(strip.textContent).toBe(OFFLINE_MESSAGE);
    expect(strip.querySelector(".c-warn")).not.toBeNull();
  });

  it("polls every 5 seconds", async () => {
    vi.useFakeTimers();
    const f = vi.fn().mockImplementation(async () => json(STATUS));
    vi.stubGlobal("fetch", f);
    mount(<StatusStrip />);
    await act(async () => { await vi.advanceTimersByTimeAsync(0); });
    expect(f).toHaveBeenCalledTimes(1);
    await act(async () => { await vi.advanceTimersByTimeAsync(5000); });
    expect(f).toHaveBeenCalledTimes(2);
  });
});

describe("ThemeSwitch", () => {
  const press = (h: HTMLElement, p: string) => act(() => (h.querySelector(`[data-testid=shell-theme-${p}]`) as HTMLElement).click());

  it("Dark sets data-theme and stores it; System removes both", () => {
    const h = mount(<ThemeSwitch />);
    press(h, "dark");
    expect(document.documentElement.dataset.theme).toBe("dark");
    expect(localStorage.getItem("twin.theme")).toBe("dark");
    expect(h.querySelector("[data-testid=shell-theme-dark]")!.getAttribute("aria-pressed")).toBe("true");
    press(h, "system");
    expect(document.documentElement.dataset.theme).toBeUndefined();
    expect(localStorage.getItem("twin.theme")).toBeNull();
    expect(h.querySelector("[data-testid=shell-theme-system]")!.getAttribute("aria-pressed")).toBe("true");
  });

  it("starts on the stored choice", () => {
    localStorage.setItem("twin.theme", "light");
    const h = mount(<ThemeSwitch />);
    expect(h.querySelector("[data-testid=shell-theme-light]")!.getAttribute("aria-pressed")).toBe("true");
  });

  it("still works when storage throws", () => {
    vi.stubGlobal("localStorage", { getItem: () => { throw new Error("x"); }, setItem: () => { throw new Error("x"); }, removeItem: () => { throw new Error("x"); } });
    const h = mount(<ThemeSwitch />);
    expect(() => press(h, "dark")).not.toThrow();
    expect(document.documentElement.dataset.theme).toBe("dark");
  });
});

describe("TabBar", () => {
  it("has four tabs plus More, and More opens Insights, Memory and Settings", () => {
    const h = mount(<TabBar active="insights" />);
    expect(h.querySelectorAll("[data-testid^=tab-]").length).toBe(5);
    expect(h.querySelector("[data-testid=tab-more]")!.getAttribute("aria-current")).toBe("page");
    act(() => (h.querySelector("[data-testid=tab-more]") as HTMLElement).click());
    expect([...h.querySelectorAll("[role=menuitem]")].map((e) => e.textContent)).toEqual(["Insights", "Memory", "Settings"]);
  });
});

describe("Hood", () => {
  const withSettings = (hood: string) =>
    vi.stubGlobal("fetch", vi.fn().mockImplementation(async () => json({ ...SETTINGS, values: { ...SETTINGS.values, "ui.underTheHood": hood } })));

  it("is hidden when ui.underTheHood is false", async () => {
    withSettings("false");
    const h = mount(<SettingsProvider><Hood text="scan.mjs" /></SettingsProvider>);
    await flush();
    expect(h.querySelector("[data-testid=hood]")).toBeNull();
  });

  it("shows the label when ui.underTheHood is true", async () => {
    withSettings("true");
    const h = mount(<SettingsProvider><Hood text="scan.mjs" /></SettingsProvider>);
    await flush();
    expect(text(h, "hood")).toBe("under the hood: scan.mjs");
  });
});

describe("ModelsPanel", () => {
  function props(over: Partial<PanelProps> = {}): PanelProps {
    return { value: (k) => SETTINGS.values[k as keyof typeof SETTINGS.values] ?? "", set: () => {}, errors: [], settings: SETTINGS, ...over };
  }

  it("renders the six group rows and the cap line", async () => {
    vi.stubGlobal("fetch", vi.fn().mockImplementation(async () => json(SPEND)));
    const h = mount(<ModelsPanel {...props()} />);
    await flush();
    const rows = [...h.querySelectorAll("[data-testid^=models-row-]")];
    expect(rows.map((r) => r.querySelector("b")!.textContent)).toEqual([
      "Screening", "Company research", "Application kit", "Resume writing", "Truth audit", "Outreach and answers",
    ]);
    expect(h.textContent).toContain("Generation stops, and says so, when the cap is reached.");
    expect(text(h, "models-month-spend")).toContain("$3.10");
  });

  it("lists models of the chosen provider and switches the model with the provider", async () => {
    vi.stubGlobal("fetch", vi.fn().mockImplementation(async () => json(SPEND)));
    const set = vi.fn();
    const h = mount(<ModelsPanel {...props({ set })} />);
    await flush();
    const model = h.querySelector("[data-testid=models-model-resume]") as HTMLSelectElement;
    expect([...model.options].map((o) => o.value)).toEqual(["fake"]);
    const provider = h.querySelector("[data-testid=models-provider-resume]") as HTMLSelectElement;
    expect([...provider.options].map((o) => o.value)).toEqual(["anthropic", "openai", "fake"]);
    // React tracks the value setter: use the native one so onChange fires.
    act(() => {
      Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, "value")!.set!.call(provider, "openai");
      provider.dispatchEvent(new Event("change", { bubbles: true }));
    });
    expect(set).toHaveBeenCalledWith("provider.resume", "openai");
    expect(set).toHaveBeenCalledWith("model.resume", "gpt-x");
  });

  it("shows error sentences under the panel", async () => {
    vi.stubGlobal("fetch", vi.fn().mockImplementation(async () => json(SPEND)));
    const h = mount(<ModelsPanel {...props({ errors: ["spend.monthlyCapUsd must be 0 or more."] })} />);
    await flush();
    expect(text(h, "settings-errors")).toBe("spend.monthlyCapUsd must be 0 or more.");
  });
});
