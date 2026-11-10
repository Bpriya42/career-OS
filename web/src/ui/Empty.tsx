import type { ReactNode } from "react";

export function Empty({ text, action }: { text: string; action?: ReactNode }) {
  return (
    <div className="empty" data-testid="ui-empty">
      <div>{text}</div>
      {action && <div style={{ marginTop: 10 }}>{action}</div>}
    </div>
  );
}
