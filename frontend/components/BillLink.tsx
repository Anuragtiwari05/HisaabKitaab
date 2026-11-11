"use client";

// BillLink.tsx
// Job of this file: the "Generate Bill" button for one customer. It is a link
// to the bill page (/admin/bill/?customer=ID). Used on every row of the Khata list
// and in the customer panel, so the button looks the same everywhere.

import Link from "next/link";
import { useI18n } from "@/lib/i18n";
import { ReceiptIcon } from "./Icons";

export default function BillLink({
  customer,
  fullWidth = false,
}: {
  customer: { id: number; name: string };
  /** True makes the button as wide as its box (used in the phone list). */
  fullWidth?: boolean;
}) {
  const { t } = useI18n();
  return (
    <Link
      href={`/admin/bill/?customer=${customer.id}`}
      // A click here must not also open the customer panel behind it
      onClick={(event) => event.stopPropagation()}
      aria-label={t("bill.generateFor", { name: customer.name })}
      className={`inline-flex min-h-10 items-center justify-center gap-2 rounded-md border border-line-strong bg-surface px-3 text-sm font-medium hover:border-brand hover:bg-brand-soft ${
        fullWidth ? "w-full" : ""
      }`}
    >
      <ReceiptIcon width={16} height={16} />
      {t("bill.generate")}
    </Link>
  );
}
