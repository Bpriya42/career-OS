// Settings context: loads GET /settings once; reload() after a save.
import { createContext, useContext, useMemo, type ReactNode } from "react";
import type { SettingsOut } from "@shared/types";
import { useApi } from "./useApi";

export interface SettingsState {
  values: Record<string, string>;
  data: SettingsOut | null;
  loading: boolean;
  error: string | null;
  reload: () => Promise<void>;
}

const EMPTY: SettingsState = { values: {}, data: null, loading: false, error: null, reload: async () => {} };
const SettingsContext = createContext<SettingsState>(EMPTY);

export function SettingsProvider({ children }: { children: ReactNode }) {
  const { data, loading, error, reload } = useApi<SettingsOut>("/settings");
  const value = useMemo<SettingsState>(
    () => ({ values: data?.values ?? {}, data, loading, error, reload }),
    [data, loading, error, reload],
  );
  return <SettingsContext.Provider value={value}>{children}</SettingsContext.Provider>;
}

export const useSettings = (): SettingsState => useContext(SettingsContext);
