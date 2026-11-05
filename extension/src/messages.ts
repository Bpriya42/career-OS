// Messages between the popup/board pages and the background service worker (plan §12.1).
import { OFFLINE_MESSAGE, errorText, type ApiReply } from "@shared/http";
import { api } from "./api";

export interface ApiRequest {
  type: "api";
  path: string;
  method?: string;
  body?: unknown;
}

export { OFFLINE_MESSAGE, errorText, type ApiReply } from "@shared/http";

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

/** From an extension page: ask the background worker to call the service. */
export function viaBackground<T>(path: string, method = "GET", body?: unknown): Promise<ApiReply<T>> {
  const msg: ApiRequest = { type: "api", path, method, body };
  return chrome.runtime.sendMessage(msg);
}
