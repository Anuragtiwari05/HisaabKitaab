"use client";

// AdminShell.tsx
// Job of this file: the frame around every shopkeeper page.
//   1. Login check: it asks the server "am I logged in?" before showing anything.
//      Not logged in means the person is sent to /owner/login/. The answer also says
//      which shop this is, and the shop's name is shown in the frame.
//   2. Top bar (always): the shop name, "View shop" (the customer page of THIS shop), the language
//      drop down and the Log out button. On phones it also holds the Share and Settings icons.
//   3. Desktop: a dark side bar on the left with the six main screens (Chat, Khata, Products, Orders,
//      Dashboard, Share) and a "More" group (Reminders, Settings). Bills are opened from Khata, one per customer.
//      Phone: a tab bar at the bottom with the six main screens, and a "More" menu in the top bar.
//      The setup guide (/admin/setup) hides both, so a new owner sees only the guide.
//   4. A red badge on Orders shows how many orders are new.
// The page itself scrolls inside the middle part.

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useCallback, useEffect, useState, type ReactNode } from "react";
import { checkSession, getOrderCounts, logout, setUnauthorizedHandler } from "@/lib/api";
import { useI18n, type Key } from "@/lib/i18n";
import { onOrdersChanged } from "@/lib/orders-events";
import { BellIcon, BookIcon, BoxIcon, ChartIcon, ChatIcon, LogoutIcon, MoreIcon, ReceiptIcon, SettingsIcon, ShareIcon, StoreIcon } from "./Icons";
import { PageContainer } from "./layout";
import LanguageSelect from "./LanguageSelect";
import { ErrorBox, Skeleton } from "./ui";

const APP_NAME = "HisaabKitaab";

// The six main screens
const LINKS: { href: string; key: Key; Icon: typeof ChatIcon; badge?: "orders" }[] = [
  { href: "/admin/chat/", key: "nav.chat", Icon: ChatIcon },
  { href: "/admin/khata/", key: "nav.khata", Icon: BookIcon },
  { href: "/admin/products/", key: "nav.products", Icon: BoxIcon },
  { href: "/admin/orders/", key: "nav.orders", Icon: ReceiptIcon, badge: "orders" },
  { href: "/admin/dashboard/", key: "nav.dashboard", Icon: ChartIcon },
  { href: "/admin/share/", key: "nav.share", Icon: ShareIcon },
];

// The less used screens, grouped under "More"
const MORE_LINKS: { href: string; key: Key; Icon: typeof ChatIcon }[] = [
  { href: "/admin/reminders/", key: "nav.reminders", Icon: BellIcon },
  { href: "/admin/settings/", key: "nav.settings", Icon: SettingsIcon },
];

/** How many orders are new. Reloads when the page changes, when an order changes, and every minute. */
function useNewOrderCount(enabled: boolean, pathname: string): number {
  const [count, setCount] = useState(0);

  const refresh = useCallback(() => {
    getOrderCounts()
      .then((counts) => setCount(counts.new))
      .catch(() => {
        // The badge is only a hint, so a failed load is simply ignored
      });
  }, []);

  useEffect(() => {
    if (!enabled) return;
    refresh();
    const timer = setInterval(() => {
      if (document.visibilityState === "visible") refresh();
    }, 60_000);
    const stopListening = onOrdersChanged(refresh);
    return () => {
      clearInterval(timer);
      stopListening();
    };
  }, [enabled, refresh, pathname]);

  return count;
}

