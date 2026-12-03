"use client";

// entry/EntryView.tsx
// Job of this file: the home page "/". It decides where a visitor goes, in this order:
//   a. Logged-in shop owner  -> /admin/dashboard/. The login cookie is HTTP only, so the page asks the
//                               server (GET /api/admin/status) instead of reading the cookie.
//   b. A shop used last      -> /s/<that shop>/ (remembered in this browser, see lib/recent-shops.ts).
//   c. First-time visitor    -> one centred card: "Login as customer" (type a Shop ID), and two plain
//                               links for shopkeepers (log in, sign up).
// "?change=1" (the "Change shop" button of the shop page) skips a and b, so nobody is stuck in a
// redirect loop: the card simply stays.

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { getLoginStatus } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import { getActiveShop, getRecentShops } from "@/lib/recent-shops";
import { shopPath } from "@/lib/shop-slug";
import LanguageSelect from "../LanguageSelect";
import { FormCard, PageContainer, SiteHeader } from "../layout";
import ShopFinder from "./ShopFinder";

export default function EntryView() {
  const { t, lang } = useI18n();
  const router = useRouter();
  // "deciding" while we ask the server and look for a saved shop; "opening" while we jump away
  const [phase, setPhase] = useState<"deciding" | "opening" | "ready">("deciding");
  const [opening, setOpening] = useState("");

  useEffect(() => {
    document.documentElement.lang = lang;
  }, [lang]);

  useEffect(() => {
    let cancelled = false;

    // The customer pressed "Change shop": show the card and do not ask or redirect anywhere
    const wantsToChange = new URLSearchParams(window.location.search).has("change");
    const loggedIn = wantsToChange
      ? Promise.resolve(false)
      : getLoginStatus()
          .then((status) => status.logged_in)
          // If the server cannot be reached, carry on as a visitor
          .catch(() => false);

    loggedIn.then((isOwner) => {
      if (cancelled) return;
      if (isOwner) {
        setPhase("opening");
        router.replace("/admin/dashboard/");
        return;
      }
      const active = wantsToChange ? "" : getActiveShop();
      if (active) {
        setOpening(getRecentShops().find((shop) => shop.slug === active)?.name ?? active);
        setPhase("opening");
        router.replace(shopPath(active));
        return;
      }
      setPhase("ready");
    });
    return () => {
      cancelled = true;
    };
    // This must run once, when the page opens
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  if (phase !== "ready") {
    return (
      <div className="flex min-h-dvh items-center justify-center bg-primary px-4 text-on-primary" role="status">
        <p className="text-xl font-bold">{phase === "opening" && opening ? t("entry.opening", { name: opening }) : t("common.loading")}</p>
      </div>
    );
  }

  return (
    <div className="flex min-h-dvh flex-col bg-hero">
      <SiteHeader>
        <LanguageSelect compact />
      </SiteHeader>

      <PageContainer as="main" size="form" className="flex flex-1 items-center justify-center">
        <FormCard wide dark>
          <section aria-labelledby="entry-title">
          <h1 id="entry-title" className="mb-5 break-words text-display font-black leading-[0.98] text-primary">
            {t("entry.title")}
          </h1>
          <ShopFinder onDark />

          <div className="my-5 border-t border-cream/25" role="separator" />

          <div className="flex flex-wrap gap-x-5">
            <Link href="/owner/login/" className="inline-flex min-h-11 items-center font-semibold text-cream underline decoration-primary/75 underline-offset-4">
              {t("entry.shopkeeperLogin")}
            </Link>
            <Link href="/owner/signup/" className="inline-flex min-h-11 items-center font-semibold text-cream underline decoration-primary/75 underline-offset-4">
              {t("entry.shopkeeperSignup")}
            </Link>
          </div>
          </section>
        </FormCard>
      </PageContainer>
    </div>
  );
}
