"use client";

// shop/ShopNotFound.tsx
// Job of this file: the page for a /s/<shop id> address that has no shop. It says so in the
// chosen language and offers the Shop ID box (so the customer can fix a typing mistake), the
// last 5 shops this browser opened, and a link to create a shop.

import Link from "next/link";
import LanguageSelect from "@/components/LanguageSelect";
import ShopFinder from "@/components/entry/ShopFinder";
import { useI18n } from "@/lib/i18n";
import { NoResultsIcon } from "../Icons";
import { EmptyArt } from "./CartPanel";

export default function ShopNotFound({ slug }: { slug: string }) {
  const { t } = useI18n();
  return (
    <div className="min-h-dvh">
      <header className="bg-primary text-on-primary">
        <div className="mx-auto flex max-w-3xl items-center justify-between gap-3 px-4 py-3">
          <Link href="/?change=1" className="inline-flex min-h-11 items-center text-2xl font-extrabold">
            HisaabKitaab
          </Link>
          <LanguageSelect compact />
        </div>
      </header>
      <main className="mx-auto max-w-xl px-4 py-8">
        <div className="text-center">
          <EmptyArt Icon={NoResultsIcon} />
          <h1 className="mt-4 text-2xl font-bold">{t("entry.notFoundTitle")}</h1>
          <p className="mt-1 break-words text-muted">{t("entry.notFoundText", { slug })}</p>
        </div>
        <div className="mt-6 rounded-2xl border border-line bg-surface p-5">
          <p className="mb-3 font-semibold">{t("entry.tryAnother")}</p>
          <ShopFinder />
        </div>
        <p className="mt-4 text-center">
          <Link href="/owner/signup/" className="inline-flex min-h-11 items-center font-semibold text-action underline">
            {t("entry.createShop")}
          </Link>
        </p>
      </main>
    </div>
  );
}
