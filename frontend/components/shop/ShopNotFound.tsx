"use client";

// shop/ShopNotFound.tsx
// Job of this file: the page for a /s/<shop id> address that has no shop. It says so in the
// chosen language and offers the Shop ID box (so the customer can fix a typing mistake) and a
// link to sign up as a shopkeeper.

import Link from "next/link";
import LanguageSelect from "@/components/LanguageSelect";
import ShopFinder from "@/components/entry/ShopFinder";
import { useI18n } from "@/lib/i18n";
import { NoResultsIcon } from "../Icons";
import { FormCard, PageContainer, SiteHeader } from "../layout";
import { EmptyArt } from "./CartPanel";

export default function ShopNotFound({ slug }: { slug: string }) {
  const { t } = useI18n();
  return (
    <div className="min-h-dvh">
      <SiteHeader size="form">
        <LanguageSelect compact />
      </SiteHeader>
      <PageContainer as="main" size="form" className="space-y-6">
        <div className="text-center">
          <EmptyArt Icon={NoResultsIcon} />
          <h1 className="mt-4 text-2xl font-bold">{t("entry.notFoundTitle")}</h1>
          <p className="mt-1 break-words text-muted">{t("entry.notFoundText", { slug })}</p>
        </div>
        <FormCard className="anim-pop">
          <p className="mb-3 font-semibold">{t("entry.tryAnother")}</p>
          <ShopFinder />
        </FormCard>
        <p className="text-center">
          <Link href="/owner/signup/" className="inline-flex min-h-11 items-center font-semibold text-action underline">
            {t("entry.shopkeeperSignup")}
          </Link>
        </p>
      </PageContainer>
    </div>
  );
}
