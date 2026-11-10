import type { HTMLAttributes } from "react";

/** The Today list tags: INTERVIEW, REPLY, APPLY, CAMPAIGN, SCAN. Anything else renders as a plain tag. */
const CLASS: Record<string, string> = {
  interview: "t-interview", reply: "t-reply", apply: "t-apply", campaign: "t-campaign", scan: "t-scan",
};

export function Tag({ type = "plain", className, ...rest }: HTMLAttributes<HTMLSpanElement> & { type?: string }) {
  return <span {...rest} className={["tag", CLASS[type] ?? "", className ?? ""].filter(Boolean).join(" ")} />;
}
