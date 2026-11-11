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
import { EmptyState, ErrorBox, ListSkeleton, Panel } from "@/components/ui";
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
      <header className="flex h-14 items-center justify-between gap-3 bg-primary px-4 text-on-primary">
        <Link href="/" className="inline-flex min-h-11 items-center font-bold">
          {t("shop.backToShop")}
        </Link>
        <LanguageSelect compact />
      </header>

      <main className="mx-auto max-w-4xl px-4 py-5">
        <h1 className="mb-2 text-[26px] font-bold">{t("credits.title")}</h1>
        <p className="mb-1 text-muted">{t("credits.intro")}</p>
        <p className="mb-4 text-muted">{t("credits.categories")}</p>

        {loading && !data && <ListSkeleton rows={4} />}
        {error !== undefined && <ErrorBox messageKey="credits.loadFailed" onRetry={reload} />}
        {data && data.length === 0 && (
          <Panel>
            <EmptyState title={t("credits.empty")} text="" />
          </Panel>
        )}

        {data && data.length > 0 && (
          <ul className="divide-y divide-line overflow-hidden rounded-xl border border-line bg-surface">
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
      </main>
    </div>
  );
}
