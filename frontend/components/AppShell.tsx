"use client";

// AppShell.tsx
// Job of this file: the frame around every page.
//   Top bar (always): the app name on phones and the language drop down.
//   Desktop: a dark side bar on the left with the four screens.
//   Phone: a tab bar at the bottom with the same four screens.
// The page itself scrolls inside the middle part.

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, type ReactNode } from "react";
import { useI18n, type Key } from "@/lib/i18n";
import { BellIcon, BookIcon, ChartIcon, ChatIcon } from "./Icons";
import LanguageSelect from "./LanguageSelect";

const APP_NAME = "HisaabKitaab";

// The four main screens
const LINKS: { href: string; key: Key; Icon: typeof ChatIcon }[] = [
  { href: "/", key: "nav.chat", Icon: ChatIcon },
  { href: "/khata/", key: "nav.khata", Icon: BookIcon },
  { href: "/dashboard/", key: "nav.dashboard", Icon: ChartIcon },
  { href: "/reminders/", key: "nav.reminders", Icon: BellIcon },
];

export default function AppShell({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const { lang, t } = useI18n();

  // Tell the browser (and screen readers) which language the page is in
  useEffect(() => {
    document.documentElement.lang = lang;
  }, [lang]);

  /** True for the link of the page we are on. */
  const isActive = (href: string) => (href === "/" ? pathname === "/" : pathname.startsWith(href));

  return (
    <div className="flex h-dvh print:block print:h-auto">
      {/* Desktop side bar */}
      <aside className="hidden w-60 shrink-0 flex-col bg-sidebar text-white md:flex print:hidden">
        <div className="border-b border-white/10 px-5 py-4">
          <p className="text-xl font-bold leading-tight">{APP_NAME}</p>
          <p className="text-sm text-white/70">{t("app.tagline")}</p>
        </div>
        <nav aria-label={t("nav.main")} className="flex-1 space-y-1 p-3">
          {LINKS.map(({ href, key, Icon }) => (
            <Link
              key={href}
              href={href}
              aria-current={isActive(href) ? "page" : undefined}
              className={`flex min-h-11 items-center gap-3 rounded-md px-3 font-medium ${
                isActive(href) ? "bg-sidebar-hover text-white" : "text-white/75 hover:bg-sidebar-hover hover:text-white"
              }`}
            >
              <Icon width={20} height={20} />
              {t(key)}
            </Link>
          ))}
        </nav>
      </aside>

      <div className="flex min-w-0 flex-1 flex-col print:block">
        {/* Top bar: the language drop down is always here */}
        <header className="flex h-14 shrink-0 items-center justify-between gap-3 border-b border-line bg-surface px-4 md:justify-end print:hidden">
          <p className="text-lg font-bold leading-tight text-brand md:hidden">{APP_NAME}</p>
          <LanguageSelect />
        </header>

        <main className="min-h-0 flex-1 overflow-y-auto print:overflow-visible">{children}</main>

        {/* Phone tab bar */}
        <nav aria-label={t("nav.main")} className="shrink-0 border-t border-line bg-surface md:hidden print:hidden">
          <ul className="grid grid-cols-4">
            {LINKS.map(({ href, key, Icon }) => (
              <li key={href}>
                <Link
                  href={href}
                  aria-current={isActive(href) ? "page" : undefined}
                  className={`flex min-h-16 flex-col items-center justify-center gap-0.5 text-sm font-medium ${
                    isActive(href) ? "border-t-2 border-brand text-brand" : "border-t-2 border-transparent text-muted"
                  }`}
                >
                  <Icon width={22} height={22} />
                  {t(key)}
                </Link>
              </li>
            ))}
          </ul>
        </nav>
      </div>
    </div>
  );
}
