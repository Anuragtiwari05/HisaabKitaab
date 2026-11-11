"use client";

// PublicBill.tsx
// Job of this file: the read only bill behind the "View full bill" link that is sent
// on WhatsApp (opened as /bill/?t=TOKEN). Anyone with the link can see THIS ONE bill and
// download or print it. There is no menu and no login, and nothing else can be reached
// from here. The link is signed by the server, so it cannot be guessed or edited, and it
// stops working after 30 days (see app/bill_links.py).

import { useSearchParams } from "next/navigation";
import { useCallback } from "react";
import { ApiError, getPublicBill } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import type { Bill } from "@/lib/types";
import { useAsync } from "@/lib/useAsync";
import Invoice from "./Invoice";
import { PrinterIcon } from "./Icons";
import LanguageSelect from "./LanguageSelect";
import { ErrorBox, ListSkeleton, Panel } from "./ui";

export default function PublicBill() {
  const { t } = useI18n();
  const token = useSearchParams().get("t") ?? "";
  const load = useCallback((): Promise<Bill | null> => (token ? getPublicBill(token) : Promise.resolve(null)), [token]);
  const { data: bill, error, loading, reload } = useAsync(load);

  // A bad or expired link answers 404; a missing token is the same thing for the visitor
  const invalid = (!token && !loading) || (error instanceof ApiError && error.code === "notFound");

  return (
    <div className="min-h-dvh">
      <header className="flex h-14 items-center justify-between gap-3 bg-primary px-4 text-on-primary print:hidden">
        <p className="text-lg font-bold">HisaabKitaab</p>
        <LanguageSelect />
      </header>

      <main className="mx-auto max-w-4xl px-4 py-5 print:max-w-none print:p-0">
        {loading && !bill && <ListSkeleton rows={4} />}

        {invalid && (
          <Panel>
            <p role="alert" className="py-6 text-center text-lg font-semibold">
              {t("publicBill.invalid")}
            </p>
          </Panel>
        )}
        {!invalid && error !== undefined && <ErrorBox error={error} onRetry={reload} />}

        {bill && (
          <>
            <div className="mb-4 flex flex-wrap items-center justify-between gap-3 print:hidden">
              <p className="text-muted">{t("publicBill.readOnly")}</p>
              <button
                type="button"
                onClick={() => window.print()}
                className="inline-flex min-h-12 items-center gap-2 rounded-lg bg-action px-5 font-semibold text-white hover:bg-action-dark"
              >
                <PrinterIcon width={20} height={20} />
                {t("bill.print")}
              </button>
            </div>
            <Invoice bill={bill} />
          </>
        )}
      </main>
    </div>
  );
}
