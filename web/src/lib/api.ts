// Web API client (WP A3). Cookie session + X-Twin header (TP ADR-0019); errors carry the service's `code`.
import { OFFLINE_MESSAGE } from "@shared/http";
import type { ErrorCode } from "@shared/types";

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
    public code: ErrorCode | null,
    public body: unknown,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

async function call<T>(method: string, path: string, body?: unknown): Promise<T> {
  let res: Response;
  try {
    res = await fetch(path, {
      method,
      credentials: "same-origin",
      headers: { "content-type": "application/json", "x-twin": "1" },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new ApiError(0, OFFLINE_MESSAGE, null, null);
  }
  if (res.status === 204) return undefined as T;
  const text = await res.text();
  let json: { detail?: unknown; code?: ErrorCode | null } | null = null;
  try {
    json = text ? JSON.parse(text) : null;
  } catch {
    json = null; // a non-JSON body (a proxy error page): fall back to the raw text below
  }
  if (!res.ok) {
    const detail = typeof json?.detail === "string" ? json.detail : `${res.status}: ${text}`;
    throw new ApiError(res.status, detail, json?.code ?? null, json);
  }
  return json as T;
}

export const apiGet = <T,>(path: string) => call<T>("GET", path);
export const apiSend = <T,>(method: "POST" | "PATCH" | "PUT" | "DELETE", path: string, body?: unknown) =>
  call<T>(method, path, body);
