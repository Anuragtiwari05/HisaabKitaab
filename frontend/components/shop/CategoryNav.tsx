"use client";

// shop/CategoryNav.tsx
// Job of this file: the category navigation while browsing, in two shapes.
//   CategoryChips  phones and tablets: a row of chips with a small round photo that
//                  scrolls sideways and sticks right under the search bar.
//   CategoryRail   wide screens: a slim sticky rail on the left with a small round
//                  photo and the name of every category.
// The category on screen is highlighted in both. Clicking one scrolls
// smoothly to that section (the parent does the scrolling).

import { useEffect, useRef } from "react";
import { useI18n } from "@/lib/i18n";
import { localName } from "@/lib/names";
import type { ShopCategory } from "@/lib/types";
import ProductImage from "./ProductImage";

interface NavProps {
  categories: ShopCategory[];
  activeId: number | null;
  onSelect: (id: number) => void;
}

export function CategoryChips({ categories, activeId, onSelect }: NavProps) {
  const { t, lang } = useI18n();
  const chipRow = useRef<HTMLUListElement>(null);

  // Keep the active chip visible: slide the row sideways when it changes
  useEffect(() => {
    const row = chipRow.current;
    const chip = row?.querySelector<HTMLElement>('[aria-current="true"]');
    if (!row || !chip) return;
    const target = chip.offsetLeft - (row.clientWidth - chip.offsetWidth) / 2;
    row.scrollTo({ left: Math.max(0, target), behavior: "smooth" });
  }, [activeId]);

  return (
    // top-16 is the height of the sticky search bar above (h-16)
    <nav aria-label={t("shop.categories")} className="sticky top-16 z-30 mt-4 border-b border-line bg-surface lg:hidden">
      <ul ref={chipRow} className="no-scrollbar flex gap-2 overflow-x-auto px-4 py-2">
        {categories.map((category) => {
          const active = category.id === activeId;
          return (
            <li key={category.id} className="shrink-0">
              <button
                type="button"
                onClick={() => onSelect(category.id)}
                aria-current={active ? "true" : undefined}
                className={`inline-flex min-h-11 items-center gap-2 whitespace-nowrap rounded-full border py-1 pl-1 pr-4 font-medium ${
                  active ? "border-primary-dark bg-primary text-on-primary" : "border-line-strong bg-surface hover:border-primary-dark hover:bg-yellow-light"
                }`}
              >
                <ProductImage imageId={category.image_id} src={category.static_image_url} name={localName(category, lang)} letterSize="text-sm" className="size-8 rounded-full" />
                {localName(category, lang)}
              </button>
            </li>
          );
        })}
      </ul>
    </nav>
  );
}

export function CategoryRail({ categories, activeId, onSelect }: NavProps) {
  const { t, lang } = useI18n();
  return (
    <nav
      aria-label={t("shop.categories")}
      className="no-scrollbar sticky top-4 hidden max-h-[calc(100dvh-2rem)] self-start overflow-y-auto rounded-lg border border-line bg-surface p-2 shadow-card lg:block"
    >
      <ul className="space-y-0.5">
        {categories.map((category) => {
          const active = category.id === activeId;
          return (
            <li key={category.id}>
              <button
                type="button"
                onClick={() => onSelect(category.id)}
                aria-current={active ? "true" : undefined}
                className={`flex min-h-12 w-full items-center gap-3 rounded-lg px-2 text-left text-[15px] font-medium ${
                  active ? "bg-yellow-light text-ink ring-1 ring-primary-dark" : "hover:bg-canvas"
                }`}
              >
                <ProductImage imageId={category.image_id} src={category.static_image_url} name={localName(category, lang)} letterSize="text-base" className="size-9 shrink-0 rounded-full" />
                <span className="min-w-0 flex-1 leading-tight">{localName(category, lang)}</span>
                <span className="text-xs tabular-nums text-muted">{category.products.length}</span>
              </button>
            </li>
          );
        })}
      </ul>
    </nav>
  );
}
