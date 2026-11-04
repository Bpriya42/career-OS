const base = async () => {
  const { port = 4317, token = "" } = await chrome.storage.local.get(["port", "token"]);
  return { url: `http://127.0.0.1:${port}`, token: String(token) };
};

export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  const { url, token } = await base();
  const res = await fetch(url + path, {
    ...init,
    headers: { "content-type": "application/json", authorization: `Bearer ${token}`, ...(init.headers ?? {}) },
  });
  if (res.status === 401) throw new Error("Service token missing or wrong — open the extension Options page.");
  if (!res.ok && res.status !== 409) throw new Error(`${res.status}: ${await res.text()}`);
  return (await res.json()) as T;
}

/** A file from the service (kit, scorecard, PDF) with the token; the caller turns it into text or a blob URL.
 * `no-store`: the preview and the download are always the current version, never a cached older one (FR-13). */
export async function apiBlob(path: string): Promise<Blob> {
  const { url, token } = await base();
  const res = await fetch(url + path, { headers: { authorization: `Bearer ${token}` }, cache: "no-store" });
  if (res.status === 401) throw new Error("Service token missing or wrong — open the extension Options page.");
  if (!res.ok) throw new Error(`${res.status}: ${await res.text()}`);
  return res.blob();
}
