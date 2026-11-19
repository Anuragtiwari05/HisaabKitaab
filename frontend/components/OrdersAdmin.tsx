"use client";

// OrdersAdmin.tsx
// Job of this file: the shopkeeper's Orders page (/admin/orders/).
//   - Orders newest first, with filters: all, new, confirmed, delivered, cancelled
//     (each with how many there are).
//   - Customer, phone, number of items, total, time and status for every order.
//   - Tap an order to open it: items, address, change the status, open the
//     customer's WhatsApp chat, add it to the khata as udhaar.
//   - The list refreshes by itself every 30 seconds, so new orders appear.
// On a phone the table becomes a simple list.

import { useCallback, useEffect, useState } from "react";
import { getOrderCounts, getOrders } from "@/lib/api";
import { formatDateTime, formatRupees } from "@/lib/format";
import { useI18n, type Key } from "@/lib/i18n";
import { announceOrdersChanged } from "@/lib/orders-events";
import { showPhone } from "@/lib/phone";
import type { OrderStatus } from "@/lib/types";
import { useAsync } from "@/lib/useAsync";
import { BookIcon } from "./Icons";
import OrderDrawer, { ORDER_STATUSES, OrderStatusTag } from "./OrderDrawer";
import { Avatar, EmptyState, ErrorBox, ListSkeleton, PageTitle, Card } from "./ui";
import { PageContainer } from "./layout";

type Filter = OrderStatus | "all";

