"use client";

// entry/ShopFinder.tsx
// Job of this file: the box where a customer types a Shop ID, and the list of the last 5 shops
// this browser opened. It is used on the home page and on the "Shop not found" page.

import { useRouter } from "next/navigation";
import { useId, useState, type FormEvent } from "react";
import { useI18n } from "@/lib/i18n";
import { useRecentShops } from "@/lib/recent-shops";
import { shopPath } from "@/lib/shop-slug";
import { StoreIcon } from "../Icons";

/** What a customer typed, as a Shop ID: trimmed, lowercase, spaces removed. */
export function cleanTypedShopId(text: string): string {
  return text.trim().toLowerCase().replace(/\s+/g, "");
}

export default function ShopFinder({ initial = "" }: { initial?: string }) {
  const { t } = useI18n();
  const router = useRouter();
  const recent = useRecentShops();
  const inputId = useId();
  const [text, setText] = useState(initial);
  const [problem, setProblem] = useState(false);

  const open = (event: FormEvent) => {
    event.preventDefault();
    const slug = cleanTypedShopId(text);
    if (!slug) {
      setProblem(true);
      return;
    }
    router.push(shopPath(slug));
  };

  return (
    <div>
      <form onSubmit={open} noValidate>
        <label htmlFor={inputId} className="mb-1 block font-semibold">
          {t("entry.shopIdLabel")}
        </label>
        <div className="flex flex-col gap-2 sm:flex-row">
          <input
            id={inputId}
            type="text"
            inputMode="text"
            autoCapitalize="none"
            autoCorrect="off"
            spellCheck={false}
            autoComplete="off"
            value={text}
            onChange={(event) => {
              setText(event.target.value);
              setProblem(false);
            }}
            placeholder={t("entry.shopIdPlaceholder")}
            aria-invalid={problem}
            aria-describedby={`${inputId}-help`}
            className="min-h-12 min-w-0 flex-1 rounded-xl border border-line-strong bg-white px-3 text-ink placeholder:text-muted"
          />
          <button
            type="submit"
            className="min-h-12 rounded-xl bg-action px-5 text-lg font-bold text-white hover:bg-action-dark"
          >
            {t("entry.openShop")}
          </button>
        </div>
        <p id={`${inputId}-help`} className={`mt-1 text-sm ${problem ? "font-semibold text-credit" : "text-muted"}`} role={problem ? "alert" : undefined}>
          {problem ? t("entry.shopIdRequired") : t("entry.shopIdHelp")}
        </p>
      </form>

      {recent.length > 0 && (
        <section className="mt-5" aria-labelledby={`${inputId}-recent`}>
          <h2 id={`${inputId}-recent`} className="mb-2 text-sm font-semibold uppercase tracking-wide text-muted">
            {t("entry.recent")}
          </h2>
          <ul className="space-y-2">
            {recent.map((shop) => (
              <li key={shop.slug}>
                <button
                  type="button"
                  onClick={() => router.push(shopPath(shop.slug))}
                  className="flex min-h-12 w-full items-center gap-3 rounded-xl border border-line bg-surface px-3 text-left hover:border-action hover:bg-yellow-light"
                >
                  <StoreIcon width={20} height={20} className="shrink-0 text-muted" />
                  <span className="min-w-0 flex-1">
                    <span className="block truncate font-semibold">{shop.name}</span>
                    <span className="block truncate text-sm text-muted">{shop.slug}</span>
                  </span>
                </button>
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}
