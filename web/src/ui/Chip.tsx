import type { HTMLAttributes } from "react";

export type ChipTone = "neutral" | "ok" | "warn" | "camp" | "bad";

export function Chip({ tone = "neutral", className, ...rest }: HTMLAttributes<HTMLSpanElement> & { tone?: ChipTone }) {
  const t = tone === "neutral" ? "" : `c-${tone}`;
  return <span {...rest} className={["chip", t, className ?? ""].filter(Boolean).join(" ")} />;
}
