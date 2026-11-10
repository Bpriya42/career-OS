// Binary and text artifact fetches (cookie auth). apiGet only reads JSON, so artifacts have their own call.
import { OFFLINE_MESSAGE } from "@shared/http";
import type { ErrorCode } from "@shared/types";
import { ApiError } from "../../lib/api";

export async function fetchArtifact(path: string): Promise<{ blob: Blob; filename: string | null }> {
  let res: Response;
  try {
    res = await fetch(path, { credentials: "same-origin", headers: { "x-twin": "1" } });
  } catch {
    throw new ApiError(0, OFFLINE_MESSAGE, null, null);
  }
  if (!res.ok) {
    const text = await res.text();
    let json: { detail?: unknown; code?: ErrorCode | null } | null = null;
    try {
      json = text ? JSON.parse(text) : null;
    } catch {
      json = null;
    }
    const detail = typeof json?.detail === "string" ? json.detail : `${res.status}: ${text}`;
    throw new ApiError(res.status, detail, json?.code ?? null, json);
  }
  const cd = res.headers.get("content-disposition") ?? "";
  const m = /filename\*?=(?:UTF-8'')?"?([^";]+)"?/i.exec(cd);
  return { blob: await res.blob(), filename: m?.[1] ? decodeURIComponent(m[1]) : null };
}

export async function fetchArtifactText(path: string): Promise<string> {
  return (await fetchArtifact(path)).blob.text();
}

/** Save a blob through a temporary object URL. */
export function saveBlob(blob: Blob, filename: string): void {
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export const errMessage = (e: unknown): string => (e instanceof Error ? e.message : String(e));
