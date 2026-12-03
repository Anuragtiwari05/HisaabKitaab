"use client";

// Invoice.tsx
// Job of this file: the bill itself, drawn like a printed invoice.
//   header   : shop name (with address and phone if set), bill number, date and period
//   bill to  : the customer's name and phone
//   table    : one row per day of purchases (date, items bought, total for the day)
//   payments : every payment in the range
//   summary  : previous balance, total purchases, total paid and the balance due
// It looks the same on screen and on paper. The "invoice" class lets the
// print stylesheet in globals.css remove colours and backgrounds when printing.

import { formatDayFull, formatRupees } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import { showPhone } from "@/lib/phone";
import type { Bill } from "@/lib/types";

// Shared look of the table cells: thin dark borders, like a paper invoice
const HEAD = "border border-ink/60 bg-subtle px-3 py-2 text-left text-sm font-semibold uppercase tracking-wide";
const CELL = "border border-ink/40 px-3 py-2 align-top";

export default function Invoice({ bill }: { bill: Bill }) {
  const { t, locale } = useI18n();
  const { shop, customer, summary } = bill;
  const day = (iso: string) => formatDayFull(iso, locale);
  const due = summary.balance_due;

  return (
    <article className="invoice mx-auto max-w-[210mm] border border-line-strong bg-surface p-6 text-ink md:p-10">
      {/* Header: the shop on the left, the bill details on the right */}
      <header className="flex flex-wrap items-start justify-between gap-4 border-b-2 border-ink pb-4">
        <div className="min-w-0">
          <h2 className="text-page font-black leading-tight">{shop.name}</h2>
          {shop.address && <p className="whitespace-pre-line">{shop.address}</p>}
          {shop.phone && (
            <p>
              {t("bill.phone")}: {shop.phone}
            </p>
          )}
        </div>
        <div className="text-right">
          <p className="text-xl font-bold uppercase tracking-widest">{t("bill.title")}</p>
          <dl className="mt-1 text-sm">
            <div className="flex justify-end gap-2">
              <dt className="text-muted">{t("bill.number")}:</dt>
              <dd className="font-semibold">{bill.bill_number}</dd>
            </div>
            <div className="flex justify-end gap-2">
              <dt className="text-muted">{t("bill.date")}:</dt>
              <dd className="font-semibold">{day(bill.bill_date)}</dd>
            </div>
            <div className="flex justify-end gap-2">
              <dt className="text-muted">{t("bill.period")}:</dt>
              <dd className="font-semibold">{t("bill.periodText", { start: day(bill.range.start), end: day(bill.range.end) })}</dd>
            </div>
          </dl>
        </div>
      </header>

      {/* Who the bill is for */}
      <section className="mt-4" aria-label={t("bill.billTo")}>
        <p className="text-sm font-semibold uppercase tracking-wide text-muted">{t("bill.billTo")}</p>
        <p className="text-lg font-semibold">{customer.name}</p>
        {customer.phone && (
          <p>
            {t("bill.phone")}: {showPhone(customer.phone)}
          </p>
        )}
        {customer.address && <p className="whitespace-pre-line">{customer.address}</p>}
      </section>

      {/* Purchases: ONE ROW PER DAY */}
      <section className="mt-5">
        <table className="w-full border-collapse border border-ink/60">
          <thead>
            <tr>
              <th className={`${HEAD} w-32`}>{t("bill.colDate")}</th>
              <th className={HEAD}>{t("bill.colItems")}</th>
              <th className={`${HEAD} w-40 text-right`}>{t("bill.colTotal")}</th>
            </tr>
          </thead>
          <tbody>
            {bill.purchases.length === 0 && (
              <tr>
                <td className={`${CELL} text-muted`} colSpan={3}>
                  {t("bill.noPurchases")}
                </td>
              </tr>
            )}
            {bill.purchases.map((row) => (
              <tr key={row.date} className="break-inside-avoid">
                <td className={`${CELL} whitespace-nowrap`}>{day(row.date)}</td>
                <td className={`${CELL} break-words`}>{row.items || <span className="text-muted">{t("bill.noItems")}</span>}</td>
                <td className={`${CELL} text-right tabular-nums`}>{formatRupees(row.total)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>

      {/* Payments received in the range */}
      <section className="mt-5">
        <h3 className="mb-1 font-semibold">{t("bill.payments")}</h3>
        {bill.payments.length === 0 ? (
          <p className="text-muted">{t("bill.noPayments")}</p>
        ) : (
          <table className="w-full border-collapse border border-ink/60">
            <thead>
              <tr>
                <th className={HEAD}>{t("bill.colDate")}</th>
                <th className={`${HEAD} w-40 text-right`}>{t("bill.colAmount")}</th>
              </tr>
            </thead>
            <tbody>
              {bill.payments.map((payment, index) => (
                <tr key={`${payment.date}-${index}`} className="break-inside-avoid">
                  <td className={CELL}>{day(payment.date)}</td>
                  <td className={`${CELL} text-right tabular-nums`}>{formatRupees(payment.amount)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </section>

      {/* Summary: the balance due is bold and easy to spot */}
      <section className="mt-5 flex justify-end break-inside-avoid" aria-label={t("bill.summary")}>
        <table className="w-full max-w-sm border-collapse border border-ink/60">
          <tbody>
            <tr>
              <th className={`${CELL} text-left font-normal`}>{t("bill.previousBalance")}</th>
              <td className={`${CELL} text-right tabular-nums`}>{formatRupees(summary.previous_balance)}</td>
            </tr>
            <tr>
              <th className={`${CELL} text-left font-normal`}>{t("bill.totalPurchases")}</th>
              <td className={`${CELL} text-right tabular-nums`}>{formatRupees(summary.total_purchases)}</td>
            </tr>
            <tr>
              <th className={`${CELL} text-left font-normal`}>{t("bill.totalPaid")}</th>
              <td className={`${CELL} text-right tabular-nums`}>{formatRupees(summary.total_paid)}</td>
            </tr>
            <tr className="border-t-2 border-ink">
              <th className={`${CELL} bg-subtle text-left text-lg font-bold`}>{due < 0 ? t("bill.advancePaid") : t("bill.balanceDue")}</th>
              <td className={`${CELL} bg-subtle text-right text-lg font-bold tabular-nums`}>{formatRupees(Math.abs(due))}</td>
            </tr>
          </tbody>
        </table>
      </section>

      <footer className="mt-8 border-t border-line-strong pt-3 text-center text-sm text-muted">{t("bill.thanks")}</footer>
    </article>
  );
}
