import type { ReactNode } from "react";

/** A role title that opens the original posting in a new tab. Plain text when there is no link. */
export function PostingLink({ url, children, className }: { url: string | null | undefined; children: ReactNode; className?: string }) {
  const href = url?.trim();
  if (!href || !/^https?:\/\//i.test(href)) return <>{children}</>;
  return (
    <a
      className={["posting-link", className ?? ""].filter(Boolean).join(" ")}
      href={href}
      target="_blank"
      rel="noopener noreferrer"
      title="Open the posting in a new tab"
    >
      {children}
      <span className="posting-link-icon" aria-hidden="true">↗</span>
      <span className="sr-only"> (opens the posting in a new tab)</span>
    </a>
  );
}
