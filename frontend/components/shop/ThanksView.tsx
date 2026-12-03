"use client";

// shop/ThanksView.tsx
// Job of this file: the "Thank you" screen shown after an order was saved, in the
// chosen language. It shows the order number, the items and the total, the free delivery
// result, and a button to open WhatsApp again, because the browser may have blocked the
// window that opens by itself (the order only reaches the shop when the customer
// presses send in WhatsApp).

import { useEffect } from "react";
import { formatRupees } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import { localName, type Named } from "@/lib/names";
import type { PlacedOrder } from "@/lib/types";
import { CheckIcon, TruckIcon, WhatsAppIcon } from "../Icons";
import { PageContainer } from "../layout";
import { Card } from "../ui";

export default function ThanksView({
  order,
  customerName,
  namesById,
  onContinue,
}: {
  order: PlacedOrder;
  customerName: string;
  /** The shop's product names by id, to show each item in the chosen language (English if not found). */
  namesById: Map<number, Named>;
  onContinue: () => void;
}) {
  const { t, lang } = useI18n();

  useEffect(() => {
    window.scrollTo({ top: 0 });
  }, []);

  const firstName = customerName.trim().split(/\s+/)[0] ?? "";

  return (
    <PageContainer size="form" className="space-y-6">
      <Card className="text-center" bodyClassName="p-6" flush from="bottom">
        <span className="mx-auto flex size-14 items-center justify-center rounded-full bg-payment-soft text-payment">
          <CheckIcon width={30} height={30} />
        </span>
        <h1 className="mt-3 text-page font-black leading-tight">{firstName ? t("shop.thanks", { name: firstName }) : t("shop.thanksNoName")}</h1>
        <p className="mt-1 text-lg font-semibold tabular-nums">{t("shop.orderNumber", { id: order.order_id })}</p>
        <p className="mt-3 rounded-lg bg-yellow-light px-3 py-2 text-ink">{t("shop.oneMoreStep")}</p>
        {order.delivery?.free && (
          <p className="mt-3 inline-flex items-center gap-2 rounded-lg bg-payment-soft px-3 py-2 text-sm font-semibold text-payment">
            <TruckIcon width={18} height={18} />
            {t("shop.deliveryFree")}
          </p>
        )}

        <a
          href={order.whatsapp_url}
          target="_blank"
          rel="noopener noreferrer"
          className="mt-6 inline-flex min-h-12 w-full items-center justify-center gap-2 rounded-lg bg-action px-4 text-lg font-bold text-white hover:bg-action-dark"
        >
          <WhatsAppIcon width={22} height={22} />
          {t("shop.openWhatsappAgain")}
        </a>
        <button
          type="button"
          onClick={onContinue}
          className="mt-3 min-h-12 w-full rounded-lg border border-line-strong bg-surface px-4 font-semibold hover:border-action hover:bg-yellow-light"
        >
          {t("shop.continueShopping")}
        </button>
      </Card>

      <Card flush delay={50}>
        <h2 id="your-order-heading" className="px-4 pt-4 text-xl font-bold">
          {t("shop.yourOrder")}
        </h2>
        <ul className="mt-3 divide-y divide-line border-y border-line">
          {order.items.map((item) => {
            const known = namesById.get(item.product_id);
            return (
              <li key={item.product_id} className="flex items-start justify-between gap-3 px-4 py-3">
                <span className="min-w-0">
                  <span className="block font-medium leading-snug">{known ? localName(known, lang) : item.product_name}</span>
                  <span className="text-sm text-muted">
                    {item.unit} · {formatRupees(item.price)} x {item.quantity}
                  </span>
                </span>
                <span className="font-semibold tabular-nums">{formatRupees(item.line_total)}</span>
              </li>
            );
          })}
        </ul>
        <div className="flex items-baseline justify-between p-4">
          <p className="text-lg font-semibold">{t("shop.total")}</p>
          <p className="text-page font-black tabular-nums">{formatRupees(order.total)}</p>
        </div>
      </Card>
    </PageContainer>
  );
}
