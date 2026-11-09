// Theme preference: <html data-theme> + localStorage["twin.theme"] (UX-D17). System removes the attribute.
export type ThemePref = "system" | "light" | "dark";
export const THEME_KEY = "twin.theme";

export function readTheme(): ThemePref {
  try {
    const v = localStorage.getItem(THEME_KEY);
    return v === "light" || v === "dark" ? v : "system";
  } catch {
    return "system";
  }
}

export function setThemeAttr(pref: ThemePref): void {
  if (pref === "system") delete document.documentElement.dataset.theme;
  else document.documentElement.dataset.theme = pref;
}

/** Sets or removes <html data-theme> and remembers the choice. */
export function applyTheme(pref: ThemePref): void {
  setThemeAttr(pref);
  try {
    if (pref === "system") localStorage.removeItem(THEME_KEY);
    else localStorage.setItem(THEME_KEY, pref);
  } catch {
    /* private window or blocked storage: the choice lasts until reload */
  }
}
