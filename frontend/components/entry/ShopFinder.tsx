"use client";

// entry/ShopFinder.tsx
// Job of this file: the one box where a customer types a Shop ID. "Go to shop" first asks the
// server (GET /api/shops/{slug}) whether the shop exists: if yes the shop opens, if not
// "Shop not found" is shown under the box. Used on the home page and on the "Shop not found" page.

import { useRouter } from "next/navigation";
import { useId, useState, type FormEvent } from "react";
import { ApiError, getShopInfo } from "@/lib/api";
import { useI18n, type Key } from "@/lib/i18n";
import { shopPath } from "@/lib/shop-slug";

/** What a customer typed, as a Shop ID: trimmed, lowercase, spaces removed. */
export function cleanTypedShopId(text: string): string {
  return text.trim().toLowerCase().replace(/\s+/g, "");
}

export default function ShopFinder({ initial = "" }: { initial?: string }) {
  const { t } = useI18n();
  const router = useRouter();
  const inputId = useId();
  const [text, setText] = useState(initial);
  const [problem, setProblem] = useState<Key | null>(null);
  const [busy, setBusy] = useState(false);

  const open = async (event: FormEvent) => {
    event.preventDefault();
    if (busy) return;
    const slug = cleanTypedShopId(text);
    if (!slug) {
      setProblem("entry.shopIdRequired");
      return;
    }
    setBusy(true);
    setProblem(null);
    try {
      await getShopInfo(slug);
      // The shop page remembers the shop as "used last" once it has loaded
      router.push(shopPath(slug));
    } catch (error) {
      setProblem(error instanceof ApiError && error.code === "notFound" ? "entry.shopNotFound" : "error.network");
      setBusy(false);
    }
  };

  return (
    <form onSubmit={open} noValidate>
      <label htmlFor={inputId} className="mb-1 block font-semibold">
        {t("entry.shopIdLabel")}
      </label>
      <input
        id={inputId}
        type="text"
        inputMode="text"
        autoCapitalize="none"
        autoCorrect="off"
        spellCheck={false}
        autoComplete="off"
        autoFocus
        value={text}
        onChange={(event) => {
          setText(event.target.value);
          setProblem(null);
        }}
        placeholder={t("entry.shopIdPlaceholder")}
        aria-invalid={problem !== null}
        aria-describedby={problem ? `${inputId}-problem` : undefined}
        className="min-h-12 w-full rounded-xl border border-line-strong bg-white px-3 text-ink placeholder:text-muted"
      />
      {problem && (
        <p id={`${inputId}-problem`} role="alert" className="mt-1 text-sm font-semibold text-credit">
          {t(problem)}
        </p>
      )}
      <button
        type="submit"
        disabled={busy}
        className="mt-3 min-h-12 w-full rounded-xl bg-action px-6 text-lg font-bold text-white hover:bg-action-dark disabled:opacity-60"
      >
        {busy ? t("entry.checking") : t("entry.goToShop")}
      </button>
    </form>
  );
}
