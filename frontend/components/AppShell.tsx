"use client";

// AppShell.tsx
// Job of this file: the frame around every page.
//   Phone:   a header on top and a navigation bar at the bottom.
//   Desktop: a side bar on the left with the same links.
// The page itself scrolls inside the middle part.

import Link from "next/link";
import { usePathname } from "next/navigation";
import type { ReactNode } from "react";
import { BellIcon, BookIcon, ChartIcon, ChatIcon } from "./Icons";

const APP_NAME = "HisaabKitaab";
const TAGLINE = "Udhaar ka hisaab, ab aasaan";

// The four main screens
const LINKS = [
  { href: "/", label: "Chat", Icon: ChatIcon },
  { href: "/khata/", label: "Khata", Icon: BookIcon },
  { href: "/dashboard/", label: "Dashboard", Icon: ChartIcon },
  { href: "/reminders/", label: "Reminders", Icon: BellIcon },
];

/** Name and tagline of the app. */
function Brand() {
  return (
    <div>
      <p className="text-xl font-extrabold leading-tight text-brand">{APP_NAME}</p>
      <p className="text-sm text-muted">{TAGLINE}</p>
    </div>
  );
}

export default function AppShell({ children }: { children: ReactNode }) {
  const pathname = usePathname();

  /** True for the link of the page we are on. */
  const isActive = (href: string) => (href === "/" ? pathname === "/" : pathname.startsWith(href));

  return (
    <div className="flex h-dvh flex-col md:flex-row">
      {/* Phone header */}
      <header className="shrink-0 border-b border-line bg-surface px-4 py-3 md:hidden">
        <Brand />
      </header>

      {/* Desktop side bar */}
      <nav aria-label="Main" className="hidden w-64 shrink-0 flex-col gap-1 border-r border-line bg-surface p-4 md:flex">
        <div className="mb-6 px-2 pt-2">
          <Brand />
        </div>
        {LINKS.map(({ href, label, Icon }) => (
          <Link
            key={href}
            href={href}
            aria-current={isActive(href) ? "page" : undefined}
            className={`flex min-h-12 items-center gap-3 rounded-xl px-3 font-semibold ${
              isActive(href) ? "bg-brand-soft text-brand" : "text-muted hover:bg-canvas hover:text-ink"
            }`}
          >
            <Icon />
            {label}
          </Link>
        ))}
      </nav>

      {/* The page */}
      <main className="min-h-0 flex-1 overflow-y-auto">{children}</main>

      {/* Phone bottom navigation */}
      <nav aria-label="Main" className="shrink-0 border-t border-line bg-surface md:hidden">
        <ul className="grid grid-cols-4">
          {LINKS.map(({ href, label, Icon }) => (
            <li key={href}>
              <Link
                href={href}
                aria-current={isActive(href) ? "page" : undefined}
                className={`flex min-h-16 flex-col items-center justify-center gap-0.5 text-sm font-semibold ${
                  isActive(href) ? "text-brand" : "text-muted"
                }`}
              >
                <Icon />
                {label}
              </Link>
            </li>
          ))}
        </ul>
      </nav>
    </div>
  );
}
