"use client";

// entry/ShopFinder.tsx
// Job of this file: the one box where a customer types a Shop ID. "Go to shop" first asks the
// server (GET /api/shops/{slug}) whether the shop exists: if yes the shop opens, if not
// "Shop not found" is shown under the box. Used on the home page and on the "Shop not found" page.

import { useRouter } from "next/navigation";
import { useId, useState, type FormEvent } from "react";
import { ApiError, getShopInfo } from "@/lib/api";
import { useI18n, type Key } from "@/lib/i18n";
import { Button, FormField, inputClass } from "../layout";
import { shopPath } from "@/lib/shop-slug";

/** What a customer typed, as a Shop ID: trimmed, lowercase, spaces removed. */
export function cleanTypedShopId(text: string): string {
  return text.trim().toLowerCase().replace(/\s+/g, "");
}

export default function ShopFinder({ initial = "", onDark = false }: { initial?: string; onDark?: boolean }) {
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
      <FormField htmlFor={inputId} label={t("entry.shopIdLabel")}>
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
            setProblem(null);
          }}
          placeholder={t("entry.shopIdPlaceholder")}
          aria-invalid={problem !== null}
          aria-describedby={problem ? `${inputId}-problem` : undefined}
          className={inputClass}
        />
      </FormField>
      {problem && (
        <p id={`${inputId}-problem`} role="alert" className={`mt-2 rounded-lg px-2 py-1 text-sm font-semibold text-credit ${onDark ? "bg-credit-soft" : ""}`}>
          {t(problem)}
        </p>
      )}
      <Button
        appearance={onDark ? "yellow" : "ink"}
        type="submit"
        disabled={busy}
        className="mt-4 min-h-12 w-full"
      >
        {busy ? t("entry.checking") : t("entry.goToShop")}
      </Button>
    </form>
  );
}
