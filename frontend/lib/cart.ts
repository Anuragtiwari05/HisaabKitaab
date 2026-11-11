// cart.ts
// Job of this file: the customer's shopping cart.
//   - It lives in the browser (localStorage), so a page refresh keeps it.
//   - Every screen that shows the cart reads it with useCart() and is
//     redrawn when it changes (also when it changes in another tab).
//   - Only the product id, the quantity and the name are saved. Prices are
//     NOT saved: they are always read from the shop, so an old cart can never
//     show an old price. The server works out the real total again anyway.

import { useSyncExternalStore } from "react";

/** One item can be bought at most this many times. */
export const MAX_QUANTITY = 50;

export interface CartLine {
  id: number;
  qty: number;
  /** Only used to name an item in a message when it is no longer sold. */
  name: string;
}

const STORAGE_KEY = "hisaabkitaab-cart-v1";
const EMPTY: CartLine[] = [];

let lines: CartLine[] | null = null;
const listeners = new Set<() => void>();

/** Reads and checks the saved cart. Anything strange is thrown away. */
function readSaved(): CartLine[] {
  try {
    const saved: unknown = JSON.parse(window.localStorage.getItem(STORAGE_KEY) ?? "[]");
    if (!Array.isArray(saved)) return [];
    const result: CartLine[] = [];
    for (const item of saved) {
      const id = Number(item?.id);
      const qty = Number(item?.qty);
      if (Number.isInteger(id) && Number.isInteger(qty) && qty >= 1 && !result.some((line) => line.id === id)) {
        result.push({ id, qty: Math.min(qty, MAX_QUANTITY), name: String(item?.name ?? "").slice(0, 80) });
      }
    }
    return result;
  } catch {
    // Storage blocked or damaged: start with an empty cart
    return [];
  }
}

function getSnapshot(): CartLine[] {
  if (lines === null) lines = readSaved();
  return lines;
}

/** Saves the new cart and tells every screen. */
function setLines(next: CartLine[]): void {
  lines = next;
  try {
    window.localStorage.setItem(STORAGE_KEY, JSON.stringify(next));
  } catch {
    // The cart still works until the page closes
  }
  listeners.forEach((listener) => listener());
}

function subscribe(listener: () => void): () => void {
  listeners.add(listener);
  // Another browser tab changed the cart: read it again
  const onStorage = (event: StorageEvent) => {
    if (event.key === STORAGE_KEY) {
      lines = readSaved();
      listener();
    }
  };
  window.addEventListener("storage", onStorage);
  return () => {
    listeners.delete(listener);
    window.removeEventListener("storage", onStorage);
  };
}

/** The cart lines. The server render (and the first paint) shows an empty cart. */
export function useCart(): CartLine[] {
  return useSyncExternalStore(subscribe, getSnapshot, () => EMPTY);
}

/** The ways to change the cart. */
export const cart = {
  /** Adds one of this product (or puts it in the cart with quantity 1). */
  add(id: number, name: string): void {
    const current = getSnapshot();
    const existing = current.find((line) => line.id === id);
    if (!existing) setLines([...current, { id, qty: 1, name }]);
    else if (existing.qty < MAX_QUANTITY) setLines(current.map((line) => (line.id === id ? { ...line, qty: line.qty + 1 } : line)));
  },

  /** Sets the quantity (kept between 0 and 50). Zero removes the item. */
  setQuantity(id: number, qty: number): void {
    const current = getSnapshot();
    const clean = Math.max(0, Math.min(MAX_QUANTITY, Math.floor(qty)));
    if (clean === 0) setLines(current.filter((line) => line.id !== id));
    else setLines(current.map((line) => (line.id === id ? { ...line, qty: clean } : line)));
  },

  /** Removes these products from the cart. */
  removeMany(ids: number[]): void {
    setLines(getSnapshot().filter((line) => !ids.includes(line.id)));
  },

  /** Empties the cart (after an order was placed). */
  clear(): void {
    setLines([]);
  },
};
