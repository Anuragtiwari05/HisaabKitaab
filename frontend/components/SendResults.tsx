"use client";

// SendResults.tsx
// Job of this file: show what happened to each reminder after approval
// (sent, failed, approved, rejected). Every wa.me link becomes a big green
// "Open in WhatsApp" button, so the shopkeeper can send it with one tap.

import { useI18n, type Key } from "@/lib/i18n";
import type { SendResult } from "@/lib/types";
import { WhatsAppIcon } from "./Icons";

// Colours for each result status
const RESULT_STYLES: Record<SendResult["status"], string> = {
  sent: "border-payment/30 bg-payment-soft text-payment",
  approved: "border-info/30 bg-info-soft text-info",
  rejected: "border-warn/30 bg-warn-soft text-warn",
  failed: "border-credit/30 bg-credit-soft text-credit",
};

/** The big green button that opens WhatsApp with the message ready to send. */
export function WhatsAppButton({ link, name }: { link: string; name: string }) {
  const { t } = useI18n();
  return (
    <a
      href={link}
      target="_blank"
      rel="noopener noreferrer"
      aria-label={t("result.openFor", { name })}
      className="mt-3 flex min-h-12 items-center justify-center gap-2 rounded-md bg-[#1a7f46] px-5 text-lg font-semibold text-white hover:bg-[#146637]"
    >
      <WhatsAppIcon />
      {t("result.open")}
    </a>
  );
}

export default function SendResults({ results }: { results: SendResult[] }) {
  const { t } = useI18n();
  return (
    <ul className="mt-3 space-y-2">
      {results.map((result) => (
        <li key={result.reminder_id} className="rounded-md border border-line bg-subtle p-3">
          <div className="flex items-center justify-between gap-2">
            <span className="font-semibold">{result.customer_name}</span>
            <span className={`rounded border px-2 py-0.5 text-sm font-semibold ${RESULT_STYLES[result.status]}`}>
              {t(`result.${result.status}` as Key)}
            </span>
          </div>
          <p className="mt-1 text-muted">{result.detail}</p>
          {result.link && <WhatsAppButton link={result.link} name={result.customer_name} />}
        </li>
      ))}
    </ul>
  );
}
