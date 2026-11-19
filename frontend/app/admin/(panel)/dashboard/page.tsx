"use client";

// dashboard/page.tsx
// Job of this file: the Dashboard screen.
//   1. A period filter (7, 14 or 30 days) that applies to both charts.
//   2. The headline numbers: total udhaar outstanding (the one big figure),
//      customers who owe, overdue customers, today's udhaar and payments.
//   3. Two charts by day: udhaar given next to payments received, and how
//      the total outstanding is growing.
//   4. Two tables: the top 5 dues and the overdue customers.
//   5. An Orders section for the shop orders: four stat cards (orders in the range,
//      their total value, the average order, new orders waiting) and a bar graph of
//      orders per day, using the same 7 / 14 / 30 day buttons.

import Link from "next/link";
import { useCallback, useState } from "react";
import Chart, { type ChartPoint, type ChartSeries } from "@/components/Chart";
import { Amount, EmptyState, ErrorBox, PageTitle, Card, Segmented, Skeleton, Stat } from "@/components/ui";
import { getCustomers, getDailyStats, getOrderStats, getOverdue, getTopDues } from "@/lib/api";
import { formatDay, formatDayLong, formatRupees } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import { useAsync } from "@/lib/useAsync";
import { PageContainer } from "@/components/layout";
import { CountUp } from "@/components/motion";

type Range = 7 | 14 | 30;
const RANGES: Range[] = [7, 14, 30];

/** Loads the lists the dashboard needs at the same time. */
async function loadLists() {
  const [customers, topDues, overdue] = await Promise.all([getCustomers(), getTopDues(5), getOverdue()]);
  return { customers, topDues, overdue };
}

