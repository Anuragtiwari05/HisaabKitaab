"use client";

// CustomerDrawer.tsx
// Job of this file: the full picture of ONE customer, opened from the Khata
// list. It slides in from the right (full screen on a phone) and shows:
//   - who they are and what they owe now
//   - totals: udhaar given, paid so far, balance, number of entries
//   - contact details (phone and address) that can be edited
//   - a chart of udhaar and payments on each day
//   - every entry in a table, with the balance after each one
// Esc, the close button or a tap outside closes it.

import { useCallback, useEffect, useRef } from "react";
import BillLink from "./BillLink";
import { getCustomer } from "@/lib/api";
import { formatDate, formatDay, formatDayLong, formatRupees } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import type { Customer } from "@/lib/types";
import { useAsync } from "@/lib/useAsync";
import Chart, { type ChartPoint, type ChartSeries } from "./Chart";
import ContactForm from "./ContactForm";
import { CloseIcon } from "./Icons";
import { Amount, Avatar, BalanceWord, EmptyState, ErrorBox, ListSkeleton, Card, Stat } from "./ui";

const MAX_CHART_DAYS = 30;

export default function CustomerDrawer({
  customer,
  onClose,
  onChanged,
}: {
  customer: Customer;
  onClose: () => void;
  /** Called after the phone or address was saved, so the list behind can refresh. */
  onChanged: () => void;
}) {
  const { t, locale } = useI18n();
  const closeRef = useRef<HTMLButtonElement>(null);
  // useCallback keeps the loader function the same between renders
  const load = useCallback(() => getCustomer(customer.name), [customer.name]);
  const { data, error, loading, reload } = useAsync(load);

  // Move the keyboard focus into the panel, and close it with the Esc key
  useEffect(() => {
    closeRef.current?.focus();
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  // Prefer the freshest data from the backend (the phone may have just changed)
  const summary = data?.summary ?? customer;

  const series: ChartSeries[] = [
    { key: "credit", name: t("chart.given"), color: "var(--color-chart-credit)" },
    { key: "payment", name: t("chart.received"), color: "var(--color-chart-payment)" },
  ];
  // Only days that had entries, the latest ones if there are many
  const points: ChartPoint[] = (data?.daily ?? []).slice(-MAX_CHART_DAYS).map((day) => ({
    key: day.date,
    label: formatDay(day.date, locale),
    longLabel: formatDayLong(day.date, locale),
    values: { credit: day.credit, payment: day.payment },
  }));

  return (
    <div className="anim-fade fixed inset-0 z-50 flex justify-end bg-black/40" onClick={onClose}>
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="drawer-title"
        onClick={(event) => event.stopPropagation()}
        className="anim-drawer h-full w-full overflow-y-auto bg-canvas md:max-w-2xl"
      >
        {/* Header stays visible while scrolling */}
        <header className="sticky top-0 z-10 flex items-center gap-3 border-b border-line bg-surface px-4 py-3">
          <Avatar name={summary.name} size="lg" />
          <div className="min-w-0 flex-1">
            <h2 id="drawer-title" className="truncate text-xl font-semibold leading-tight">
              {summary.name}
            </h2>
            <p className="text-muted">
              <Amount value={summary.balance} /> <BalanceWord value={summary.balance} />
            </p>
          </div>
          <button
            ref={closeRef}
            type="button"
            onClick={onClose}
            aria-label={t("common.close")}
            className="flex size-11 shrink-0 items-center justify-center rounded-md border border-line-strong hover:bg-subtle"
          >
            <CloseIcon />
          </button>
        </header>

        <div className="space-y-4 p-4">
          {loading && !data && <ListSkeleton rows={3} />}
          {error !== undefined && <ErrorBox error={error} onRetry={reload} />}

          {data && (
            <Card reveal={false} title={t("customer.overview")} action={<BillLink customer={summary} />}>
              <div className="grid grid-cols-2 gap-4 md:grid-cols-4">
                <Stat label={t("customer.totalCredit")} value={formatRupees(data.totals.total_credit)} tone="red" />
                <Stat label={t("customer.totalPaid")} value={formatRupees(data.totals.total_payment)} tone="green" />
                <Stat
                  label={t("customer.balance")}
                  value={formatRupees(Math.abs(data.totals.balance))}
                  tone={data.totals.balance > 0 ? "red" : "green"}
                />
                <Stat label={t("customer.entries")} value={data.totals.entries} />
              </div>
              <dl className="mt-4 flex flex-wrap gap-x-8 gap-y-1 border-t border-line pt-3 text-sm text-muted">
                <div className="flex gap-2">
                  <dt>{t("customer.lastPayment")}:</dt>
                  <dd className="font-medium text-ink">{formatDate(summary.last_payment, locale, t("common.never"))}</dd>
                </div>
                <div className="flex gap-2">
                  <dt>{t("customer.firstEntry")}:</dt>
                  <dd className="font-medium text-ink">{formatDate(summary.first_credit, locale, "-")}</dd>
                </div>
              </dl>
            </Card>
          )}

          <Card reveal={false} title={t("customer.contact")}>
            <ContactForm
              customerId={summary.id}
              phone={summary.phone}
              address={summary.address}
              onSaved={() => {
                reload();
                onChanged();
              }}
            />
          </Card>

          {data && (
            <Card reveal={false}>
              <Chart kind="bars" title={t("customer.chartTitle")} series={series} points={points} height={220} showNet />
            </Card>
          )}

          {data && (
            <Card reveal={false} title={t("customer.history")} flush>
              {data.history.length === 0 ? (
                <EmptyState title={t("customer.noHistory")} text="" />
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full min-w-[420px] border-collapse">
                    <thead>
                      <tr>
                        <th className="th">{t("customer.colDate")}</th>
                        <th className="th">{t("customer.colType")}</th>
                        <th className="th text-right">{t("customer.colAmount")}</th>
                        <th className="th text-right">{t("customer.colBalance")}</th>
                      </tr>
                    </thead>
                    <tbody>
                      {data.history.map((txn, index) => {
                        const isCredit = txn.type === "credit";
                        return (
                          <tr key={index}>
                            <td className="td">
                              <span className="block whitespace-nowrap">{formatDate(txn.created_at, locale, "-")}</span>
                              {txn.items && <span className="block text-sm text-muted">{txn.items}</span>}
                            </td>
                            <td className="td">
                              <span
                                className={`inline-block rounded border px-2 py-0.5 text-sm font-semibold ${
                                  isCredit
                                    ? "border-credit/30 bg-credit-soft text-credit"
                                    : "border-payment/30 bg-payment-soft text-payment"
                                }`}
                              >
                                {isCredit ? t("customer.credit") : t("customer.payment")}
                              </span>
                            </td>
                            <td className={`td text-right font-semibold tabular-nums ${isCredit ? "text-credit" : "text-payment"}`}>
                              {isCredit ? "+" : "-"}
                              {formatRupees(txn.amount)}
                            </td>
                            <td className="td text-right tabular-nums">{formatRupees(txn.balance_after)}</td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              )}
            </Card>
          )}
        </div>
      </div>
    </div>
  );
}
