import type { ButtonHTMLAttributes } from "react";

export type ButtonVariant = "default" | "primary" | "danger";

export function Button({
  variant = "default",
  busy = false,
  className,
  disabled,
  type = "button",
  ...rest
}: ButtonHTMLAttributes<HTMLButtonElement> & { variant?: ButtonVariant; busy?: boolean }) {
  const v = variant === "default" ? "" : variant;
  return (
    <button
      {...rest}
      type={type}
      disabled={disabled || busy}
      aria-busy={busy || undefined}
      className={["btn", v, className ?? ""].filter(Boolean).join(" ")}
    />
  );
}
