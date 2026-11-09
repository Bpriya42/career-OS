import type { Section } from "@shared/routes";
import { Link } from "../lib/router";
import { Nav } from "./Nav";
import { StatusStrip } from "./StatusStrip";
import { ThemeSwitch } from "./ThemeSwitch";
import "./shell.css";

export function Header({ active }: { active: Section | null }) {
  return (
    <header className="top" data-testid="shell-header">
      <div className="wrap topin">
        <Link to={{ name: "today" }} className="logo" aria-label="twin, go to Today"><span>twin</span></Link>
        <Nav active={active} />
        <div className="tools">
          <Link to={{ name: "settings" }} className="btn settings-btn" data-testid="header-settings">Settings</Link>
        </div>
      </div>
      <div className="wrap subbar">
        <StatusStrip />
        <div className="tools2"><ThemeSwitch /></div>
      </div>
    </header>
  );
}