export default function DashboardPage() {
  const { t, locale } = useI18n();
  const [days, setDays] = useState<Range>(14);

  const lists = useAsync(loadLists);
  // A new loader (and so a new request) is made whenever the period changes
  const loadSeries = useCallback(() => getDailyStats(days), [days]);
  const stats = useAsync(loadSeries);
  // Orders per day for the same period (the Orders section)
  const loadOrders = useCallback(() => getOrderStats(days), [days]);
  const orderStats = useAsync(loadOrders);

  const owing = (lists.data?.customers ?? []).filter((customer) => customer.balance > 0);
  const series = stats.data ?? [];
  const today = series[series.length - 1];

  const points = (values: (point: (typeof series)[number]) => Record<string, number>): ChartPoint[] =>
    series.map((point) => ({
      key: point.date,
      label: formatDay(point.date, locale),
      longLabel: formatDayLong(point.date, locale),
      values: values(point),
    }));

  const dailySeries: ChartSeries[] = [
    { key: "credit", name: t("chart.given"), color: "var(--color-chart-credit)" },
    { key: "payment", name: t("chart.received"), color: "var(--color-chart-payment)" },
  ];
  const outstandingSeries: ChartSeries[] = [
    { key: "outstanding", name: t("chart.outstanding"), color: "var(--color-chart-line)" },
  ];

  const orderSeries: ChartSeries[] = [
    { key: "orders", name: t("chart.orders"), color: "var(--color-chart-orders)", outline: "var(--color-chart-orders-outline)" },
  ];
  const orderPoints: ChartPoint[] = (orderStats.data?.series ?? []).map((point) => ({
    key: point.date,
    label: formatDay(point.date, locale),
    longLabel: formatDayLong(point.date, locale),
    // "value" is not drawn as a bar; it is the rupee amount shown in the tooltip and the table
    values: { orders: point.orders, value: point.value },
  }));
  const orderSummary = orderStats.data?.summary;

  const retryAll = () => {
    lists.reload();
    stats.reload();
    orderStats.reload();
  };

  return (
    <PageContainer size="default">
      <PageTitle title={t("dashboard.title")} subtitle={t("dashboard.subtitle")} />

      {/* One row of filters above everything it controls */}
      <div className="mb-6">
        <Segmented
          label={t("dashboard.range")}
          value={days}
          onChange={setDays}
          options={RANGES.map((range) => ({ value: range, label: t("dashboard.lastDays", { days: range }) }))}
        />
      </div>

      {(lists.error !== undefined || stats.error !== undefined || orderStats.error !== undefined) && (
        <div className="mb-6">
          <ErrorBox error={lists.error ?? stats.error ?? orderStats.error} onRetry={retryAll} />
        </div>
      )}

      {/* Headline numbers */}
      <div className="grid gap-4 lg:grid-cols-3">
        <Card className="border-l-4 border-l-primary bg-hero-soft" from="left">
          {today ? (
            <Stat hero label={t("dashboard.outstanding")} value={<CountUp value={today.outstanding} format={formatRupees} />} tone="red" />
          ) : (
            <Skeleton className="h-20" />
          )}
        </Card>
        <Card className="lg:col-span-2" from="right" delay={50}>
          <div className="grid grid-cols-2 gap-4 md:grid-cols-4">
            <Stat label={t("dashboard.owing")} value={lists.data ? <CountUp value={owing.length} /> : "-"} />
            <Stat
              label={t("dashboard.overdue")}
              value={lists.data ? <CountUp value={lists.data.overdue.length} /> : "-"}
              tone={lists.data && lists.data.overdue.length > 0 ? "red" : "plain"}
            />
            <Stat label={t("dashboard.todayGiven")} value={today ? <CountUp value={today.credit} format={formatRupees} /> : "-"} tone="red" />
            <Stat label={t("dashboard.todayReceived")} value={today ? <CountUp value={today.payment} format={formatRupees} /> : "-"} tone="green" />
          </div>
        </Card>
      </div>

      {/* Charts. While reloading, the old chart stays visible and fades a little */}
      <div className={`mt-6 grid gap-4 lg:grid-cols-2 ${stats.loading && stats.data ? "opacity-60" : ""}`}>
        <Card from="left">
          {stats.data ? (
            <Chart
              kind="bars"
              title={t("dashboard.chartDaily")}
              series={dailySeries}
              points={points((p) => ({ credit: p.credit, payment: p.payment }))}
              showNet
            />
          ) : (
            <Skeleton className="h-72" />
          )}
        </Card>
        <Card from="right" delay={50}>
          {stats.data ? (
            <Chart
              kind="line"
              title={t("dashboard.chartOutstanding")}
              series={outstandingSeries}
              points={points((p) => ({ outstanding: p.outstanding }))}
            />
          ) : (
            <Skeleton className="h-72" />
          )}
        </Card>
      </div>

      {/* Orders from the shop */}
      <section aria-labelledby="orders-heading" className="mt-6">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
          <h2 id="orders-heading" className="text-lg font-bold">
            {t("dashboard.ordersTitle")}
          </h2>
          <Link
            href="/admin/orders/"
            className="inline-flex min-h-11 items-center rounded-lg border border-line-strong bg-surface px-4 font-medium hover:border-leaf hover:bg-leaf-light"
          >
            {t("dashboard.openOrders")}
          </Link>
        </div>
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <Card>
            <Stat label={t("dashboard.ordersInRange")} value={orderSummary ? <CountUp value={orderSummary.orders} /> : "-"} />
          </Card>
          <Card>
            <Stat label={t("dashboard.ordersValue")} value={orderSummary ? <CountUp value={orderSummary.total_value} format={formatRupees} /> : "-"} />
          </Card>
          <Card>
            <Stat label={t("dashboard.ordersAverage")} value={orderSummary ? <CountUp value={orderSummary.average_value} format={formatRupees} /> : "-"} />
          </Card>
          <Card>
            <Stat
              label={t("dashboard.ordersWaiting")}
              value={orderSummary ? <CountUp value={orderSummary.new_orders} /> : "-"}
              tone={orderSummary && orderSummary.new_orders > 0 ? "red" : "plain"}
            />
          </Card>
        </div>
        <Card className={`mt-4 ${orderStats.loading && orderStats.data ? "opacity-60" : ""}`}>
          {orderStats.data ? (
            <Chart
              kind="bars"
              title={t("chart.ordersPerDay")}
              series={orderSeries}
              points={orderPoints}
              valueKind="count"
              extra={{ name: t("chart.orderValue"), value: (point) => point.values.value ?? 0 }}
            />
          ) : (
            <Skeleton className="h-72" />
          )}
        </Card>
      </section>

      {/* Tables */}
      <div className="mt-6 grid gap-4 lg:grid-cols-2">
        <Card title={t("dashboard.topDues")} flush>
          {!lists.data ? (
            <Skeleton className="m-4 h-40" />
          ) : lists.data.topDues.length === 0 ? (
            <EmptyState title={t("dashboard.emptyTop")} text="" />
          ) : (
            <table className="w-full border-collapse">
              <thead>
                <tr>
                  <th className="th w-12">{t("dashboard.colRank")}</th>
                  <th className="th">{t("khata.colCustomer")}</th>
                  <th className="th text-right">{t("khata.colBalance")}</th>
                </tr>
              </thead>
              <tbody>
                {lists.data.topDues.map((customer, index) => (
                  <tr key={customer.id}>
                    <td className="td text-muted tabular-nums">{index + 1}</td>
                    <td className="td font-semibold">{customer.name}</td>
                    <td className="td text-right">
                      <Amount value={customer.balance} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </Card>

        <Card title={t("dashboard.overdueList")} flush>
          {!lists.data ? (
            <Skeleton className="m-4 h-40" />
          ) : lists.data.overdue.length === 0 ? (
            <EmptyState title={t("dashboard.emptyOverdue")} text="" />
          ) : (
            <table className="w-full border-collapse">
              <thead>
                <tr>
                  <th className="th">{t("khata.colCustomer")}</th>
                  <th className="th">{t("khata.colLastPayment")}</th>
                  <th className="th text-right">{t("khata.colBalance")}</th>
                </tr>
              </thead>
              <tbody>
                {lists.data.overdue.map((customer) => (
                  <tr key={customer.id}>
                    <td className="td font-semibold">{customer.name}</td>
                    <td className="td text-muted">{t("dashboard.noDay", { days: customer.days_overdue ?? 0 })}</td>
                    <td className="td text-right">
                      <Amount value={customer.balance} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </Card>
      </div>
    </PageContainer>
  );
}
