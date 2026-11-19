"use client";

// OrderDrawer.tsx
// Job of this file: the full picture of ONE order, opened from the Orders
// list. It slides in from the right (full screen on a phone) and shows the
// customer, the address, every item with its price at order time, and the
// total. The shopkeeper can:
//   - change the status (new, confirmed, delivered, cancelled)
//   - open the customer's WhatsApp chat
//   - add the order to the khata as ONE udhaar entry (only once per order)
// Esc, the close button or a tap outside closes it.

import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";
import { addOrderToKhata, ApiError, errorKey, getOrder, setOrderStatus } from "@/lib/api";
import { formatDateTime, formatRupees } from "@/lib/format";
import { useI18n, type Key } from "@/lib/i18n";
import { announceOrdersChanged } from "@/lib/orders-events";
import { showPhone } from "@/lib/phone";
import type { OrderStatus } from "@/lib/types";
import { useAsync } from "@/lib/useAsync";
import { BookIcon, CloseIcon, WhatsAppIcon } from "./Icons";
import { ErrorBox, ListSkeleton, Card } from "./ui";

export const ORDER_STATUSES: OrderStatus[] = ["new", "confirmed", "delivered", "cancelled"];

// Colours for each order status
const STATUS_STYLES: Record<OrderStatus, string> = {
  new: "bg-info-soft text-info border-info/30",
  confirmed: "bg-brand-soft text-brand border-brand/30",
  delivered: "bg-payment-soft text-payment border-payment/30",
  cancelled: "bg-subtle text-muted border-line-strong",
};

/** A small rectangular tag for an order status. */
export function OrderStatusTag({ status }: { status: OrderStatus }) {
  const { t } = useI18n();
  return (
    <span className={`inline-block rounded border px-2 py-0.5 text-sm font-semibold ${STATUS_STYLES[status]}`}>
      {t(`orderStatus.${status}` as Key)}
    </span>
  );
}

