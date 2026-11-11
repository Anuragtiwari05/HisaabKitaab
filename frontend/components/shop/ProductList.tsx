"use client";

// shop/ProductList.tsx
// Job of this file: the products of the shop, one section for each category.
// Every product card shows a coloured tile (the category emoji, or the first
// letter), the name, the unit, the price and an Add button that turns into
// minus / quantity / plus once the item is in the cart. Products that are out
// of stock are greyed out and cannot be added.

import { cart, type CartLine } from "@/lib/cart";
import { formatRupees } from "@/lib/format";
import type { ShopCategory, ShopProduct } from "@/lib/types";
import { AddButton, Stepper } from "./Quantity";

// Soft tile colours that rotate by category (all from the app theme)
const TILE_COLORS = ["bg-brand-soft", "bg-warn-soft", "bg-info-soft", "bg-credit-soft", "bg-payment-soft", "bg-subtle"];

/** The square picture of a product: no photos, so the category emoji or the first letter. */
export function ProductTile({ category, product, colorIndex }: { category: ShopCategory; product: ShopProduct; colorIndex: number }) {
  return (
    <span
      aria-hidden="true"
      className={`flex size-14 shrink-0 items-center justify-center rounded-md text-3xl ${TILE_COLORS[colorIndex % TILE_COLORS.length]} ${
        product.is_available ? "" : "grayscale"
      }`}
    >
      {category.emoji || <span className="text-2xl font-bold text-brand">{product.name.charAt(0).toUpperCase()}</span>}
    </span>
  );
}

function ProductCard({
  category,
  product,
  quantity,
  colorIndex,
}: {
  category: ShopCategory;
  product: ShopProduct;
  quantity: number;
  colorIndex: number;
}) {
  const out = !product.is_available;
  return (
    <li
      className={`flex items-center gap-3 rounded-md border p-3 ${out ? "border-line bg-subtle" : "border-line bg-surface"}`}
      aria-label={out ? `${product.name}, out of stock` : undefined}
    >
      <ProductTile category={category} product={product} colorIndex={colorIndex} />
      <div className={`min-w-0 flex-1 ${out ? "text-muted" : ""}`}>
        <p className="font-semibold leading-snug">{product.name}</p>
        <p className="text-muted">{product.unit}</p>
        <p className="mt-0.5 font-semibold tabular-nums">{formatRupees(product.price)}</p>
      </div>
      {out ? (
        <span className="rounded-md border border-line-strong px-2.5 py-1.5 text-center text-sm font-semibold text-muted">Out of stock</span>
      ) : quantity === 0 ? (
        <AddButton name={product.name} onAdd={() => cart.add(product.id, product.name)} />
      ) : (
        <Stepper name={product.name} quantity={quantity} onChange={(next) => cart.setQuantity(product.id, next)} />
      )}
    </li>
  );
}

export default function ProductList({ categories, lines }: { categories: ShopCategory[]; lines: CartLine[] }) {
  const quantityOf = (id: number) => lines.find((line) => line.id === id)?.qty ?? 0;
  return (
    <div className="space-y-8">
      {categories.map((category, index) => (
        // scroll-mt leaves room for the sticky category row on phones
        <section key={category.id} id={`cat-${category.id}`} aria-labelledby={`cat-title-${category.id}`} className="scroll-mt-16 lg:scroll-mt-4">
          <h2 id={`cat-title-${category.id}`} className="mb-3 flex items-center gap-2 text-xl font-semibold">
            <span aria-hidden="true">{category.emoji}</span>
            {category.name}
            <span className="text-base font-normal text-muted">({category.products.length})</span>
          </h2>
          <ul className="grid gap-3 xl:grid-cols-2">
            {category.products.map((product) => (
              <ProductCard key={product.id} category={category} product={product} quantity={quantityOf(product.id)} colorIndex={index} />
            ))}
          </ul>
        </section>
      ))}
    </div>
  );
}
