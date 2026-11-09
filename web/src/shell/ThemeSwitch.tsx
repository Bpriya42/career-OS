import { useState } from "react";
import { applyTheme, readTheme, type ThemePref } from "./theme";

const OPTIONS: { pref: ThemePref; label: string; title?: string }[] = [
  { pref: "system", label: "System", title: "Follow your device setting" },
  { pref: "light", label: "Light" },
  { pref: "dark", label: "Dark" },
];

export function ThemeSwitch() {
  const [pref, setPref] = useState<ThemePref>(readTheme);
  const choose = (p: ThemePref) => {
    applyTheme(p);
    setPref(p);
  };
  return (
    <div className="seg seg3" role="group" aria-label="Theme" data-testid="shell-theme">
      {OPTIONS.map((o) => (
        <button
          key={o.pref}
          type="button"
          title={o.title}
          aria-pressed={pref === o.pref}
          data-testid={`shell-theme-${o.pref}`}
          onClick={() => choose(o.pref)}
        >
          {o.label}
        </button>
      ))}
    </div>
  );
}
