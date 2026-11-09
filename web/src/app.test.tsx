// App shell pieces: placeholder routing, theme persistence, Link, toast, useApi.
import { act, useState } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { App } from "./App";
import { applyTheme, readTheme } from "./shell/theme";
import { Link, navigate } from "./lib/router";
import { ToastProvider, TOAST_MS, useToast } from "./lib/toast";
import { useApi } from "./lib/useApi";

let root: Root | null = null;
let host: HTMLElement | null = null;
function mount(el: React.ReactElement): HTMLElement {
  host = document.createElement("div");
  document.body.appendChild(host);
  root = createRoot(host);
  act(() => root!.render(el));
  return host;
}
beforeEach(() => {
  localStorage.clear();
  delete document.documentElement.dataset.theme;
  delete document.body.dataset.section;
  window.history.replaceState(null, "", "/app/today");
});
afterEach(() => {
  act(() => root?.unmount());
  host?.remove();
  root = host = null;
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

describe("App", () => {
  it("shows the placeholder for /app/jobs/12/prepare and sets the section", () => {
    window.history.replaceState(null, "", "/app/jobs/12/prepare");
    const h = mount(<App />);
    expect(h.querySelector("[data-testid=ui-skeleton], [data-testid=job-page], [data-testid=job-error]")).not.toBeNull(); // WP A11: the real job page loads (was a placeholder h1)
    expect(document.body.dataset.section).toBe("jobs");
  });

  it("follows navigation without reloading", () => {
    const h = mount(<App />);
    expect(h.querySelector("h1")!.textContent).toBe("Today");
    act(() => navigate({ name: "memory", path: null }));
    expect(h.querySelector("h1")!.textContent).toBe("Memory");
    expect(document.body.dataset.section).toBe("memory");
  });

  it("applies the stored theme on mount", () => {
    localStorage.setItem("twin.theme", "dark");
    mount(<App />);
    expect(document.documentElement.dataset.theme).toBe("dark");
  });

  it("applyTheme stores and clears the choice", () => {
    applyTheme("light");
    expect(readTheme()).toBe("light");
    expect(document.documentElement.dataset.theme).toBe("light");
    applyTheme("system");
    expect(readTheme()).toBe("system");
    expect(document.documentElement.dataset.theme).toBeUndefined();
    expect(localStorage.getItem("twin.theme")).toBeNull();
  });

  it("survives storage that throws", () => {
    vi.stubGlobal("localStorage", { getItem: () => { throw new Error("blocked"); }, setItem: () => { throw new Error("blocked"); }, removeItem: () => { throw new Error("blocked"); } });
    expect(readTheme()).toBe("system");
    expect(() => applyTheme("dark")).not.toThrow();
    expect(document.documentElement.dataset.theme).toBe("dark");
  });
});

describe("Link", () => {
  it("navigates with the History API and keeps a real href", () => {
    const h = mount(<><Link to={{ name: "interviews" }} data-testid="l">Go</Link><App /></>);
    const a = h.querySelector("a")!;
    expect(a.getAttribute("href")).toBe("/app/interviews");
    act(() => a.dispatchEvent(new MouseEvent("click", { bubbles: true, cancelable: true, button: 0 })));
    expect(window.location.pathname).toBe("/app/interviews");
    expect(h.querySelector("h1")!.textContent).toBe("Interviews");
  });
});

describe("toast", () => {
  it("shows for 2.4 s then goes", () => {
    vi.useFakeTimers();
    function Btn() {
      const toast = useToast();
      return <button onClick={() => toast("Moved to Applied", "jobs")}>t</button>;
    }
    const h = mount(<ToastProvider><Btn /></ToastProvider>);
    act(() => h.querySelector("button")!.click());
    const t = h.querySelector("[data-testid=toast]")!;
    expect(t.textContent).toBe("Moved to Applied");
    expect(t.getAttribute("data-section")).toBe("jobs");
    act(() => { vi.advanceTimersByTime(TOAST_MS + 10); });
    expect(h.querySelector("[data-testid=toast]")).toBeNull();
  });
});

describe("useApi", () => {
  function Probe({ path }: { path: string | null }) {
    const { data, error, loading, reload } = useApi<{ n: number }>(path);
    const [done, setDone] = useState(false);
    return (
      <div>
        <span data-testid="s">{loading ? "loading" : error ? `error:${error}` : `n=${data?.n ?? "none"}`}</span>
        <button onClick={() => void reload().then(() => setDone(true))}>r</button>
        <span data-testid="d">{String(done)}</span>
      </div>
    );
  }
  const ok = (n: number) => new Response(JSON.stringify({ n }), { status: 200 });
  const flush = () => act(async () => { await new Promise((r) => setTimeout(r, 0)); });

  it("loads, reloads, and keeps old data when a reload fails", async () => {
    const f = vi.fn().mockResolvedValueOnce(ok(1)).mockResolvedValueOnce(ok(2)).mockResolvedValueOnce(new Response(JSON.stringify({ detail: "Down" }), { status: 500 }));
    vi.stubGlobal("fetch", f);
    const h = mount(<Probe path="/x" />);
    expect(h.querySelector("[data-testid=s]")!.textContent).toBe("loading");
    await flush();
    expect(h.querySelector("[data-testid=s]")!.textContent).toBe("n=1");
    await act(async () => { h.querySelector("button")!.click(); await new Promise((r) => setTimeout(r, 0)); });
    expect(h.querySelector("[data-testid=s]")!.textContent).toBe("n=2");
    expect(h.querySelector("[data-testid=d]")!.textContent).toBe("true");
    await act(async () => { h.querySelector("button")!.click(); await new Promise((r) => setTimeout(r, 0)); });
    expect(h.querySelector("[data-testid=s]")!.textContent).toBe("error:Down");
  });

  it("does nothing for a null path", async () => {
    const f = vi.fn();
    vi.stubGlobal("fetch", f);
    const h = mount(<Probe path={null} />);
    await flush();
    expect(f).not.toHaveBeenCalled();
    expect(h.querySelector("[data-testid=s]")!.textContent).toBe("n=none");
  });

  it("polls, but not while the tab is hidden", async () => {
    vi.useFakeTimers();
    const f = vi.fn().mockImplementation(async () => ok(1));
    vi.stubGlobal("fetch", f);
    function Poller() { useApi<{ n: number }>("/p", { pollMs: 1000 }); return null; }
    mount(<Poller />);
    await act(async () => { await vi.advanceTimersByTimeAsync(0); });
    expect(f).toHaveBeenCalledTimes(1);
    await act(async () => { await vi.advanceTimersByTimeAsync(1000); });
    expect(f).toHaveBeenCalledTimes(2);
    Object.defineProperty(document, "hidden", { configurable: true, get: () => true });
    await act(async () => { await vi.advanceTimersByTimeAsync(3000); });
    expect(f).toHaveBeenCalledTimes(2);
    Object.defineProperty(document, "hidden", { configurable: true, get: () => false });
  });
});
