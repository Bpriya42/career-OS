import type { ReactNode } from "react";
import { Tag } from "./Tag";

/** One row of the Today list: tag, what it is, minutes, one action. */
export function QueueRow({
  tag, tagType, minutes, action, children,
}: { tag: string; tagType?: string; minutes?: number; action?: ReactNode; children: ReactNode }) {
  return (
    <li className="queue-row" data-testid="ui-queue-row">
      <Tag type={tagType}>{tag}</Tag>
      <div className="what">{children}</div>
      {minutes !== undefined && <span className="xs muted">{minutes} min</span>}
      {action}
    </li>
  );
}
