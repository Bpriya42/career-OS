// Display formatting shared by the web app and the extension. All dates are shown in the viewer's local time.
import type { ISODate } from "./types/common";

/** 0.3 → "$0.30"; under one cent keeps 4 decimals: 0.0042 → "$0.0042". */
export function money(usd: number): string {
  const abs = Math.abs(usd);
  return `$${usd.toFixed(abs > 0 && abs < 0.01 ? 4 : 2)}`;
}

/** "3 h ago", "2 days ago", "Never" for null. */
export function ago(iso: ISODate | null | undefined, now: Date = new Date()): string {
  if (!iso) return "Never";
  const t = Date.parse(iso);
  if (Number.isNaN(t)) return "Never";
  const mins = Math.floor((now.getTime() - t) / 60000);
  if (mins < 1) return "just now";
  if (mins < 60) return `${mins} min ago`;
  const hours = Math.floor(mins / 60);
  if (hours < 24) return `${hours} h ago`;
  const days = Math.floor(hours / 24);
  return days === 1 ? "1 day ago" : `${days} days ago`;
}

const DAYS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

/** "Tue 10 Nov". A bare "YYYY-MM-DD" is read as that local day. */
export function dayShort(iso: string): string {
  const d = /^\d{4}-\d{2}-\d{2}$/.test(iso) ? new Date(`${iso}T00:00:00`) : new Date(iso);
  if (Number.isNaN(d.getTime())) return "";
  return `${DAYS[d.getDay()]} ${d.getDate()} ${MONTHS[d.getMonth()]}`;
}

/** 25 → "about 25 minutes". */
export function minutes(n: number): string {
  const r = Math.max(1, Math.round(n));
  return `about ${r} ${r === 1 ? "minute" : "minutes"}`;
}

/** True when the posting is at most `hours` old (default 24). Unknown dates are not fresh. */
export function fresh(postedAt: ISODate | null | undefined, hours = 24, now: Date = new Date()): boolean {
  if (!postedAt) return false;
  const t = Date.parse(postedAt);
  if (Number.isNaN(t)) return false;
  return now.getTime() - t <= hours * 3600_000;
}
