import { Button } from "./Button";

export function InlineConfirm({
  message, confirmLabel, cancelLabel = "Cancel", danger = false, busy = false, onConfirm, onCancel,
}: {
  message: string; confirmLabel: string; cancelLabel?: string; danger?: boolean; busy?: boolean;
  onConfirm: () => void; onCancel: () => void;
}) {
  return (
    <div className="inline-confirm" role="group" aria-label={message} data-testid="ui-inline-confirm">
      <span className="small">{message}</span>
      <Button variant={danger ? "danger" : "primary"} busy={busy} onClick={onConfirm}>{confirmLabel}</Button>
      <Button className="link" onClick={onCancel}>{cancelLabel}</Button>
    </div>
  );
}
