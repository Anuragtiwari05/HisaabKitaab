"use client";

// shop/ThanksView.tsx
// Job of this file: the "Thank you" screen shown after an order was saved.
// It shows the order number, the items and the total, and a button to open
// WhatsApp again, because the browser may have blocked the window that
// opens by itself (the order only reaches the shop when the customer
// presses send in WhatsApp).

import { useEffect } from "react";
import { formatRupees } from "@/lib/format";
import type { PlacedOrder } from "@/lib/types";
import { CheckIcon, WhatsAppIcon } from "../Icons";

export default function ThanksView({
  order,
  customerName,
  onContinue,
}: {
  order: PlacedOrder;
  customerName: string;
  onContinue: () => void;
}) {
  useEffect(() => {
    window.scrollTo({ top: 0 });
  }, []);

  const firstName = customerName.trim().split(/\s+/)[0] ?? "";

  return (
    <div className="mx-auto max-w-xl px-4 py-8">
      <div className="rounded-md border border-line bg-surface p-5 text-center">
        <span className="mx-auto flex size-14 items-center justify-center rounded-full bg-payment-soft text-payment">
          <CheckIcon width={30} height={30} />
        </span>
        <h1 className="mt-3 text-[26px] font-semibold leading-tight">Thank you{firstName ? `, ${firstName}` : ""}!</h1>
        <p className="mt-1 text-lg">
          Your order number is <strong className="tabular-nums">#{order.order_id}</strong>
        </p>
        <p className="mt-3 rounded-md bg-warn-soft px-3 py-2 text-warn">
          One more step: press <strong>send</strong> in WhatsApp so the shop gets your order. If WhatsApp did not open, use the button below.
        </p>

        <a
          href={order.whatsapp_url}
          target="_blank"
          rel="noopener noreferrer"
          className="mt-4 inline-flex min-h-12 w-full items-center justify-center gap-2 rounded-md bg-brand px-4 text-lg font-semibold text-white hover:bg-brand-dark"
        >
          <WhatsAppIcon width={22} height={22} />
          Open WhatsApp again
        </a>
        <button
          type="button"
          onClick={onContinue}
          className="mt-3 min-h-12 w-full rounded-md border border-line-strong bg-surface px-4 font-semibold hover:border-brand hover:bg-brand-soft"
        >
          Continue shopping
        </button>
      </div>

      <section aria-labelledby="your-order-heading" className="mt-4 rounded-md border border-line bg-surface">
        <h2 id="your-order-heading" className="px-4 pt-4 text-xl font-semibold">
          Your order
        </h2>
        <ul className="mt-3 divide-y divide-line border-y border-line">
          {order.items.map((item) => (
            <li key={item.product_id} className="flex items-start justify-between gap-3 px-4 py-2.5">
              <span className="min-w-0">
                <span className="block font-medium leading-snug">{item.product_name}</span>
                <span className="text-muted">
                  {item.unit} · {formatRupees(item.price)} x {item.quantity}
                </span>
              </span>
              <span className="font-semibold tabular-nums">{formatRupees(item.line_total)}</span>
            </li>
          ))}
        </ul>
        <div className="flex items-baseline justify-between p-4">
          <p className="text-lg font-semibold">Total</p>
          <p className="text-2xl font-bold tabular-nums">{formatRupees(order.total)}</p>
        </div>
      </section>
    </div>
  );
}
