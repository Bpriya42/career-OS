// History-API router (TP ADR-0020). The route table lives in @shared/routes.
import {
  createElement,
  useMemo,
  useSyncExternalStore,
  type AnchorHTMLAttributes,
  type MouseEvent,
  type ReactElement,
} from "react";
import { href, parse, type Route } from "@shared/routes";

const EVENT = "twin:navigate";

function subscribe(cb: () => void): () => void {
  window.addEventListener("popstate", cb);
  window.addEventListener(EVENT, cb);
  return () => {
    window.removeEventListener("popstate", cb);
    window.removeEventListener(EVENT, cb);
  };
}

export function useRoute(): Route {
  const path = useSyncExternalStore(subscribe, () => window.location.pathname, () => "/app/today");
  return useMemo(() => parse(path), [path]);
}

/** Go to a route (or an /app/… path) without reloading the page. */
export function navigate(to: Route | string): void {
  const target = typeof to === "string" ? to : href(to);
  if (target !== window.location.pathname + window.location.search) window.history.pushState(null, "", target);
  window.dispatchEvent(new Event(EVENT));
  try {
    window.scrollTo({ top: 0 });
  } catch {
    /* not implemented in some test environments */
  }
}

type LinkProps = Omit<AnchorHTMLAttributes<HTMLAnchorElement>, "href"> & { to: Route };

export function Link({ to, onClick, ...rest }: LinkProps): ReactElement {
  const url = href(to);
  const click = (e: MouseEvent<HTMLAnchorElement>) => {
    onClick?.(e);
    if (e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
    if (rest.target && rest.target !== "_self") return;
    e.preventDefault();
    navigate(url);
  };
  return createElement("a", { ...rest, href: url, onClick: click });
}
