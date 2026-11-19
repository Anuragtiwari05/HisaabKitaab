// recent-shops.ts
// Job of this file: what the customer's browser remembers about shops (localStorage only,
// nothing is sent to the server):
//   active shop   the shop the customer used last. The home page opens it again by itself.
//   recent shops  the last 5 different shops, newest first (the home page uses their names).
// Every read and write is wrapped, because storage can be blocked (private windows).

import { useSyncExternalStore } from "react";

export interface RecentShop {
  slug: string;
  name: string;
}

const RECENT_KEY = "hisaabkitaab-recent-shops";
const ACTIVE_KEY = "hisaabkitaab-active-shop";
const MAX_RECENT = 5;
const EMPTY: RecentShop[] = [];

let recent: RecentShop[] | null = null;
const listeners = new Set<() => void>();

function readRecent(): RecentShop[] {
  try {
    const saved: unknown = JSON.parse(window.localStorage.getItem(RECENT_KEY) ?? "[]");
    if (!Array.isArray(saved)) return [];
    const result: RecentShop[] = [];
    for (const item of saved) {
      const slug = typeof item?.slug === "string" ? item.slug : "";
      const name = typeof item?.name === "string" ? item.name : "";
      if (slug && !result.some((shop) => shop.slug === slug)) result.push({ slug, name: name || slug });
    }
    return result.slice(0, MAX_RECENT);
  } catch {
    return [];
  }
}

function getRecent(): RecentShop[] {
  if (recent === null) recent = readRecent();
  return recent;
}

function emit(): void {
  listeners.forEach((listener) => listener());
}

function subscribe(listener: () => void): () => void {
  listeners.add(listener);
  const onStorage = (event: StorageEvent) => {
    if (event.key === RECENT_KEY || event.key === ACTIVE_KEY) {
      recent = readRecent();
      listener();
    }
  };
  window.addEventListener("storage", onStorage);
  return () => {
    listeners.delete(listener);
    window.removeEventListener("storage", onStorage);
  };
}

/** The last 5 shops this browser opened (the server render shows none). */
export function useRecentShops(): RecentShop[] {
  return useSyncExternalStore(subscribe, getRecent, () => EMPTY);
}

/** The same list, read once (for code that is not a component). */
export function getRecentShops(): RecentShop[] {
  return getRecent();
}

/** The Shop ID of the shop used last, or "" when there is none. */
export function getActiveShop(): string {
  try {
    return window.localStorage.getItem(ACTIVE_KEY) ?? "";
  } catch {
    return "";
  }
}

/** Remembers a shop that was opened successfully: it becomes the active shop and the newest recent one. */
export function rememberShop(shop: RecentShop): void {
  recent = [shop, ...getRecent().filter((one) => one.slug !== shop.slug)].slice(0, MAX_RECENT);
  try {
    window.localStorage.setItem(RECENT_KEY, JSON.stringify(recent));
    window.localStorage.setItem(ACTIVE_KEY, shop.slug);
  } catch {
    // Remembering is only a bonus
  }
  emit();
}

/** Forgets the active shop (the customer pressed "Change shop"), so the home page stays open. The recent list stays. */
export function clearActiveShop(): void {
  try {
    window.localStorage.removeItem(ACTIVE_KEY);
  } catch {
    // Nothing to do
  }
}

/** Takes a shop that does not exist any more out of both places. */
export function forgetShop(slug: string): void {
  recent = getRecent().filter((shop) => shop.slug !== slug);
  try {
    window.localStorage.setItem(RECENT_KEY, JSON.stringify(recent));
    if (window.localStorage.getItem(ACTIVE_KEY) === slug) window.localStorage.removeItem(ACTIVE_KEY);
  } catch {
    // Nothing to do
  }
  emit();
}
