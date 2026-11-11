"use client";

// shop/CategoryNav.tsx
// Job of this file: the category navigation of the shop, in two shapes.
//   CategoryChips   phones and tablets: a row of chips that scrolls sideways and
//                   stays stuck to the top of the screen while the products scroll.
//   CategorySidebar wide screens: a sticky list on the left with every category,
//                   its emoji and its item count.
// The active category (the one on screen) is highlighted in both.
// Clicking one scrolls smoothly to that section (the parent does the scrolling).

import { useEffect, useRef } from "react";
import type { ShopCategory } from "@/lib/types";

interface NavProps {
  categories: ShopCategory[];
  activeId: number | null;
  onSelect: (id: number) => void;
}

export function CategoryChips({ categories, activeId, onSelect }: NavProps) {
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
    <nav aria-label="Categories" className="sticky top-0 z-30 border-b border-line bg-surface lg:hidden">
      <ul ref={chipRow} className="flex gap-2 overflow-x-auto px-4 py-2">
        {categories.map((category) => {
          const active = category.id === activeId;
          return (
            <li key={category.id} className="shrink-0">
              <button
                type="button"
                onClick={() => onSelect(category.id)}
                aria-current={active ? "true" : undefined}
                className={`inline-flex min-h-11 items-center gap-1.5 whitespace-nowrap rounded-full border px-4 font-medium ${
                  active ? "border-brand bg-brand text-white" : "border-line-strong bg-surface hover:border-brand hover:bg-brand-soft"
                }`}
              >
                <span aria-hidden="true">{category.emoji}</span>
                {category.name}
              </button>
            </li>
          );
        })}
      </ul>
    </nav>
  );
}

export function CategorySidebar({ categories, activeId, onSelect }: NavProps) {
  return (
    <nav
      aria-label="Categories"
      className="sticky top-4 hidden max-h-[calc(100dvh-2rem)] self-start overflow-y-auto rounded-md border border-line bg-surface p-2 lg:block"
    >
      <ul className="space-y-1">
        {categories.map((category) => {
          const active = category.id === activeId;
          return (
            <li key={category.id}>
              <button
                type="button"
                onClick={() => onSelect(category.id)}
                aria-current={active ? "true" : undefined}
                className={`flex min-h-11 w-full items-center gap-2 rounded-md px-3 text-left font-medium ${
                  active ? "bg-brand text-white" : "hover:bg-brand-soft"
                }`}
              >
                <span aria-hidden="true" className="w-6 text-center text-lg">
                  {category.emoji}
                </span>
                <span className="min-w-0 flex-1 truncate">{category.name}</span>
                <span className={`text-sm tabular-nums ${active ? "text-white/85" : "text-muted"}`}>{category.products.length}</span>
              </button>
            </li>
          );
        })}
      </ul>
    </nav>
  );
}
