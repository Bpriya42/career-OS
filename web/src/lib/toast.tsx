// Toasts: one at a time, bottom centre, 2.4 s.
import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import type { Section } from "@shared/routes";

type ToastFn = (text: string, section?: Section) => void;
const ToastContext = createContext<ToastFn>(() => {});

export const TOAST_MS = 2400;

export function ToastProvider({ children }: { children: ReactNode }) {
  const [current, setCurrent] = useState<{ text: string; section?: Section; n: number } | null>(null);
  const timer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined);
  const count = useRef(0);

  const toast = useCallback<ToastFn>((text, section) => {
    clearTimeout(timer.current);
    setCurrent({ text, section, n: ++count.current });
    timer.current = setTimeout(() => setCurrent(null), TOAST_MS);
  }, []);
  useEffect(() => () => clearTimeout(timer.current), []);

  const value = useMemo(() => toast, [toast]);
  return (
    <ToastContext.Provider value={value}>
      {children}
      {current && (
        <div className="toast" role="status" data-testid="toast" data-section={current.section}>
          {current.text}
        </div>
      )}
    </ToastContext.Provider>
  );
}

export const useToast = (): ToastFn => useContext(ToastContext);
