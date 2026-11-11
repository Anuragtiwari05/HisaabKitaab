"use client";

// entry/EntryView.tsx
// Job of this file: the home page "/". HisaabKitaab hosts many shops, so "/" is where a person
// says who they are:
//   Customer     types a Shop ID (or taps one of the last 5 shops) and opens that shop at /s/<id>/.
//                If this browser already has a shop it used last, the page opens it by itself
//                (the "Change shop" button in the shop comes back here with ?change=1 and stays).
//   Shop owner   logs in, or creates a shop. An owner who is already logged in sees a big
//                "Go to your dashboard" button, and "/" does not jump to a shop for them.
// The choice between the two is a drop down.

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { getLoginStatus } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import { getActiveShop, useRecentShops } from "@/lib/recent-shops";
import { shopPath } from "@/lib/shop-slug";
import type { LoginStatus } from "@/lib/types";
import LanguageSelect from "../LanguageSelect";
import { StoreIcon } from "../Icons";
import ShopFinder from "./ShopFinder";

type Role = "customer" | "owner";

export default function EntryView() {
  const { t, lang } = useI18n();
  const router = useRouter();
  const recent = useRecentShops();
  const [role, setRole] = useState<Role>("customer");
  const [status, setStatus] = useState<LoginStatus | null>(null);
  // "deciding" while we look for a saved shop and the owner login; "opening" while we jump to the saved shop
  const [phase, setPhase] = useState<"deciding" | "opening" | "ready">("deciding");
  const [opening, setOpening] = useState("");

  useEffect(() => {
    document.documentElement.lang = lang;
  }, [lang]);

  useEffect(() => {
    let cancelled = false;
    const wantsToChange = new URLSearchParams(window.location.search).has("change");
    const active = getActiveShop();

    getLoginStatus()
      .catch(() => ({ logged_in: false, shop: null }) as LoginStatus)
      .then((loginStatus) => {
        if (cancelled) return;
        setStatus(loginStatus);
        if (loginStatus.logged_in) setRole("owner");
        // A customer with a saved shop goes straight to it, unless they asked to change shop
        if (active && !wantsToChange && !loginStatus.logged_in) {
          setOpening(recent.find((shop) => shop.slug === active)?.name ?? active);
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
        <p className="text-xl font-bold">{phase === "opening" ? t("entry.opening", { name: opening }) : t("common.loading")}</p>
      </div>
    );
  }

  return (
    <div className="min-h-dvh">
      <header className="bg-primary text-on-primary">
        <div className="mx-auto flex max-w-3xl items-center justify-between gap-3 px-4 py-3">
          <p className="text-2xl font-extrabold">HisaabKitaab</p>
          <LanguageSelect compact />
        </div>
      </header>

      <main className="mx-auto max-w-xl px-4 py-8">
        <h1 className="text-2xl font-bold leading-tight sm:text-3xl">{t("entry.tagline")}</h1>

        <div className="mt-6">
          <label htmlFor="entry-role" className="mb-1 block font-semibold">
            {t("entry.iAm")}
          </label>
          <select
            id="entry-role"
            value={role}
            onChange={(event) => setRole(event.target.value as Role)}
            className="min-h-12 w-full rounded-xl border border-line-strong bg-white px-3 text-lg font-semibold text-ink"
          >
            <option value="customer">{t("entry.customer")}</option>
            <option value="owner">{t("entry.owner")}</option>
          </select>
        </div>

        <div className="mt-6 rounded-2xl border border-line bg-surface p-5">
          {role === "customer" ? (
            <ShopFinder />
          ) : status?.logged_in && status.shop ? (
            <div>
              <p className="text-lg font-semibold">{t("entry.loggedInAs", { name: status.shop.name })}</p>
              <Link
                href="/admin/dashboard/"
                className="mt-4 flex min-h-12 w-full items-center justify-center rounded-xl bg-action px-5 text-lg font-bold text-white hover:bg-action-dark"
              >
                {t("entry.goDashboard")}
              </Link>
              <Link
                href={shopPath(status.shop.slug)}
                className="mt-3 flex min-h-12 w-full items-center justify-center gap-2 rounded-xl border border-line-strong bg-white px-5 font-semibold hover:border-action hover:bg-yellow-light"
              >
                <StoreIcon width={20} height={20} />
                {t("entry.openMyShop")}
              </Link>
            </div>
          ) : (
            <div>
              <p className="text-muted">{t("entry.ownerHelp")}</p>
              <Link
                href="/owner/login/"
                className="mt-4 flex min-h-12 w-full items-center justify-center rounded-xl bg-action px-5 text-lg font-bold text-white hover:bg-action-dark"
              >
                {t("entry.shopLogin")}
              </Link>
              <Link
                href="/owner/signup/"
                className="mt-3 flex min-h-12 w-full items-center justify-center rounded-xl border border-line-strong bg-white px-5 font-semibold hover:border-action hover:bg-yellow-light"
              >
                {t("entry.createShop")}
              </Link>
              <p className="mt-2 text-center text-sm text-muted">{t("entry.createHelp")}</p>
            </div>
          )}
        </div>
      </main>
    </div>
  );
}
