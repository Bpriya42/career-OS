// "Rejected from?" and "Offer outcome?" (PB-D21). Both preselect an answer; Cancel leaves the card where it was.
import { useState } from "react";
import type { OfferOutcome, RejectionOutcome } from "@shared/types";
import { Button } from "../ui/Button";

export interface Option<T extends string> { value: T; label: string }

export const REJECTED_FROM: Option<RejectionOutcome>[] = [
  { value: "rejected_direct", label: "No screen" },
  { value: "rejected_after_screen", label: "After screen" },
  { value: "rejected_after_interview", label: "After interview" },
];
export const OFFER_OUTCOMES: Option<OfferOutcome>[] = [
  { value: "pending", label: "Pending" },
  { value: "accepted", label: "Accepted" },
  { value: "declined", label: "Declined" },
];

export function OutcomeDialog<T extends string>({
  title, options, initial, busy, onConfirm, onCancel,
}: {
  title: string;
  options: Option<T>[];
  initial: T;
  busy?: boolean;
  onConfirm: (value: T) => void;
  onCancel: () => void;
}) {
  const [value, setValue] = useState<T>(initial);
  return (
    <div className="jobs-overlay" onClick={onCancel}>
      <div className="jobs-dialog" role="dialog" aria-label={title} data-testid="jobs-outcome-dialog" onClick={(e) => e.stopPropagation()}>
        <h2>{title}</h2>
        {options.map((o) => (
          <label key={o.value} className="radio">
            <input type="radio" name="outcome" checked={value === o.value} onChange={() => setValue(o.value)} />
            {o.label}
          </label>
        ))}
        <div className="row">
          <Button variant="primary" busy={busy} onClick={() => onConfirm(value)} data-testid="jobs-outcome-confirm">
            Confirm
          </Button>
          <Button onClick={onCancel}>Cancel</Button>
        </div>
      </div>
    </div>
  );
}
