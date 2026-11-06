/** A bar for model calls that take seconds. Without `value` it shows a quarter-filled bar. */
export function Progress({ label, value }: { label: string; value?: number }) {
  const pct = value === undefined ? 25 : Math.max(0, Math.min(100, value));
  return (
    <div
      className="progress"
      role="progressbar"
      aria-label={label}
      aria-valuemin={0}
      aria-valuemax={100}
      aria-valuenow={value === undefined ? undefined : pct}
      data-testid="ui-progress"
    >
      <i style={{ width: `${pct}%` }} />
    </div>
  );
}
