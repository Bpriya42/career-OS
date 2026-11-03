// Messages between the popup/board pages and the background service worker (plan §12.1).
import { api } from "./api";

export interface ApiRequest {
  type: "api";
  path: string;
  method?: string;
  body?: unknown;
}

export type ApiReply<T> = { ok: true; data: T } | { ok: false; offline: boolean; error: string };

export const OFFLINE_MESSAGE = "Local service is not running. Start it with `uv run career-os` in `service/`.";

/** Calls the service and turns every failure into a plain sentence for the UI. */
export async function callService<T>(req: Omit<ApiRequest, "type">): Promise<ApiReply<T>> {
  try {
    const init: RequestInit = { method: req.method ?? "GET" };
    if (req.body !== undefined) init.body = JSON.stringify(req.body);
    return { ok: true, data: await api<T>(req.path, init) };
  } catch (e) {
    // fetch rejects with a TypeError when nothing listens on the port
    if (e instanceof TypeError) return { ok: false, offline: true, error: OFFLINE_MESSAGE };
    return { ok: false, offline: false, error: errorText(e) };
  }
}

/** "422: {"detail":"move queue → applied is not allowed"}" → "move queue → applied is not allowed". */
export function errorText(e: unknown): string {
  const msg = e instanceof Error ? e.message : String(e);
  const m = /^\d{3}: (.*)$/s.exec(msg);
  if (!m) return msg;
  try {
    const detail = JSON.parse(m[1]).detail;
    if (typeof detail === "string") return detail;
    if (Array.isArray(detail)) return detail.map((d) => `${(d.loc ?? []).slice(1).join(".")}: ${d.msg}`).join("; ");
  } catch {
    /* not JSON: fall through */
  }
  return msg;
}

/** From an extension page: ask the background worker to call the service. */
export function viaBackground<T>(path: string, method = "GET", body?: unknown): Promise<ApiReply<T>> {
  const msg: ApiRequest = { type: "api", path, method, body };
  return chrome.runtime.sendMessage(msg);
}
