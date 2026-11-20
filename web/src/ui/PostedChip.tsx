import { ago, dayShort, fresh as isFresh } from "@shared/format";
import { Chip } from "./Chip";

/** When the role was posted ("1 day ago"), or "seen Tue 4 Nov" when the posting has no date. Green when under a day old. */
export function PostedChip({
  postedAt, seenAt, fresh, "data-testid": testId,
}: { postedAt: string | null | undefined; seenAt?: string | null; fresh?: boolean; "data-testid"?: string }) {
  const label = postedAt ? ago(postedAt) : `seen ${dayShort(seenAt ?? "") || "recently"}`;
  const isNew = fresh ?? isFresh(postedAt);
  return <Chip tone={isNew ? "ok" : "neutral"} data-testid={testId}>{label}</Chip>;
}
