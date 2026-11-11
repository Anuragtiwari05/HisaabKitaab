"use client";

// products/shared.tsx
// Job of this file: the small things that the Products page parts share: the look of a box and
// an icon button, the small photo button, the list of common units, and the checks of a price,
// a stock number and a unit. No page logic here.

import { useI18n, type Key } from "@/lib/i18n";
import type { PhotoInfo } from "@/lib/types";
import ProductImage from "../shop/ProductImage";

export const field = "min-h-11 w-full rounded-md border border-line-strong bg-surface px-3 hover:border-ink/40";
export const invalidField = "border-credit";
export const iconButton =
  "flex size-11 shrink-0 items-center justify-center rounded-md border border-line-strong bg-surface hover:border-brand hover:bg-brand-soft disabled:cursor-not-allowed disabled:opacity-40 disabled:hover:border-line-strong disabled:hover:bg-surface";
export const primaryButton = "inline-flex min-h-11 items-center justify-center gap-2 rounded-md bg-brand px-4 font-semibold text-white hover:bg-brand-dark disabled:opacity-60";
export const plainButton =
  "inline-flex min-h-11 items-center justify-center gap-2 rounded-md border border-line-strong bg-surface px-4 font-medium hover:border-brand hover:bg-brand-soft disabled:opacity-60";

/** The values of the "Unit" drop down. "other" opens a text box. */
export const COMMON_UNITS = ["1 kg", "500 g", "250 g", "100 g", "1 litre", "500 ml", "1 pack", "1 piece", "1 dozen"];
export const OTHER_UNIT = "__other__";
export const NEW_CATEGORY = "__new__";
/** A product with this many (or fewer) counted items left is "low stock". */
export const LOW_STOCK_LIMIT = 5;
/** Quick add: how many rows at first, how many more per tap, and the most. */
export const QUICK_START_ROWS = 10;
export const QUICK_MORE_ROWS = 5;
export const QUICK_MAX_ROWS = 20;

/** What to show above the list after something worked or failed. */
export interface Flash {
  kind: "error" | "ok";
  text: string;
}

/** The price text as whole rupees (1 or more), or null when it is not acceptable. */
export function parsePrice(text: string): number | null {
  const clean = text.trim();
  if (!/^\d+$/.test(clean)) return null;
  const price = Number(clean);
  return price >= 1 && price <= 1_000_000 ? price : null;
}

/**
 * The stock text. Empty means "not counted" (value null). Otherwise a whole number from 0.
 * ok false means the text is not acceptable.
 */
export function parseStock(text: string): { ok: true; value: number | null } | { ok: false } {
  const clean = text.trim();
  if (clean === "") return { ok: true, value: null };
  if (!/^\d+$/.test(clean)) return { ok: false };
  const value = Number(clean);
  return value <= 1_000_000 ? { ok: true, value } : { ok: false };
}

/** The small picture that opens the photo box. Shows the photo, or a letter tile when there is none. */
export function PhotoButton({ name, photo, onOpen, size }: { name: string; photo: PhotoInfo; onOpen: () => void; size: string }) {
  const { t } = useI18n();
  return (
    <button
      type="button"
      onClick={onOpen}
      aria-label={t("photo.buttonFor", { name })}
      title={t("photo.button")}
      className={`relative shrink-0 overflow-hidden rounded-lg border border-line-strong hover:border-leaf ${size}`}
    >
      <ProductImage imageId={photo.image_id} src={photo.static_image_url} name={name} className="size-full" letterSize="text-xl" />
      <span className="absolute inset-x-0 bottom-0 bg-ink/75 py-px text-center text-[10px] font-semibold uppercase leading-4 text-white">
        {t("photo.button")}
      </span>
    </button>
  );
}

/** The red text under a box that has a problem. */
export function FieldError({ id, messageKey }: { id: string; messageKey: Key | null | undefined }) {
  const { t } = useI18n();
  if (!messageKey) return null;
  return (
    <p id={id} role="alert" className="mt-1 text-sm text-credit">
      {t(messageKey)}
    </p>
  );
}
