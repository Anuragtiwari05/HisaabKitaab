"use client";

// shop/ShopHeader.tsx
// Job of this file: the yellow header of the customer shop.
//   Top row  : the shop name and a short line on the left. On the right: the language
//              switcher (English, Hindi, Marathi), the shop login button and the cart
//              button with the item count. On wide screens the white search bar sits in this row too.
//   Phones   : the search bar is a second row that stays stuck to the top of the
//              screen while the products scroll (the category chips stick under it).
//              The shop login button is a small icon button, so the header stays clean.
//   Login    : "Shop login" opens the owner login page with THIS shop's Shop ID filled in.
//              If the owner of this shop is already logged in, the button says "Dashboard"
//              and opens /admin/dashboard.
//   Change   : "Change shop" goes back to the home page, where another Shop ID can be typed.
// All text on the yellow is the dark text colour (white on yellow would be unreadable).

import Link from "next/link";
import { useEffect, useState } from "react";
import { getLoginStatus } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import { clearActiveShop } from "@/lib/recent-shops";
import { ArrowLeftRight } from "lucide-react";
import { CartIcon, ChartIcon, SearchIcon, StoreIcon } from "../Icons";
import { PageContainer } from "../layout";
import LanguageSelect from "../LanguageSelect";

function SearchBox({ query, onQuery, id }: { query: string; onQuery: (text: string) => void; id: string }) {
  const { t } = useI18n();
  return (
    <div className="relative">
      <label htmlFor={id} className="sr-only">
        {t("shop.searchLabel")}
      </label>
      <SearchIcon width={20} height={20} className="pointer-events-none absolute left-3.5 top-1/2 -translate-y-1/2 text-muted" />
      <input
        id={id}
        type="search"
        value={query}
        onChange={(event) => onQuery(event.target.value)}
        placeholder={t("shop.searchPlaceholder")}
        autoComplete="off"
        className="min-h-12 w-full rounded-lg border border-line bg-white pl-11 pr-3 text-ink placeholder:text-muted"
      />
    </div>
  );
}

/**
 * The shopkeeper entrance in the navbar: "Shop login" (or "Dashboard" when the shopkeeper is
 * already logged in). On phones it is an icon button with an aria label.
 */
function ShopkeeperButton({ slug }: { slug: string }) {
  const { t } = useI18n();
  const [loggedIn, setLoggedIn] = useState(false);

  // Ask the server once whether this browser is logged in as the shopkeeper
  useEffect(() => {
    let cancelled = false;
    getLoginStatus()
      .then((status) => {
        // "Dashboard" only for the owner of THIS shop; another shop's owner sees the normal login button
        if (!cancelled) setLoggedIn(status.logged_in && status.shop?.slug === slug);
      })
      .catch(() => {
        // If the server cannot be reached, the button simply stays "Shop login"
      });
    return () => {
      cancelled = true;
    };
  }, [slug]);

  const label = loggedIn ? t("shop.dashboard") : t("shop.shopLogin");
  const Icon = loggedIn ? ChartIcon : StoreIcon;
  return (
    <Link
      href={loggedIn ? "/admin/dashboard/" : `/owner/login/?shop=${encodeURIComponent(slug)}`}
      aria-label={loggedIn ? t("shop.dashboardAria") : t("shop.shopLoginAria")}
      className="inline-flex size-11 shrink-0 items-center justify-center gap-2 rounded-full border border-ink/40 bg-white text-ink hover:bg-yellow-light sm:inline-flex sm:w-auto sm:px-4"
    >
      <Icon width={20} height={20} />
      <span className="hidden text-sm font-semibold sm:inline">{label}</span>
    </Link>
  );
}

/** Goes back to the home page to pick another shop (the shop used last is forgotten, so the home page stays open). */
function ChangeShopButton() {
  const { t } = useI18n();
  return (
    <Link
      href="/?change=1"
      onClick={clearActiveShop}
      aria-label={t("entry.changeShopAria")}
      className="inline-flex size-11 shrink-0 items-center justify-center gap-2 rounded-full border border-ink/40 bg-white text-ink hover:bg-yellow-light lg:w-auto lg:px-4"
    >
      <ArrowLeftRight width={20} height={20} aria-hidden="true" />
      <span className="hidden text-sm font-semibold lg:inline">{t("entry.changeShop")}</span>
    </Link>
  );
}

export default function ShopHeader({
  slug,
  shopName,
  itemCount,
  showSearch,
  query,
  onQuery,
  onCart,
  isHome,
  hasHero,
}: {
  /** The Shop ID of the shop on screen. */
  slug: string;
  shopName: string;
  itemCount: number;
  showSearch: boolean;
  query: string;
  onQuery: (text: string) => void;
  onCart: () => void;
  /** True on the shop page (the shop name is then the h1 title). */
  isHome: boolean;
  hasHero: boolean;
}) {
  const { t } = useI18n();
  const name = shopName || t("shop.defaultName");
  const nameClass = "break-words font-display text-xl font-black leading-tight sm:truncate sm:text-2xl";
  return (
    <>
      <header className="bg-header text-on-primary shadow-header">
        <PageContainer size="full" flush className="grid min-h-16 grid-cols-[minmax(0,1fr)_auto_auto_auto] items-center gap-2 py-2 sm:flex sm:gap-3">
          <div className="col-span-full min-w-0 flex-1 lg:flex-none lg:basis-72">
            {isHome && !hasHero ? <h1 className={nameClass}>{name}</h1> : <p className={nameClass}>{name}</p>}
            {!hasHero && <p className="hidden truncate text-sm sm:block">{t("shop.tagline")}</p>}
          </div>

          {/* Wide screens: the search bar is in the top row */}
          {showSearch ? (
            <div className="hidden max-w-2xl flex-1 lg:block">
              <SearchBox query={query} onQuery={onQuery} id="shop-search" />
            </div>
          ) : (
            <div className="hidden flex-1 lg:block" />
          )}

          <LanguageSelect compact />
          <ChangeShopButton />
          <ShopkeeperButton slug={slug} />

          <button
            type="button"
            onClick={onCart}
            aria-label={t("shop.cartLabel", { count: itemCount })}
            className={`relative flex size-12 shrink-0 items-center justify-center rounded-full border border-ink/40 bg-white text-ink hover:bg-yellow-light ${isHome ? "xl:hidden" : ""}`}
          >
            <CartIcon width={24} height={24} />
            {itemCount > 0 && (
              <span className="absolute -right-1.5 -top-1.5 min-w-6 rounded-full bg-action px-1.5 text-center text-sm font-bold leading-6 text-white">
                {itemCount}
              </span>
            )}
          </button>
        </PageContainer>
      </header>

      {/* Phones and tablets: the search bar is its own row and sticks to the top */}
      {showSearch && (
        <div className="sticky top-0 z-40 flex h-16 items-center bg-primary px-4 sm:px-6 lg:hidden">
          <div className="w-full">
            <SearchBox query={query} onQuery={onQuery} id="shop-search-mobile" />
          </div>
        </div>
      )}
    </>
  );
}
