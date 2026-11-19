"use client";

// credits/page.tsx
// Job of this file: the public "Photo credits" page (/credits/). Pictures from Wikimedia
// Commons are free to use, but their licences (CC BY, CC BY-SA) require that the author is
// named, so every picture is listed here with its author, its licence and a link to its page.
// The list is the file /images/credits.json, which is written by app/commons_images.py
// together with the pictures. The category pictures were supplied by the shop owner.
// It is a plain static page: no login and no database.

import Link from "next/link";
import LanguageSelect from "@/components/LanguageSelect";
import { PageContainer, SiteHeader } from "@/components/layout";
import { EmptyState, ErrorBox, ListSkeleton, Card, PageTitle } from "@/components/ui";
import { useI18n } from "@/lib/i18n";
import { useAsync } from "@/lib/useAsync";

interface Credit {
  file: string;
  product: string;
  title: string;
  author: string;
  license: string;
  license_url: string;
  source_url: string;
}

/** Reads the credits file that sits next to the pictures. */
async function loadCredits(): Promise<Credit[]> {
  const response = await fetch("/images/credits.json");
  if (!response.ok) return [];
  const body = (await response.json()) as { commons?: Credit[] };
  return body.commons ?? [];
}

export default function CreditsPage() {
  const { t } = useI18n();
  // loadCredits is a plain function outside the component, so it is the same on every render
  const { data, error, loading, reload } = useAsync(loadCredits);

  return (
    <div className="min-h-dvh">
      <SiteHeader size="narrow">
        <Link href="/" className="inline-flex min-h-11 items-center font-bold hover:underline">
          {t("shop.backToShop")}
        </Link>
        <LanguageSelect compact />
      </SiteHeader>

      <PageContainer as="main" size="narrow">
        <PageTitle title={t("credits.title")} subtitle={`${t("credits.intro")} ${t("credits.categories")}`} />

        {loading && !data && <ListSkeleton rows={4} />}
        {error !== undefined && <ErrorBox messageKey="credits.loadFailed" onRetry={reload} />}
        {data && data.length === 0 && (
          <Card>
            <EmptyState title={t("credits.empty")} text="" />
          </Card>
        )}

        {data && data.length > 0 && (
          <ul className="divide-y divide-line overflow-hidden rounded-lg border border-line bg-surface shadow-card">
            {data.map((credit) => (
              <li key={credit.file} className="flex items-start gap-3 p-3">
                {/* eslint-disable-next-line @next/next/no-img-element -- a small static picture */}
                <img src={credit.file} alt="" loading="lazy" className="size-16 shrink-0 rounded-lg object-cover" />
                <div className="min-w-0 text-sm">
                  <p className="text-base font-semibold">{credit.product}</p>
                  <p>
                    <span className="text-muted">{t("credits.author")}:</span> {credit.author}
                  </p>
                  <p>
                    <span className="text-muted">{t("credits.license")}:</span>{" "}
                    {credit.license_url ? (
                      <a href={credit.license_url} target="_blank" rel="noopener noreferrer" className="text-action underline">
                        {credit.license}
                      </a>
                    ) : (
                      credit.license
                    )}
                    {" · "}
                    <a href={credit.source_url} target="_blank" rel="noopener noreferrer" className="text-action underline">
                      {t("credits.source")}
                    </a>
                  </p>
                </div>
              </li>
            ))}
          </ul>
        )}
      </PageContainer>
    </div>
  );
}
