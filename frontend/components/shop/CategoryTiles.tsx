"use client";

// shop/CategoryTiles.tsx
// Job of this file: the "Shop by category" grid under the banners. Each tile is
// a square picture of the category with its name (in the chosen language) and how
// many items it has. 4 tiles per row on phones, up to 8 on a computer. Tapping a
// tile scrolls to that category (the parent does the scrolling).

import { useI18n } from "@/lib/i18n";
import { localName } from "@/lib/names";
import type { ShopCategory } from "@/lib/types";
import ProductImage from "./ProductImage";

export default function CategoryTiles({
  categories,
  onSelect,
}: {
  categories: ShopCategory[];
  onSelect: (id: number) => void;
}) {
  const { t, lang } = useI18n();
  return (
    <section aria-labelledby="shop-by-category" className="mx-auto max-w-7xl px-4 pt-6">
      <h2 id="shop-by-category" className="mb-3 text-xl font-bold">
        {t("shop.byCategory")}
      </h2>
      <ul className="grid grid-cols-4 gap-x-3 gap-y-4 sm:grid-cols-5 md:grid-cols-6 lg:grid-cols-8">
        {categories.map((category) => {
          const name = localName(category, lang);
          const count = category.products.length;
          return (
            <li key={category.id}>
              <button
                type="button"
                onClick={() => onSelect(category.id)}
                aria-label={t("shop.categoryAria", { name, count })}
                className="group block w-full text-center"
              >
                <ProductImage
                  imageId={category.image_id}
                  src={category.static_image_url}
                  name={name}
                  letterSize="text-3xl"
                  className="w-full rounded-xl border border-line group-hover:border-primary-dark group-hover:shadow-md"
                />
                <span className="mt-1.5 block text-sm font-semibold leading-tight">{name}</span>
                <span className="block text-xs text-muted">{count === 1 ? t("shop.itemOne") : t("shop.itemsCount", { count })}</span>
              </button>
            </li>
          );
        })}
      </ul>
    </section>
  );
}
