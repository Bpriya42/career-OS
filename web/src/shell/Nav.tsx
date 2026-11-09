import type { Section } from "@shared/routes";
import { Link } from "../lib/router";
import { NAV_ROUTES, SECTION_LABEL, SECTIONS } from "./navModel";
import { Swatch } from "./Swatch";

export function Nav({ active }: { active: Section | null }) {
  return (
    <nav className="nav" aria-label="Main" data-testid="shell-nav">
      {SECTIONS.map((s) => (
        <Link key={s} to={NAV_ROUTES[s]} aria-current={active === s ? "page" : undefined} data-testid={`nav-${s}`}>
          <Swatch section={s} />
          {SECTION_LABEL[s]}
        </Link>
      ))}
    </nav>
  );
}
