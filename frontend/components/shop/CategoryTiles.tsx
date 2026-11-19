"use client";

// shop/CategoryTiles.tsx
// Job of this file: the "Shop by category" grid under the banners. Each tile is
// a square picture of the category with its name (in the chosen language) and how
// many items it has. 4 tiles per row on phones, up to 6 on a tablet. From 1024px wide the category
// rail on the left does this job, so the tiles are hidden there. Tapping a
// tile scrolls to that category (the parent does the scrolling).

import { useI18n } from "@/lib/i18n";
import { localName } from "@/lib/names";
import type { ShopCategory } from "@/lib/types";
import { PageContainer } from "../layout";
import { Reveal, stagger } from "../motion";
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
    <PageContainer as="section" size="full" flush className="pt-6 lg:hidden" aria-labelledby="shop-by-category">
      <Reveal as="div" from="left">
        <h2 id="shop-by-category" className="mb-3 text-xl font-bold">
          {t("shop.byCategory")}
        </h2>
      </Reveal>
      <ul className="grid grid-cols-4 gap-3 sm:grid-cols-5 md:grid-cols-6 lg:grid-cols-8">
        {categories.map((category, index) => {
          const name = localName(category, lang);
          const count = category.products.length;
          return (
            <Reveal as="li" key={category.id} delay={stagger(index, 8)}>
              <button
                type="button"
                onClick={() => onSelect(category.id)}
                aria-label={t("shop.categoryAria", { name, count })}
                className="group lift block w-full rounded-lg p-1 text-center"
              >
                <ProductImage
                  imageId={category.image_id}
                  src={category.static_image_url}
                  name={name}
                  letterSize="text-3xl"
                  className="w-full rounded-lg border border-line shadow-card group-hover:border-primary-dark"
                />
                <span className="mt-1.5 block text-sm font-semibold leading-tight">{name}</span>
                <span className="block text-xs text-muted">{count === 1 ? t("shop.itemOne") : t("shop.itemsCount", { count })}</span>
              </button>
            </Reveal>
          );
        })}
      </ul>
    </PageContainer>
  );
}
