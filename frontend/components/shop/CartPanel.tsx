"use client";

// shop/CartPanel.tsx
// Job of this file: the cart box. It lists every item with its quantity
// controls, its line total (price x quantity), a remove button, and the grand
// total. It is shown as a panel on the right on wide screens, and inside a
// sheet that slides up on phones. All the maths is done here from the
// shop's current prices; the server works out the real total again at checkout.

import { cart } from "@/lib/cart";
import { formatRupees } from "@/lib/format";
import type { ShopProduct } from "@/lib/types";
import { CartIcon, TrashIcon } from "../Icons";
import { Stepper } from "./Quantity";

/** One cart line together with the product it is for. */
export interface CartItem {
  product: ShopProduct;
  qty: number;
}

/** The grand total of a cart, in rupees. */
export function cartTotal(items: CartItem[]): number {
  return items.reduce((sum, item) => sum + item.product.price * item.qty, 0);
}

/** The number of things in the cart (3 packs of chips count as 3). */
export function cartCount(items: CartItem[]): number {
  return items.reduce((sum, item) => sum + item.qty, 0);
}

export default function CartPanel({
  items,
  onCheckout,
  headingId = "cart-heading",
}: {
  items: CartItem[];
  onCheckout: () => void;
  headingId?: string;
}) {
  const total = cartTotal(items);
  const count = cartCount(items);

  return (
    <section aria-labelledby={headingId} className="flex max-h-full flex-col">
      <h2 id={headingId} tabIndex={-1} className="flex items-center gap-2 px-4 pt-4 text-xl font-semibold">
        <CartIcon width={22} height={22} />
        Your cart
        {count > 0 && <span className="text-base font-normal text-muted">({count} {count === 1 ? "item" : "items"})</span>}
      </h2>

      {items.length === 0 ? (
        <div className="px-6 py-10 text-center">
          <p className="font-semibold">Your cart is empty</p>
          <p className="mx-auto mt-1 max-w-xs text-muted">Tap Add on any item and it will show up here with the total.</p>
        </div>
      ) : (
        <ul className="mt-3 min-h-0 flex-1 divide-y divide-line overflow-y-auto border-y border-line">
          {items.map(({ product, qty }) => (
            <li key={product.id} className="px-4 py-3">
              <div className="flex items-start justify-between gap-2">
                <div className="min-w-0">
                  <p className="font-semibold leading-snug">{product.name}</p>
                  <p className="text-muted">
                    {product.unit} · {formatRupees(product.price)}
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() => cart.setQuantity(product.id, 0)}
                  aria-label={`Remove ${product.name} from the cart`}
                  className="flex size-11 shrink-0 items-center justify-center rounded-md text-muted hover:bg-credit-soft hover:text-credit"
                >
                  <TrashIcon width={20} height={20} />
                </button>
              </div>
              <div className="mt-1 flex items-center justify-between gap-2">
                <Stepper name={product.name} quantity={qty} onChange={(next) => cart.setQuantity(product.id, next)} />
                <p className="text-lg font-semibold tabular-nums" aria-label={`${product.name} total ${formatRupees(product.price * qty)}`}>
                  {formatRupees(product.price * qty)}
                </p>
              </div>
            </li>
          ))}
        </ul>
      )}

      <div className="p-4">
        <div className="flex items-baseline justify-between">
          <p className="text-lg font-semibold">Total</p>
          <p className="text-2xl font-bold tabular-nums" aria-live="polite">
            {formatRupees(total)}
          </p>
        </div>
        <button
          type="button"
          onClick={onCheckout}
          disabled={items.length === 0}
          className="mt-3 min-h-12 w-full rounded-md bg-brand px-4 text-lg font-semibold text-white hover:bg-brand-dark disabled:cursor-not-allowed disabled:opacity-50"
        >
          Checkout
        </button>
      </div>
    </section>
  );
}
