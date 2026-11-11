"use client";

// shop/Quantity.tsx
// Job of this file: the two small controls used by product cards and the cart.
//   AddButton   the green "Add" button.
//   Stepper     minus, quantity, plus (also used once an item is in the cart).
// Both are big enough to tap easily (44px).

import { MAX_QUANTITY } from "@/lib/cart";
import { MinusIcon, PlusIcon } from "../Icons";

export function AddButton({ name, onAdd }: { name: string; onAdd: () => void }) {
  return (
    <button
      type="button"
      onClick={onAdd}
      aria-label={`Add ${name} to cart`}
      className="inline-flex min-h-11 min-w-24 items-center justify-center gap-1.5 rounded-md bg-brand px-4 font-semibold text-white hover:bg-brand-dark"
    >
      <PlusIcon width={18} height={18} />
      Add
    </button>
  );
}

export function Stepper({
  name,
  quantity,
  onChange,
}: {
  name: string;
  quantity: number;
  /** Called with the new quantity (0 means: remove). */
  onChange: (quantity: number) => void;
}) {
  const atMax = quantity >= MAX_QUANTITY;
  const button =
    "flex size-11 items-center justify-center text-brand hover:bg-brand-soft disabled:cursor-not-allowed disabled:text-muted disabled:hover:bg-transparent";
  return (
    <div role="group" aria-label={`Quantity of ${name}`} className="inline-flex items-center overflow-hidden rounded-md border border-brand bg-surface">
      <button type="button" onClick={() => onChange(quantity - 1)} aria-label={`Remove one ${name}`} className={button}>
        <MinusIcon width={18} height={18} />
      </button>
      <span className="min-w-9 text-center font-semibold tabular-nums" aria-live="polite">
        {quantity}
      </span>
      <button
        type="button"
        onClick={() => onChange(quantity + 1)}
        disabled={atMax}
        aria-label={atMax ? `${name}: the most you can order is ${MAX_QUANTITY}` : `Add one more ${name}`}
        title={atMax ? `The most you can order is ${MAX_QUANTITY}` : undefined}
        className={button}
      >
        <PlusIcon width={18} height={18} />
      </button>
    </div>
  );
}
