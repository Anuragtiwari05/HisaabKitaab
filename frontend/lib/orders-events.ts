// orders-events.ts
// Job of this file: a tiny way for the orders page to tell the menu that the
// number of new orders may have changed, so the red badge updates at once.

const EVENT_NAME = "hisaabkitaab-orders-changed";

/** Call after changing an order. The admin menu then reloads its "new orders" number. */
export function announceOrdersChanged(): void {
  if (typeof window !== "undefined") window.dispatchEvent(new Event(EVENT_NAME));
}

/** Listens for announceOrdersChanged. Returns a function that stops listening. */
export function onOrdersChanged(listener: () => void): () => void {
  window.addEventListener(EVENT_NAME, listener);
  return () => window.removeEventListener(EVENT_NAME, listener);
}
