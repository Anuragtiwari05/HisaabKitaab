// use-prefilled-shop-id.ts
// Job of this file: the Shop ID that the owner pages fill in for the owner. It is the ?shop=my-shop
// part of the address (the "Shop login" button of a shop page adds it), or else the shop this browser
// used last. It is "" on the server render and on the very first paint, then the real value.

import { useSyncExternalStore } from "react";
import { getActiveShop } from "./recent-shops";

function read(): string {
  const fromAddress = new URLSearchParams(window.location.search).get("shop")?.trim().toLowerCase();
  return fromAddress || getActiveShop();
}

export function usePrefilledShopId(): string {
  return useSyncExternalStore(
    () => () => {},
    read,
    () => "",
  );
}
