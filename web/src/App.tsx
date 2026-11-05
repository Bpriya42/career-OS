import { useEffect } from "react";
import { SECTION_OF, type Route } from "@shared/routes";
import { useRoute } from "./lib/router";
import { ToastProvider } from "./lib/toast";
import { Placeholder } from "./pages/Placeholder";

export type ThemePref = "system" | "light" | "dark";
const THEME_KEY = "twin.theme";

export function readTheme(): ThemePref {
  try {
    const v = localStorage.getItem(THEME_KEY);
    return v === "light" || v === "dark" ? v : "system";
  } catch {
    return "system";
  }
}

function setAttr(pref: ThemePref): void {
  if (pref === "system") delete document.documentElement.dataset.theme;
  else document.documentElement.dataset.theme = pref;
}

/** Sets or removes <html data-theme> and remembers the choice (WP A7's switch calls this). */
export function applyTheme(pref: ThemePref): void {
  setAttr(pref);
  try {
    if (pref === "system") localStorage.removeItem(THEME_KEY);
    else localStorage.setItem(THEME_KEY, pref);
  } catch {
    /* private window or blocked storage: the choice lasts until reload */
  }
}

export function titleOf(r: Route): string {
  switch (r.name) {
    case "today": return "Today";
    case "jobs": return `Jobs · ${r.tab}`;
    case "job": return `Job ${r.id} · ${r.step}`;
    case "people": return "People";
    case "people-everyone": return "People · everyone";
    case "person": return `Person ${r.id}`;
    case "campaigns": return "Campaigns";
    case "campaign": return `Campaign ${r.id}`;
    case "interviews": return "Interviews";
    case "insights": return "Insights";
    case "memory": return r.path === null ? "Memory" : `Memory · ${r.path}`;
    case "settings": return "Settings";
    case "settings-developer": return "Settings · developer";
    case "not-found": return "Page not found";
  }
}

export function App() {
  const route = useRoute();

  useEffect(() => {
    setAttr(readTheme());
  }, []);

  const section = SECTION_OF[route.name];
  useEffect(() => {
    document.body.dataset.section = section;
    document.title = `${titleOf(route)} · twin`;
  }, [route, section]);

  return (
    <ToastProvider>
      <main className="wrap" data-testid="app-main">
        <Placeholder title={titleOf(route)} />
      </main>
    </ToastProvider>
  );
}
