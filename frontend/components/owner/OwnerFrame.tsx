"use client";

// owner/OwnerFrame.tsx
// Job of this file: the frame shared by the three owner pages (sign up, login, forgot password):
// a top bar with a link back to the home page and the language drop down, and a centred white
// card. It also tells the browser which language the page is in.

import { useEffect, type ReactNode } from "react";
import { useI18n } from "@/lib/i18n";
import LanguageSelect from "../LanguageSelect";
import { FormCard, PageContainer, SiteHeader } from "../layout";

export default function OwnerFrame({ children, wide = false }: { children: ReactNode; wide?: boolean }) {
  const { lang, t } = useI18n();

  useEffect(() => {
    document.documentElement.lang = lang;
  }, [lang]);

  return (
    <div className="flex min-h-dvh flex-col bg-hero">
      <SiteHeader brandLabel={t("owner.backHome")}>
        <LanguageSelect compact />
      </SiteHeader>
      <PageContainer as="main" size="form" className="flex flex-1 items-start justify-center md:items-center">
        <FormCard wide={wide}>{children}</FormCard>
      </PageContainer>
    </div>
  );
}
