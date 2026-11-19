"use client";

// shop/Quantity.tsx
// Job of this file: the two small controls used by product cards and the cart.
//   AddButton   the white "ADD" button with a green border and green text.
//   Stepper     solid green minus, quantity, plus (shown once an item is in the cart).
// Both are at least 44px high, so they are easy to tap. Their texts are translated.

import { MAX_QUANTITY } from "@/lib/cart";
import { useI18n } from "@/lib/i18n";
import { MinusIcon, PlusIcon } from "../Icons";

export function AddButton({ name, onAdd }: { name: string; onAdd: () => void }) {
  const { t } = useI18n();
  return (
    <button
      type="button"
      onClick={onAdd}
      aria-label={t("shop.addAria", { name })}
      className="anim-swap min-h-11 w-full rounded-lg border-2 border-leaf bg-surface px-3 text-sm font-bold uppercase tracking-wide text-action hover:bg-yellow-light"
    >
      {t("shop.add")}
    </button>
  );
}

export function Stepper({
  name,
  quantity,
  onChange,
  fullWidth = false,
}: {
  name: string;
  quantity: number;
  /** Called with the new quantity (0 means: remove). */
  onChange: (quantity: number) => void;
  /** True makes the stepper as wide as its box (product cards). */
  fullWidth?: boolean;
}) {
  const { t } = useI18n();
  const atMax = quantity >= MAX_QUANTITY;
  const button =
    "flex size-11 shrink-0 items-center justify-center hover:bg-action-dark disabled:cursor-not-allowed disabled:opacity-40 disabled:hover:bg-transparent";
  return (
    <div
      role="group"
      aria-label={t("shop.quantityOf", { name })}
      className={`anim-swap items-center justify-between overflow-hidden rounded-lg bg-leaf text-leaf-ink ${fullWidth ? "flex w-full" : "inline-flex"}`}
    >
      <button type="button" onClick={() => onChange(quantity - 1)} aria-label={t("shop.removeOne", { name })} className={button}>
        <MinusIcon width={18} height={18} />
      </button>
      <span className="min-w-9 text-center font-bold tabular-nums" aria-live="polite">
        {quantity}
      </span>
      <button
        type="button"
        onClick={() => onChange(quantity + 1)}
        disabled={atMax}
        aria-label={atMax ? `${name}: ${t("shop.maxQuantity", { max: MAX_QUANTITY })}` : t("shop.addOne", { name })}
        title={atMax ? t("shop.maxQuantity", { max: MAX_QUANTITY }) : undefined}
        className={button}
      >
        <PlusIcon width={18} height={18} />
      </button>
    </div>
  );
}
