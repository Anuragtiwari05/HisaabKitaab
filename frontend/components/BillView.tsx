"use client";

// BillView.tsx
// Job of this file: the bill screen (opened as /admin/bill/?customer=12).
// It has two parts:
//   1. Controls (hidden when printing): a period picker (All time, Last 30 days,
//      This month, Custom), the Print / Download PDF button, and Share on WhatsApp.
//      If the customer has no phone number, a form to add one is shown instead.
//      The WhatsApp text and the public "View full bill" link are made by the
//      backend (app/messages.py and app/bill_links.py); this page only opens them.
//   2. The invoice itself (see Invoice.tsx), which is what gets printed.

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useCallback, useState } from "react";
import { getBill } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import { cleanPhone } from "@/lib/phone";
import type { Bill } from "@/lib/types";
import { useAsync } from "@/lib/useAsync";
import ContactForm from "./ContactForm";
import Invoice from "./Invoice";
import { PrinterIcon, WhatsAppIcon } from "./Icons";
import { EmptyState, ErrorBox, ListSkeleton, Card, Segmented } from "./ui";
import { inputClass, PageContainer } from "./layout";

type RangeChoice = "all" | "30" | "month" | "custom";

/** Today's date in India as "YYYY-MM-DD". */
function todayInIndia(): string {
  return new Intl.DateTimeFormat("en-CA", { timeZone: "Asia/Kolkata" }).format(new Date());
}

/** Moves a "YYYY-MM-DD" date by some days (works on the calendar date only). */
function addDays(isoDay: string, days: number): string {
  const moved = new Date(`${isoDay}T00:00:00Z`);
  moved.setUTCDate(moved.getUTCDate() + days);
  return moved.toISOString().slice(0, 10);
}

/** Turns the chosen period into the start and end dates to ask for (none means no limit). */
function datesFor(choice: RangeChoice, customStart: string, customEnd: string): { start?: string; end?: string } {
  const today = todayInIndia();
  if (choice === "30") return { start: addDays(today, -29), end: today };
  if (choice === "month") return { start: `${today.slice(0, 8)}01`, end: today };
  if (choice === "custom") return { start: customStart || undefined, end: customEnd || undefined };
  return {};
}

export default function BillView() {
  const { t, lang } = useI18n();
  const customerId = Number(useSearchParams().get("customer"));

  const [choice, setChoice] = useState<RangeChoice>("all");
  const [customStart, setCustomStart] = useState("");
  const [customEnd, setCustomEnd] = useState("");
  const [copied, setCopied] = useState(false);

  const { start, end } = datesFor(choice, customStart, customEnd);
  const badRange = Boolean(start && end && start > end);

  // A new loader (and so a new request) is made whenever the customer or the period changes
  const load = useCallback((): Promise<Bill | null> => {
    if (!customerId || badRange) return Promise.resolve(null);
    return getBill(customerId, start, end, lang);
  }, [customerId, badRange, start, end, lang]);
  const { data: bill, error, loading, reload } = useAsync(load);

  if (!customerId) {
    return (
      <PageContainer size="default">
        <Card>
          <EmptyState title={t("bill.missing")} text="" actionHref="/admin/khata/" actionLabel={t("bill.back")} />
        </Card>
      </PageContainer>
    );
  }

  const options: { value: RangeChoice; label: string }[] = [
    { value: "all", label: t("bill.rangeAll") },
    { value: "30", label: t("bill.range30") },
    { value: "month", label: t("bill.rangeMonth") },
    { value: "custom", label: t("bill.rangeCustom") },
  ];

  // The ready-made WhatsApp link (null when the customer has no valid phone number)
  const phone = bill ? cleanPhone(bill.customer.phone ?? "") : null;
  const whatsappLink = bill?.share?.whatsapp_url ?? null;

  /** Copies the public bill link, so it can be pasted anywhere (an SMS, an email). */
  const copyLink = async () => {
    if (!bill?.share) return;
    try {
      await navigator.clipboard.writeText(bill.share.url);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      // The browser blocked copying: the link is still in the WhatsApp message
    }
  };

  const dateInput = inputClass.replace("w-full", "w-auto");

  return (
    <PageContainer size="default" className="print:max-w-none print:p-0">
      {/* Everything inside this block is hidden when the bill is printed */}
      <div className="mb-4 space-y-4 print:hidden">
        <Link href="/admin/khata/" className="inline-flex min-h-11 items-center font-medium text-brand hover:underline">
          {t("bill.back")}
        </Link>

        <Card>
          <div className="flex flex-wrap items-end gap-4">
            <Segmented label={t("bill.rangeLabel")} value={choice} onChange={setChoice} options={options} />
            {choice === "custom" && (
              <div className="flex flex-wrap items-end gap-3">
                <label className="block">
                  <span className="mb-1 block text-sm text-muted">{t("bill.from")}</span>
                  <input type="date" value={customStart} max={customEnd || undefined} onChange={(e) => setCustomStart(e.target.value)} className={dateInput} />
                </label>
                <label className="block">
                  <span className="mb-1 block text-sm text-muted">{t("bill.to")}</span>
                  <input type="date" value={customEnd} min={customStart || undefined} onChange={(e) => setCustomEnd(e.target.value)} className={dateInput} />
                </label>
              </div>
            )}
          </div>
          {badRange && (
            <p role="alert" className="mt-3 text-credit">
              {t("bill.badRange")}
            </p>
          )}

          <div className="mt-4 flex flex-wrap gap-3">
            <button
              type="button"
              onClick={() => window.print()}
              disabled={!bill}
              className="inline-flex min-h-12 items-center gap-2 rounded-md bg-brand px-6 font-semibold text-white hover:bg-brand-dark disabled:opacity-50"
            >
              <PrinterIcon width={20} height={20} />
              {t("bill.print")}
            </button>
            {whatsappLink && (
              <a
                href={whatsappLink}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex min-h-12 items-center gap-2 rounded-lg bg-action px-6 font-semibold text-white hover:bg-action-dark"
              >
                <WhatsAppIcon width={20} height={20} />
                {t("bill.share")}
              </a>
            )}
            {bill?.share && (
              <button
                type="button"
                onClick={copyLink}
                className="inline-flex min-h-12 items-center gap-2 rounded-lg border border-line-strong bg-surface px-6 font-semibold hover:border-leaf hover:bg-leaf-light"
              >
                {copied ? t("bill.copied") : t("bill.copyLink")}
              </button>
            )}
          </div>
        </Card>

        {/* No valid phone number: ask for it instead of offering the WhatsApp button */}
        {bill && !phone && (
          <Card title={t("bill.addPhoneTitle")}>
            <p className="mb-4 text-muted">{t("bill.addPhoneText")}</p>
            <ContactForm customerId={bill.customer.id} phone={bill.customer.phone} address={bill.customer.address} onSaved={reload} />
          </Card>
        )}
      </div>

      {loading && !bill && <ListSkeleton rows={4} />}
      {error !== undefined && <ErrorBox error={error} onRetry={reload} />}
      {/* While a new period loads, the old bill stays visible but faded, so nothing jumps */}
      {bill && (
        <div aria-busy={loading} className={loading ? "opacity-50 transition-opacity print:opacity-100" : "transition-opacity"}>
          <Invoice bill={bill} />
        </div>
      )}
    </PageContainer>
  );
}
