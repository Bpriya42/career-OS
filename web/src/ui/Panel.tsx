import type { HTMLAttributes } from "react";

export function Panel({ attn, className, ...rest }: HTMLAttributes<HTMLElement> & { attn?: boolean }) {
  return <section {...rest} className={["panel", attn ? "attn" : "", className ?? ""].filter(Boolean).join(" ")} />;
}
