"use client";

// shop/CartPanel.tsx
// Job of this file: the inside of the cart. It lists every item with its picture,
// quantity controls, line total (price x quantity) and a remove button, then the
// free delivery progress, the grand total and the solid green Checkout button.
// It is shown in a sheet that slides up on phones and in a drawer that slides in from the right
// on computers (see CartOverlay.tsx). All the maths is done here from the shop's current prices;
// the server works out the real total again at checkout.

import { cart } from "@/lib/cart";
import { deliveryStatus } from "@/lib/delivery";
import { formatRupees } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import { localName } from "@/lib/names";
import type { ShopProduct } from "@/lib/types";
import { BasketIcon, CheckIcon, TrashIcon, TruckIcon } from "../Icons";
import ProductImage from "./ProductImage";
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

/** A round icon on a soft circle, used instead of pictures on empty screens. */
export function EmptyArt({ Icon }: { Icon: typeof BasketIcon }) {
  return (
    <span className="mx-auto flex size-20 items-center justify-center rounded-full bg-yellow-light text-action">
      <Icon width={40} height={40} />
    </span>
  );
}

/**
 * The free delivery message with a small progress bar: "Add Rs. 24 more for free delivery"
 * until the total reaches the amount, then "You get free delivery". Shows nothing when
 * there is no offer (amount 0). Used in the cart and in the checkout.
 */
export function DeliveryProgress({ total, threshold }: { total: number; threshold: number }) {
  const { t } = useI18n();
  const status = deliveryStatus(total, threshold);
  if (!status.enabled) return null;
  return (
    <div className={`rounded-lg px-3 py-2 ${status.free ? "bg-payment-soft text-payment" : "bg-yellow-light text-ink"}`} role="status">
      <p className="flex items-center gap-2 text-sm font-semibold">
        {status.free ? <CheckIcon width={18} height={18} /> : <TruckIcon width={18} height={18} />}
        {status.free ? t("shop.deliveryFree") : t("shop.deliveryMore", { amount: status.remaining })}
      </p>
      <div className="mt-1.5 h-1.5 overflow-hidden rounded-full bg-white" aria-hidden="true">
        <div className="h-full rounded-full bg-action transition-all" style={{ width: `${Math.round(status.progress * 100)}%` }} />
      </div>
    </div>
  );
}

export default function CartPanel({
  items,
  freeDeliveryAbove,
  onCheckout,
  headingId = "cart-heading",
}: {
  items: CartItem[];
  freeDeliveryAbove: number;
  onCheckout: () => void;
  headingId?: string;
}) {
  const { t, lang } = useI18n();
  const total = cartTotal(items);
  const count = cartCount(items);

  return (
    <section aria-labelledby={headingId} className="flex min-h-0 flex-1 flex-col">
      <h2 id={headingId} tabIndex={-1} className="px-4 pb-2 pt-4 text-xl font-bold">
        {t("shop.yourCart")}
        {count > 0 && <span className="ml-2 text-base font-normal text-muted">({count === 1 ? t("shop.itemOne") : t("shop.itemsCount", { count })})</span>}
      </h2>

      {items.length === 0 ? (
        <div className="flex-1 px-6 py-8 text-center">
          <EmptyArt Icon={BasketIcon} />
          <p className="mt-4 text-lg font-semibold">{t("shop.cartEmpty")}</p>
          <p className="mx-auto mt-1 max-w-xs text-muted">{t("shop.cartEmptyText")}</p>
        </div>
      ) : (
        <ul className="min-h-0 flex-1 divide-y divide-line overflow-y-auto border-y border-line">
          {items.map(({ product, qty }) => {
            const name = localName(product, lang);
            return (
              <li key={product.id} className="flex gap-3 px-4 py-3">
                <ProductImage imageId={product.image_id} src={product.static_image_url} name={name} letterSize="text-xl" className="size-16 shrink-0 rounded-lg" />
                <div className="min-w-0 flex-1">
                  <div className="flex items-start justify-between gap-2">
                    <div className="min-w-0">
                      <p className="font-semibold leading-snug">{name}</p>
                      <p className="text-sm text-muted">
                        {product.unit} · {formatRupees(product.price)}
                      </p>
                    </div>
                    <button
                      type="button"
                      onClick={() => cart.setQuantity(product.id, 0)}
                      aria-label={t("shop.removeFromCart", { name })}
                      className="-mr-2 -mt-1 flex size-11 shrink-0 items-center justify-center rounded-lg text-muted hover:bg-credit-soft hover:text-credit"
                    >
                      <TrashIcon width={20} height={20} />
                    </button>
                  </div>
                  <div className="mt-1 flex items-center justify-between gap-2">
                    <Stepper name={name} quantity={qty} onChange={(next) => cart.setQuantity(product.id, next)} />
                    <p className="font-display text-xl font-black tabular-nums" aria-label={t("shop.lineTotal", { name, amount: formatRupees(product.price * qty) })}>
                      {formatRupees(product.price * qty)}
                    </p>
                  </div>
                </div>
              </li>
            );
          })}
        </ul>
      )}

      <div className="space-y-3 p-4">
        {items.length > 0 && <DeliveryProgress total={total} threshold={freeDeliveryAbove} />}
        <div className="flex items-baseline justify-between">
          <p className="text-lg font-semibold">{t("shop.total")}</p>
          <p className="text-2xl font-bold tabular-nums" aria-live="polite">
            {formatRupees(total)}
          </p>
        </div>
        <button
          type="button"
          onClick={onCheckout}
          disabled={items.length === 0}
          className="min-h-12 w-full rounded-xl bg-action px-4 font-display text-xl font-black text-white hover:bg-action-dark disabled:cursor-not-allowed disabled:opacity-50"
        >
          {t("shop.checkout")}
        </button>
      </div>
    </section>
  );
}
