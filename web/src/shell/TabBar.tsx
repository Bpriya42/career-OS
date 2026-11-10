// Phone bottom tab bar (UI spec §7). CSS shows it at phone width; the header nav is hidden there.
import { useEffect, useState } from "react";
import type { Route, Section } from "@shared/routes";
import { Link } from "../lib/router";
import { NAV_ROUTES, SECTION_LABEL } from "./navModel";
import { Swatch } from "./Swatch";

const TABS = ["today", "jobs", "people", "interviews"] as const;
const MORE: { section: "insights" | "memory" | "settings"; to: Route }[] = [
  { section: "insights", to: NAV_ROUTES.insights },
  { section: "memory", to: NAV_ROUTES.memory },
  { section: "settings", to: { name: "settings" } },
];

export function TabBar({ active }: { active: Section | null }) {
  const [open, setOpen] = useState(false);
  useEffect(() => setOpen(false), [active]);
  const moreActive = active === "insights" || active === "memory" || active === "settings";
  return (
    <>
      <nav className="tabbar" aria-label="Sections" data-testid="shell-tabbar">
        {TABS.map((s) => (
          <Link key={s} to={NAV_ROUTES[s]} aria-current={active === s ? "page" : undefined} data-testid={`tab-${s}`}>
            <Swatch section={s} />
            {SECTION_LABEL[s]}
          </Link>
        ))}
        <button
          type="button"
          aria-haspopup="menu"
          aria-expanded={open}
          aria-current={moreActive ? "page" : undefined}
          data-testid="tab-more"
          onClick={() => setOpen((o) => !o)}
        >
          <span className="sw" style={{ background: "var(--panel)" }} aria-hidden="true" />
          More
        </button>
      </nav>
      {open && (
        <div className="more" role="menu" data-testid="shell-more">
          {MORE.map((m) => (
            <Link key={m.section} to={m.to} role="menuitem" className="more-item" data-testid={`more-${m.section}`} onClick={() => setOpen(false)}>
              <Swatch section={m.section} />
              {SECTION_LABEL[m.section]}
            </Link>
          ))}
        </div>
      )}
    </>
  );
}
