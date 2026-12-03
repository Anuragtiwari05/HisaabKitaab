"use client";

// shop/ProductList.tsx
// Job of this file: the products of the shop, one section for each category.
// Every product card has: a square picture on top (a letter tile if the picture is missing or
// fails to load), the name in the chosen language (at most 2 lines), the unit in grey, the price
// in bold and a white ADD button with a green border that turns into a solid green stepper once
// the item is in the cart. Products that are out of stock are greyed out and cannot be added.
// The grid has 2 cards per row on small phones, 3 on larger phones and tablets,
// 4 on computers and 5 on wide computers.

import { cart, type CartLine } from "@/lib/cart";
import { formatRupees } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import { localName } from "@/lib/names";
import type { ShopCategory, ShopProduct } from "@/lib/types";
import { Reveal, stagger } from "../motion";
import ProductImage from "./ProductImage";
import { AddButton, Stepper } from "./Quantity";

// 2 cards per row on small phones, 3 on larger phones, 4 on tablets and small laptops. From 1280px the
// cart takes a column on the right, so the grid steps down to 3 and then grows again on wider screens.
const GRID = "grid grid-cols-2 gap-3 min-[400px]:grid-cols-3 lg:grid-cols-3 xl:grid-cols-3 min-[1500px]:grid-cols-4 min-[1800px]:grid-cols-5";

function ProductCard({ product, quantity, index }: { product: ShopProduct; quantity: number; index: number }) {
  const { t, lang } = useI18n();
  const name = localName(product, lang);
  const out = !product.is_available;
  return (
    <Reveal
      as="li"
      delay={stagger(index, 5)}
      className={`flex flex-col rounded-lg border bg-surface p-3 shadow-card ${out ? "border-line" : "lift border-line hover:border-primary-dark"}`}
      aria-label={out ? t("shop.outOfStockAria", { name }) : undefined}
    >
      <ProductImage imageId={product.image_id} src={product.static_image_url} name={name} grey={out} className="w-full rounded-lg" letterSize="text-5xl" />
      <div className={`mt-2 flex flex-1 flex-col ${out ? "text-muted" : ""}`}>
        <p className="line-clamp-2 min-h-[2.75rem] font-semibold leading-snug">{name}</p>
        <p className="text-sm text-muted">{product.unit}</p>
        <p className="mb-2 mt-1 text-right font-display text-lg font-extrabold tabular-nums">{formatRupees(product.price)}</p>
      </div>
      {out ? (
        <span className="flex min-h-11 items-center justify-center rounded-lg bg-canvas px-2 text-center text-sm font-semibold text-muted">
          {t("shop.outOfStock")}
        </span>
      ) : quantity === 0 ? (
        <AddButton name={name} onAdd={() => cart.add(product.id, product.name)} />
      ) : (
        <Stepper name={name} quantity={quantity} fullWidth onChange={(next) => cart.setQuantity(product.id, next)} />
      )}
    </Reveal>
  );
}

/** Grey placeholder cards with the same shape as a product card, shown while the shop loads. */
export function ProductSkeletons({ count = 10 }: { count?: number }) {
  const { t } = useI18n();
  return (
    <div role="status" aria-label={t("shop.loading")} className="space-y-6">
      <div className="shimmer h-7 w-40 rounded-lg" />
      <div className={GRID}>
        {Array.from({ length: count }, (_, index) => (
          <div key={index} className="rounded-lg border border-line bg-surface p-3 shadow-card" aria-hidden="true">
            <div className="shimmer aspect-square w-full rounded-lg" />
            <div className="shimmer mt-3 h-4 w-4/5 rounded" />
            <div className="shimmer mt-2 h-3 w-1/3 rounded" />
            <div className="shimmer mt-3 h-5 w-1/2 rounded" />
            <div className="shimmer mt-3 h-11 w-full rounded-lg" />
          </div>
        ))}
      </div>
    </div>
  );
}

export default function ProductList({ categories, lines }: { categories: ShopCategory[]; lines: CartLine[] }) {
  const { lang } = useI18n();
  const quantityOf = (id: number) => lines.find((line) => line.id === id)?.qty ?? 0;
  return (
    <div className="space-y-8">
      {categories.map((category) => (
        // scroll-mt leaves room for the sticky search bar and category row on phones
        <section key={category.id} id={`cat-${category.id}`} aria-labelledby={`cat-title-${category.id}`} className="scroll-mt-36 lg:scroll-mt-4">
          <Reveal as="div" from="left">
            <h2 id={`cat-title-${category.id}`} className="mb-4 flex flex-wrap items-baseline gap-2 border-b border-line pb-2 text-2xl font-black">
              {localName(category, lang)}
              <span className="text-base font-normal text-muted">({category.products.length})</span>
            </h2>
          </Reveal>
          <ul className={GRID}>
            {category.products.map((product, index) => (
              <ProductCard key={product.id} product={product} quantity={quantityOf(product.id)} index={index} />
            ))}
          </ul>
        </section>
      ))}
    </div>
  );
}