export default function OrdersAdmin() {
  const { t, locale } = useI18n();
  const [filter, setFilter] = useState<Filter>("all");
  const [selectedId, setSelectedId] = useState<number | null>(null);

  const loadOrders = useCallback(() => getOrders(filter === "all" ? undefined : filter), [filter]);
  const orders = useAsync(loadOrders);
  const counts = useAsync(getOrderCounts);
  const { reload: reloadOrders } = orders;
  const { reload: reloadCounts } = counts;

  // New orders arrive while the page is open: look again every 30 seconds
  useEffect(() => {
    const timer = setInterval(() => {
      if (document.visibilityState === "visible") {
        reloadOrders();
        reloadCounts();
      }
    }, 30_000);
    return () => clearInterval(timer);
  }, [reloadOrders, reloadCounts]);

  const refreshAll = useCallback(() => {
    reloadOrders();
    reloadCounts();
    announceOrdersChanged();
  }, [reloadOrders, reloadCounts]);

  const closeDrawer = useCallback(() => setSelectedId(null), []);

  const total = counts.data ? ORDER_STATUSES.reduce((sum, status) => sum + counts.data![status], 0) : null;
  const tabs: { value: Filter; label: string }[] = [
    { value: "all", label: `${t("orders.all")}${total !== null ? ` (${total})` : ""}` },
    ...ORDER_STATUSES.map((status) => ({
      value: status as Filter,
      label: `${t(`orderStatus.${status}` as Key)}${counts.data ? ` (${counts.data[status]})` : ""}`,
    })),
  ];

  const list = orders.data ?? [];
  const label = (id: number, name: string) => t("orders.open", { id, name });

  return (
    <PageContainer size="default">
      <PageTitle title={t("orders.title")} subtitle={t("orders.subtitle")} />

      {/* Status filter: a row that scrolls sideways on small phones */}
      <div role="radiogroup" aria-label={t("orders.filterLabel")} className="mb-4 flex gap-2 overflow-x-auto pb-1">
        {tabs.map((tab) => {
          const selected = tab.value === filter;
          return (
            <button
              key={tab.value}
              type="button"
              role="radio"
              aria-checked={selected}
              onClick={() => setFilter(tab.value)}
              className={`min-h-11 shrink-0 whitespace-nowrap rounded-md border px-4 font-medium ${
                selected ? "border-brand bg-brand text-white" : "border-line-strong bg-surface hover:border-brand hover:bg-brand-soft"
              }`}
            >
              {tab.label}
            </button>
          );
        })}
      </div>

      {orders.loading && !orders.data && <ListSkeleton />}
      {orders.error !== undefined && <ErrorBox error={orders.error} onRetry={orders.reload} />}

      {orders.data && list.length === 0 && (
        <Card>
          {filter === "all" ? (
            <EmptyState title={t("orders.emptyTitle")} text={t("orders.emptyText")} />
          ) : (
            <EmptyState title={t("orders.emptyFilter")} text="" />
          )}
        </Card>
      )}

      {list.length > 0 && (
        <>
          {/* Wide screens: a table */}
          <Card flush className="hidden overflow-hidden xl:block">
            <table className="w-full border-collapse">
              <thead>
                <tr>
                  <th className="th">{t("orders.colOrder")}</th>
                  <th className="th">{t("orders.colCustomer")}</th>
                  <th className="th">{t("orders.colPhone")}</th>
                  <th className="th text-right">{t("orders.colItems")}</th>
                  <th className="th text-right">{t("orders.colTotal")}</th>
                  <th className="th">{t("orders.colTime")}</th>
                  <th className="th">{t("orders.colStatus")}</th>
                </tr>
              </thead>
              <tbody>
                {list.map((order) => (
                  <tr key={order.id} onClick={() => setSelectedId(order.id)} className="cursor-pointer hover:bg-brand-soft/60">
                    <td className="td font-semibold tabular-nums">
                      <button
                        type="button"
                        onClick={(event) => {
                          event.stopPropagation();
                          setSelectedId(order.id);
                        }}
                        aria-label={label(order.id, order.customer_name)}
                        className="text-left"
                      >
                        #{order.id}
                      </button>
                    </td>
                    <td className="td font-semibold">
                      <span className="flex items-center gap-2">
                        {order.customer_name}
                        {order.khata_added_at && (
                          <span title={t("orders.inKhata")} className="text-payment">
                            <BookIcon width={16} height={16} />
                            <span className="sr-only">{t("orders.inKhata")}</span>
                          </span>
                        )}
                      </span>
                    </td>
                    <td className="td tabular-nums">{showPhone(order.customer_phone)}</td>
                    <td className="td text-right tabular-nums">{order.item_count}</td>
                    <td className="td text-right font-semibold tabular-nums">{formatRupees(order.total)}</td>
                    <td className="td whitespace-nowrap">{formatDateTime(order.created_at, locale)}</td>
                    <td className="td">
                      <OrderStatusTag status={order.status} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </Card>

          {/* Phones: a simple list */}
          <ul className="divide-y divide-line overflow-hidden rounded-lg border border-line bg-surface shadow-card xl:hidden">
            {list.map((order) => (
              <li key={order.id}>
                <button
                  type="button"
                  onClick={() => setSelectedId(order.id)}
                  aria-label={label(order.id, order.customer_name)}
                  className="flex min-h-[76px] w-full items-center gap-3 px-3 py-3 text-left hover:bg-brand-soft/60"
                >
                  <Avatar name={order.customer_name} />
                  <span className="min-w-0 flex-1">
                    <span className="block truncate text-lg font-semibold">
                      #{order.id} {order.customer_name}
                    </span>
                    <span className="block truncate text-sm text-muted">
                      {t(order.item_count === 1 ? "orders.itemOne" : "orders.itemsCount", { count: order.item_count })} · {formatDateTime(order.created_at, locale)}
                    </span>
                    <span className="mt-1 block">
                      <OrderStatusTag status={order.status} />
                    </span>
                  </span>
                  <span className="text-lg font-semibold tabular-nums">{formatRupees(order.total)}</span>
                </button>
              </li>
            ))}
          </ul>
        </>
      )}

      {selectedId !== null && <OrderDrawer orderId={selectedId} onClose={closeDrawer} onChanged={refreshAll} />}
    </PageContainer>
  );
}
