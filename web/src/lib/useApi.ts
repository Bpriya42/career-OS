// Polling data hook (TP ADR-0020). Keeps the last data on error; stops polling while the tab is hidden.
import { useCallback, useEffect, useRef, useState } from "react";
import { apiGet } from "./api";

export function useApi<T>(
  path: string | null,
  opts?: { pollMs?: number },
): { data: T | null; error: string | null; loading: boolean; reload: () => Promise<void> } {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState<boolean>(path !== null);
  const seq = useRef(0); // only the newest request may write state
  const pathRef = useRef(path);
  pathRef.current = path;

  const reload = useCallback(async () => {
    const p = pathRef.current;
    if (p === null) return;
    const mine = ++seq.current;
    try {
      const d = await apiGet<T>(p);
      if (mine !== seq.current) return;
      setData(d);
      setError(null);
    } catch (e) {
      if (mine !== seq.current) return;
      setError(e instanceof Error ? e.message : String(e)); // data stays as it was
    } finally {
      if (mine === seq.current) setLoading(false);
    }
  }, []);

  useEffect(() => {
    seq.current++; // drop any reply still in flight for the old path
    setData(null);
    setError(null);
    if (path === null) {
      setLoading(false);
      return;
    }
    setLoading(true);
    void reload();
  }, [path, reload]);

  const pollMs = opts?.pollMs;
  useEffect(() => {
    if (path === null || !pollMs) return;
    const id = setInterval(() => {
      if (!document.hidden) void reload();
    }, pollMs);
    return () => clearInterval(id);
  }, [path, pollMs, reload]);

  return { data, error, loading, reload };
}
