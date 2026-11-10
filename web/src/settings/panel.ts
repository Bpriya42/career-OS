import type { SettingsOut } from "@shared/types";

/** What SettingsPage hands every panel: the current (edited) values, a setter, and the panel's error sentences. */
export interface PanelProps {
  value: (key: string) => string;
  set: (key: string, v: string) => void;
  errors: string[];
  settings: SettingsOut | null;
}

/** Which panel a service error sentence belongs to, by the settings key it starts with. */
export type PanelId = "models" | "scan" | "targets" | "tier" | "twin" | "developer" | "page";

export function panelOf(sentence: string): PanelId {
  const key = /^([A-Za-z]+)\.([A-Za-z]+)/.exec(sentence)?.[1] ?? "";
  if (["provider", "model", "effort", "spend"].includes(key)) return "models";
  if (key === "scan") return "scan";
  if (["targets", "caps", "followup"].includes(key)) return "targets";
  if (key === "tier") return "tier";
  if (["twin", "ui"].includes(key)) return "twin";
  if (["dev", "obs"].includes(key)) return "developer";
  return "page";
}

/** The service joins its error sentences with a space; split them back apart. */
export function sentences(detail: string): string[] {
  return detail.split(/(?<=\.)\s+/).map((s) => s.trim()).filter(Boolean);
}
