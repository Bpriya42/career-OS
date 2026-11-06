// Moved from extension/src/messages.ts (WP A3). Used by the extension and the web app.
import type { ErrorCode } from "./types/common";

export type ApiReply<T> = { ok: true; data: T } | { ok: false; offline: boolean; error: string };

export const OFFLINE_MESSAGE = "Local service is not running. Start it with `uv run career-os` in `service/`.";

const CODES: readonly string[] = [
  "spend_cap", "stale", "duplicate", "busy", "truth_blocked", "cap_daily_notes",
  "not_allowed", "dev_disabled", "dependency_missing", "not_implemented",
];

/** "422: {"detail":"move queue → applied is not allowed"}" → "move queue → applied is not allowed". */
export function errorText(e: unknown): string {
  const msg = e instanceof Error ? e.message : String(e);
  const m = /^\d{3}: (.*)$/s.exec(msg);
  if (!m) return msg;
  try {
    const detail = JSON.parse(m[1]!).detail;
    if (typeof detail === "string") return detail;
    if (Array.isArray(detail)) return detail.map((d) => `${(d.loc ?? []).slice(1).join(".")}: ${d.msg}`).join("; ");
  } catch {
    /* not JSON: fall through */
  }
  return msg;
}

/** Reads `{"code": …}` from an error of the form "<status>: <body>" (or from an ApiError's `code`). */
export function errorCode(e: unknown): ErrorCode | null {
  if (e && typeof e === "object" && "code" in e) {
    const c = (e as { code: unknown }).code;
    if (typeof c === "string" && CODES.includes(c)) return c as ErrorCode;
  }
  const msg = e instanceof Error ? e.message : String(e);
  const m = /^\d{3}: (.*)$/s.exec(msg);
  if (!m) return null;
  try {
    const code = JSON.parse(m[1]!).code;
    return typeof code === "string" && CODES.includes(code) ? (code as ErrorCode) : null;
  } catch {
    return null;
  }
}
