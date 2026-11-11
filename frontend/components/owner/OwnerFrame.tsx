"use client";

// owner/OwnerFrame.tsx
// Job of this file: the frame shared by the three owner pages (sign up, login, forgot password):
// a top bar with a link back to the home page and the language drop down, and a centred white
// card. It also tells the browser which language the page is in.

import Link from "next/link";
import { useEffect, type ReactNode } from "react";
import { useI18n } from "@/lib/i18n";
import LanguageSelect from "../LanguageSelect";

export default function OwnerFrame({ children, wide = false }: { children: ReactNode; wide?: boolean }) {
  const { lang, t } = useI18n();

  useEffect(() => {
    document.documentElement.lang = lang;
  }, [lang]);

  return (
    <div className="flex min-h-dvh flex-col">
      <header className="flex h-14 items-center justify-between gap-2 px-4">
        <Link href="/" className="inline-flex min-h-11 items-center font-medium text-brand hover:underline">
          {t("owner.backHome")}
        </Link>
        <LanguageSelect />
      </header>
      <main className="flex flex-1 items-start justify-center px-4 pb-10 pt-4 md:items-center md:pt-0">
        <div className={`w-full rounded-md border border-line bg-surface p-6 ${wide ? "max-w-lg" : "max-w-sm"}`}>
          <p className="text-2xl font-bold text-brand">HisaabKitaab</p>
          {children}
        </div>
      </main>
    </div>
  );
}
