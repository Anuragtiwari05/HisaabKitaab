"use client";

// settings/page.tsx
// Job of this file: the Settings screen (/admin/settings/). Three panels, all for the logged in
// shop only: shop details, change password, recovery codes. The settings are read once from the
// server; after a save the new values are kept here so the other panels stay in step.

import { useState } from "react";
import PasswordPanel from "@/components/PasswordPanel";
import RecoveryPanel from "@/components/RecoveryPanel";
import SettingsForm from "@/components/SettingsForm";
import { ErrorBox, ListSkeleton, PageTitle } from "@/components/ui";
import { getShopSettings } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import type { OwnerShop } from "@/lib/types";
import { useAsync } from "@/lib/useAsync";
import { PageContainer } from "@/components/layout";

export default function SettingsPage() {
  const { t } = useI18n();
  const { data, error, loading, reload } = useAsync(getShopSettings);
  // What was saved or made on this page; until then the loaded values are used
  const [saved, setSaved] = useState<OwnerShop | null>(null);
  const [newCodeCount, setNewCodeCount] = useState<number | null>(null);
  const shop = saved ?? data ?? null;
  const codesLeft = newCodeCount ?? data?.recovery_codes_left ?? 0;

  return (
    <PageContainer size="default">
      <PageTitle title={t("settings.title")} subtitle={t("settings.subtitle")} />

      {/* The title is at the left like on every page; the forms keep a comfortable reading width */}
      <div className="max-w-3xl space-y-6">
        {loading && !shop && <ListSkeleton rows={4} />}
        {error !== undefined && !shop && <ErrorBox error={error} onRetry={reload} />}

        {shop && (
          <>
            <SettingsForm shop={shop} onSaved={setSaved} />
            <PasswordPanel />
            <RecoveryPanel shop={{ slug: shop.slug, name: shop.name }} codesLeft={codesLeft} onNewCodes={setNewCodeCount} />
          </>
        )}
      </div>
    </PageContainer>
  );
}
