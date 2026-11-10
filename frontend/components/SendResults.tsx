// SendResults.tsx
// Job of this file: show what happened to each reminder after approval
// (sent, failed, approved, rejected). Every wa.me link becomes a big green
// "Open in WhatsApp" button, so the shopkeeper can send it with one tap.

import type { SendResult } from "@/lib/types";
import { WhatsAppIcon } from "./Icons";

// Words and colours for each result status
const RESULT_STYLES: Record<SendResult["status"], { label: string; style: string }> = {
  sent: { label: "Sent", style: "bg-payment-soft text-payment" },
  approved: { label: "Approved", style: "bg-info-soft text-info" },
  rejected: { label: "Rejected", style: "bg-warn-soft text-warn" },
  failed: { label: "Failed", style: "bg-credit-soft text-credit" },
};

/** The big green button that opens WhatsApp with the message ready to send. */
export function WhatsAppButton({ link, name }: { link: string; name: string }) {
  return (
    <a
      href={link}
      target="_blank"
      rel="noopener noreferrer"
      aria-label={`Open in WhatsApp to message ${name}`}
      className="mt-2 flex min-h-14 items-center justify-center gap-2 rounded-xl bg-[#1fa855] px-5 text-lg font-bold text-white hover:bg-[#188a45]"
    >
      <WhatsAppIcon />
      Open in WhatsApp
    </a>
  );
}

export default function SendResults({ results }: { results: SendResult[] }) {
  return (
    <ul className="mt-3 space-y-3">
      {results.map((result) => (
        <li key={result.reminder_id} className="rounded-xl border border-line bg-canvas p-3">
          <div className="flex items-center justify-between gap-2">
            <span className="font-semibold">{result.customer_name}</span>
            <span className={`rounded-full px-3 py-0.5 text-sm font-semibold ${RESULT_STYLES[result.status].style}`}>
              {RESULT_STYLES[result.status].label}
            </span>
          </div>
          <p className="mt-1 text-muted">{result.detail}</p>
          {result.link && <WhatsAppButton link={result.link} name={result.customer_name} />}
        </li>
      ))}
    </ul>
  );
}
