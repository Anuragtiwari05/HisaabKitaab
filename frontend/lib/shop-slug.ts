// shop-slug.ts
// Job of this file: which shop is the customer looking at?
// The customer shop lives at /s/<shop id>/. FastAPI answers EVERY /s/<anything> address with the
// same page (a static export cannot know the Shop IDs in advance), so the page reads the Shop ID
// from the address bar in the browser. Everything that needs the Shop ID calls useShopSlug().

import { useSyncExternalStore } from "react";

/** The Shop ID in an address like /s/sharma-kirana/ (lowercase), or "" when the address has none. */
export function slugFromPath(pathname: string): string {
  const match = /^\/s\/([^/]+)/.exec(pathname);
  if (!match) return "";
  try {
    return decodeURIComponent(match[1]).trim().toLowerCase();
  } catch {
    return "";
  }
}

function subscribe(listener: () => void): () => void {
  window.addEventListener("popstate", listener);
  return () => window.removeEventListener("popstate", listener);
}

/**
 * The Shop ID from the address bar. While the page is built (and on the very first paint in
 * the browser) it is "", so the server render and the browser agree; then it is the real one.
 */
export function useShopSlug(): string {
  return useSyncExternalStore(
    subscribe,
    () => slugFromPath(window.location.pathname),
    () => "",
  );
}

/** The address of a shop's customer page, for links and QR codes. */
export function shopPath(slug: string): string {
  return `/s/${encodeURIComponent(slug)}/`;
}