export default function OrderDrawer({
  orderId,
  onClose,
  onChanged,
}: {
  orderId: number;
  onClose: () => void;
  /** Called after a status change or a khata entry, so the list behind can refresh. */
  onChanged: () => void;
}) {
  const { t, locale } = useI18n();
  const closeRef = useRef<HTMLButtonElement>(null);
  const load = useCallback(() => getOrder(orderId), [orderId]);
  const { data: order, error, loading, reload } = useAsync(load);
  const [busy, setBusy] = useState<"status" | "khata" | null>(null);
  const [message, setMessage] = useState<{ kind: "ok" | "error"; text: string } | null>(null);

  // Move the keyboard focus into the panel, and close it with the Esc key
  useEffect(() => {
    closeRef.current?.focus();
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  const changeStatus = async (status: OrderStatus) => {
    if (!order || status === order.status || busy) return;
    setBusy("status");
    setMessage(null);
    try {
      await setOrderStatus(order.id, status);
      reload();
      onChanged();
      announceOrdersChanged();
    } catch (problem) {
      setMessage({ kind: "error", text: t(errorKey(problem)) });
    } finally {
      setBusy(null);
    }
  };

  const addToKhata = async () => {
    if (!order || busy) return;
    setBusy("khata");
    setMessage(null);
    try {
      const result = await addOrderToKhata(order.id);
      const text = t("orders.addedToKhata", { amount: formatRupees(result.amount), name: result.customer_name });
      setMessage({ kind: "ok", text: result.new_customer ? `${text} ${t("orders.newCustomer")}` : text });
      reload();
      onChanged();
    } catch (problem) {
      // 409 means: already in the khata, or the order is cancelled
      const text =
        problem instanceof ApiError && problem.code === "conflict"
          ? t(order.status === "cancelled" ? "orders.cancelledNoKhata" : "orders.alreadyInKhata")
          : t(errorKey(problem));
      setMessage({ kind: "error", text });
      reload();
    } finally {
      setBusy(null);
    }
  };

  const inKhata = Boolean(order?.khata_added_at);
  const detail = (label: string, value: string | null) =>
    value ? (
      <div>
        <dt className="text-sm font-medium text-muted">{label}</dt>
        <dd className="whitespace-pre-wrap break-words">{value}</dd>
      </div>
    ) : null;

  return (
    <div className="anim-fade fixed inset-0 z-50 flex justify-end bg-black/40" onClick={onClose}>
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="order-drawer-title"
        onClick={(event) => event.stopPropagation()}
        className="anim-drawer h-full w-full overflow-y-auto bg-canvas md:max-w-xl"
      >
        <header className="sticky top-0 z-10 flex items-center justify-between gap-3 border-b border-line bg-surface px-4 py-3">
          <div className="min-w-0">
            <h2 id="order-drawer-title" className="text-lg font-semibold leading-tight">
              {t("orders.detailTitle", { id: orderId })}
            </h2>
            {order && <p className="truncate text-muted">{formatDateTime(order.created_at, locale)}</p>}
          </div>
          <div className="flex items-center gap-3">
            {order && <OrderStatusTag status={order.status} />}
            <button
              ref={closeRef}
              type="button"
              onClick={onClose}
              aria-label={t("common.close")}
              className="flex size-11 items-center justify-center rounded-md hover:bg-subtle"
            >
              <CloseIcon width={22} height={22} />
            </button>
          </div>
        </header>

        <div className="space-y-4 p-4">
          {loading && !order && <ListSkeleton rows={4} />}
          {error !== undefined && !order && <ErrorBox error={error} onRetry={reload} />}

          {order && (
            <>
              {message && (
                <div
                  role={message.kind === "error" ? "alert" : "status"}
                  className={`rounded-md border px-4 py-3 font-medium ${
                    message.kind === "error" ? "border-credit/40 bg-credit-soft text-credit" : "border-payment/40 bg-payment-soft text-payment"
                  }`}
                >
                  {message.text}
                </div>
              )}

              <Card reveal={false} title={order.customer_name}>
                <dl className="space-y-3">
                  {detail(t("orders.colPhone"), showPhone(order.customer_phone))}
                  {detail(t("orders.address"), order.address)}
                  {detail(t("orders.landmark"), order.landmark)}
                  {detail(t("orders.note"), order.note)}
                </dl>
                <a
                  href={`https://wa.me/${order.customer_phone}`}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="mt-4 inline-flex min-h-11 items-center gap-2 rounded-md border border-line-strong bg-surface px-4 font-medium hover:border-brand hover:bg-brand-soft"
                >
                  <WhatsAppIcon width={18} height={18} />
                  {t("orders.whatsappCustomer")}
                </a>
              </Card>

              <Card reveal={false} flush title={t("orders.colItems")}>
                <table className="w-full border-collapse">
                  <thead>
                    <tr>
                      <th className="th">{t("orders.colProduct")}</th>
                      <th className="th text-right">{t("orders.colQty")}</th>
                      <th className="th text-right">{t("orders.total")}</th>
                    </tr>
                  </thead>
                  <tbody>
                    {order.items.map((item, index) => (
                      <tr key={`${item.product_id}-${index}`}>
                        <td className="td">
                          <span className="block font-medium">{item.product_name}</span>
                          <span className="text-sm text-muted">
                            {item.unit} · {formatRupees(item.price)}
                          </span>
                        </td>
                        <td className="td text-right tabular-nums">{item.quantity}</td>
                        <td className="td text-right font-semibold tabular-nums">{formatRupees(item.line_total)}</td>
                      </tr>
                    ))}
                  </tbody>
                  <tfoot>
                    <tr>
                      <td className="td text-lg font-semibold" colSpan={2}>
                        {t("orders.total")}
                      </td>
                      <td className="td text-right text-lg font-bold tabular-nums">{formatRupees(order.total)}</td>
                    </tr>
                  </tfoot>
                </table>
              </Card>

              <Card reveal={false} title={t("orders.changeStatus")}>
                {/* Four choices: two rows on a phone, one row on wider screens */}
                <div role="radiogroup" aria-label={t("orders.changeStatus")} className="grid grid-cols-2 gap-2 sm:grid-cols-4">
                  {ORDER_STATUSES.map((status) => {
                    const selected = status === order.status;
                    return (
                      <button
                        key={status}
                        type="button"
                        role="radio"
                        aria-checked={selected}
                        disabled={busy === "status"}
                        onClick={() => changeStatus(status)}
                        className={`min-h-11 rounded-md border px-3 font-medium disabled:opacity-60 ${
                          selected ? "border-brand bg-brand text-white" : "border-line-strong bg-surface hover:border-brand hover:bg-brand-soft"
                        }`}
                      >
                        {t(`orderStatus.${status}` as Key)}
                      </button>
                    );
                  })}
                </div>
              </Card>

              <Card reveal={false}>
                {inKhata ? (
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <p className="inline-flex items-center gap-2 font-semibold text-payment">
                      <BookIcon width={20} height={20} />
                      {t("orders.inKhata")}
                      <span className="font-normal text-muted">· {formatDateTime(order.khata_added_at as string, locale)}</span>
                    </p>
                    <Link
                      href="/admin/khata/"
                      className="inline-flex min-h-11 items-center rounded-md border border-line-strong bg-surface px-4 font-medium hover:border-brand hover:bg-brand-soft"
                    >
                      {t("orders.viewKhata")}
                    </Link>
                  </div>
                ) : (
                  <>
                    <button
                      type="button"
                      onClick={addToKhata}
                      disabled={busy !== null || order.status === "cancelled"}
                      className="inline-flex min-h-12 w-full items-center justify-center gap-2 rounded-md bg-brand px-4 font-semibold text-white hover:bg-brand-dark disabled:cursor-not-allowed disabled:opacity-50"
                    >
                      <BookIcon width={20} height={20} />
                      {busy === "khata" ? t("orders.adding") : t("orders.addToKhata")}
                    </button>
                    <p className="mt-2 text-muted">{order.status === "cancelled" ? t("orders.cancelledNoKhata") : t("orders.khataHelp")}</p>
                  </>
                )}
              </Card>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