export default function AdminShell({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const { lang, t } = useI18n();
  // checking: asking the server, ready: logged in, failed: could not reach the server
  const [gate, setGate] = useState<"checking" | "ready" | "failed">("checking");
  const [gateError, setGateError] = useState<unknown>(null);
  // The shop this login belongs to (the answer of the login check)
  const [shop, setShop] = useState<{ slug: string; name: string } | null>(null);
  const [attempt, setAttempt] = useState(0);
  // The phone "More" menu: the page it was opened on (a new page closes it)
  const [menuOpenAt, setMenuOpenAt] = useState<string | null>(null);
  const menuOpen = menuOpenAt === pathname;
  const newOrders = useNewOrderCount(gate === "ready", pathname);

  // Tell the browser (and screen readers) which language the page is in
  useEffect(() => {
    document.documentElement.lang = lang;
  }, [lang]);

  // Any private request that answers 401 (for example after the 7 days) opens the login page
  useEffect(() => {
    setUnauthorizedHandler(() => router.replace("/owner/login/"));
    return () => setUnauthorizedHandler(null);
  }, [router]);

  // The login check
  useEffect(() => {
    let cancelled = false;
    checkSession()
      .then((session) => {
        if (cancelled) return;
        setShop(session.shop);
        setGate("ready");
      })
      .catch((error: unknown) => {
        if (cancelled) return;
        setGateError(error);
        setGate("failed");
      });
    return () => {
      cancelled = true;
    };
  }, [attempt]);

  const retry = () => {
    setGate("checking");
    setAttempt((count) => count + 1);
  };

  /** Ends the session, then goes to the login page. */
  const logOut = () => {
    logout()
      .catch(() => {
        // Even if the request fails, leave: the cookie expires by itself
      })
      .finally(() => router.replace("/owner/login/"));
  };

  /** True for the link of the page we are on. */
  const isActive = (href: string) => pathname.startsWith(href);
  const moreActive = MORE_LINKS.some((link) => isActive(link.href));
  // The setup guide has the whole screen to itself: no side bar, no tab bar
  const focused = pathname.startsWith("/admin/setup");

  // Nothing private is drawn until the server says we are logged in
  if (gate !== "ready") {
    return (
      <div className="mx-auto max-w-md space-y-3 px-4 py-8" role="status" aria-label={t("common.loading")}>
        {gate === "failed" ? (
          // A 401 is already on its way to the login page, so only other problems show here
          <ErrorBox error={gateError} onRetry={retry} />
        ) : (
          <>
            <Skeleton className="h-8 w-48" />
            <Skeleton className="h-24" />
            <Skeleton className="h-24" />
          </>
        )}
      </div>
    );
  }

  const badge = (link: (typeof LINKS)[number], phone: boolean) =>
    link.badge === "orders" && newOrders > 0 ? (
      <span
        aria-label={t("nav.newOrders", { count: newOrders })}
        className={`inline-flex min-w-5 items-center justify-center rounded-full bg-credit px-1.5 text-xs font-bold leading-5 text-white ${
          phone ? "absolute left-1/2 top-1.5 ml-2" : "ml-auto"
        }`}
      >
        {newOrders > 99 ? "99+" : newOrders}
      </span>
    ) : null;

  const topButton =
    "inline-flex min-h-11 min-w-11 items-center justify-center gap-2 rounded-md border border-on-primary/30 bg-surface px-3 font-medium hover:border-brand hover:bg-brand-soft";

  return (
    <div className="flex h-dvh print:block print:h-auto">
      {/* Desktop side bar */}
      <aside className={`${focused ? "hidden" : "hidden md:flex"} w-60 shrink-0 flex-col bg-sidebar text-white print:hidden`}>
        <div className="flex h-16 shrink-0 flex-col justify-center border-b border-white/10 px-6">
          <p className="text-xl font-bold leading-tight">{APP_NAME}</p>
          <p className="truncate text-sm font-medium text-primary">{shop?.name ?? t("nav.shopFallback")}</p>
        </div>
        <nav aria-label={t("nav.main")} className="flex-1 space-y-1 p-3">
          {LINKS.map((link) => (
            <Link
              key={link.href}
              href={link.href}
              aria-current={isActive(link.href) ? "page" : undefined}
              className={`flex min-h-11 items-center gap-3 rounded-full px-3 font-medium ${
                isActive(link.href) ? "bg-primary text-on-primary" : "text-white/80 hover:bg-sidebar-hover hover:text-white"
              }`}
            >
              <link.Icon width={20} height={20} />
              {t(link.key)}
              {badge(link, false)}
            </Link>
          ))}
          {/* Less used screens. Open by itself when one of them is the page on screen. */}
          <details open={moreActive} className="mt-2 border-t border-white/10 pt-2">
            <summary className="flex min-h-11 cursor-pointer list-none items-center gap-3 rounded-full px-3 font-medium text-white/80 hover:bg-sidebar-hover hover:text-white [&::-webkit-details-marker]:hidden">
              <MoreIcon width={20} height={20} />
              {t("nav.more")}
            </summary>
            <div className="mt-1 space-y-1">
              {MORE_LINKS.map((link) => (
                <Link
                  key={link.href}
                  href={link.href}
                  aria-current={isActive(link.href) ? "page" : undefined}
                  className={`flex min-h-11 items-center gap-3 rounded-full pl-6 pr-3 font-medium ${
                    isActive(link.href) ? "bg-primary text-on-primary" : "text-white/80 hover:bg-sidebar-hover hover:text-white"
                  }`}
                >
                  <link.Icon width={20} height={20} />
                  {t(link.key)}
                </Link>
              ))}
            </div>
          </details>
        </nav>
      </aside>

      <div className="flex min-w-0 flex-1 flex-col print:block">
        {/* Top bar: the shop link, language drop down and log out are always here */}
        <header className="relative z-20 shrink-0 bg-header text-on-primary shadow-header print:hidden">
          {/* Same container as the page under it, so the buttons end where the page content ends */}
          <PageContainer size="default" flush className="flex h-16 items-center justify-end gap-2 min-[420px]:justify-between md:justify-end">
            <p className="hidden min-w-0 truncate text-lg font-bold leading-tight min-[420px]:block md:hidden">
              {shop?.name ?? APP_NAME}
            </p>
            <div className="flex items-center gap-2">
              <Link href={shop ? `/s/${shop.slug}/` : "/"} aria-label={t("nav.viewShop")} className={topButton}>
                <StoreIcon width={18} height={18} />
                <span className="hidden md:inline">{t("nav.viewShop")}</span>
              </Link>
              {/* Phones only (the side bar has "More" on computers) */}
              {!focused && (
                <div className="relative md:hidden">
                  <button
                    type="button"
                    onClick={() => setMenuOpenAt(menuOpen ? null : pathname)}
                    aria-expanded={menuOpen}
                    aria-label={t("nav.more")}
                    className={`${topButton} ${moreActive || menuOpen ? "border-brand bg-brand-soft" : ""}`}
                  >
                    <MoreIcon width={18} height={18} />
                  </button>
                  {menuOpen && (
                    <ul className="absolute right-0 top-full z-50 mt-1 min-w-44 rounded-md border border-line bg-surface py-1 shadow-card-hover">
                      {MORE_LINKS.map((link) => (
                        <li key={link.href}>
                          <Link
                            href={link.href}
                            aria-current={isActive(link.href) ? "page" : undefined}
                            className={`flex min-h-11 items-center gap-3 px-4 font-medium hover:bg-brand-soft ${isActive(link.href) ? "text-brand" : ""}`}
                          >
                            <link.Icon width={18} height={18} />
                            {t(link.key)}
                          </Link>
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
              )}
              <LanguageSelect compact />
              <button type="button" onClick={logOut} aria-label={t("nav.logout")} className={topButton}>
                <LogoutIcon width={18} height={18} />
                <span className="hidden md:inline">{t("nav.logout")}</span>
              </button>
            </div>
          </PageContainer>
        </header>

        <main className="min-h-0 flex-1 overflow-y-auto print:overflow-visible">{children}</main>

        {/* Phone tab bar */}
        <nav aria-label={t("nav.main")} className={`shrink-0 border-t border-sidebar-hover bg-sidebar text-cream md:hidden print:hidden ${focused ? "hidden" : ""}`}>
          <ul className="grid grid-cols-[repeat(4,minmax(0,1fr))_minmax(4.5rem,1.2fr)_minmax(0,1fr)]">
            {LINKS.map((link) => (
              <li key={link.href} className="relative min-w-0">
                <Link
                  href={link.href}
                  aria-current={isActive(link.href) ? "page" : undefined}
                  className={`flex min-h-16 flex-col items-center justify-center gap-0.5 px-0 text-xs font-medium leading-tight ${
                    isActive(link.href) ? "border-t-2 border-primary text-primary" : "border-t-2 border-transparent text-cream"
                  }`}
                >
                  <link.Icon width={22} height={22} />
                  <span className="max-w-full break-words text-center">{t(link.key)}</span>
                </Link>
                {badge(link, true)}
              </li>
            ))}
          </ul>
        </nav>
      </div>
    </div>
  );
}
