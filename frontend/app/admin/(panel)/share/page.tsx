"use client";

// share/page.tsx
// Job of this file: the Share screen (/admin/share/): the link, the QR code, the PNG download, the
// printable poster and the WhatsApp message of the logged in shop. It asks the server which shop
// this is (the login check answers with its Shop ID and name), then SharePanel does the rest.

import SharePanel from "@/components/SharePanel";
import { ErrorBox, ListSkeleton, PageHeader } from "@/components/ui";
import { checkSession } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import { useAsync } from "@/lib/useAsync";

export default function SharePage() {
  const { t } = useI18n();
  const { data, error, loading, reload } = useAsync(checkSession);

  return (
    <div className="mx-auto max-w-4xl px-4 py-5 print:max-w-none print:p-0">
      <div className="print:hidden">
        <PageHeader title={t("share.title")} subtitle={t("share.subtitle")} />
      </div>

      {loading && !data && <ListSkeleton rows={3} />}
      {error !== undefined && !data && <ErrorBox error={error} onRetry={reload} />}
      {data && <SharePanel slug={data.shop.slug} name={data.shop.name} />}
    </div>
  );
}
