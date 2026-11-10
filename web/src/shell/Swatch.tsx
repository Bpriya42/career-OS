import type { Section } from "@shared/routes";
import { SECTION_COLOUR } from "./navModel";

export function Swatch({ section }: { section: Section }) {
  return <span className="sw" style={{ background: `var(--hl-${SECTION_COLOUR[section]})` }} aria-hidden="true" />;
}
