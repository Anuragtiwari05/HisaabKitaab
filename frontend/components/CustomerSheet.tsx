"use client";

// CustomerSheet.tsx
// Job of this file: the pop-up shown when a customer is tapped in Khata.
// It shows the balance, the phone form and the history (credits in red,
// payments in green). On a phone it slides up from the bottom; on a
// desktop it is a centered card. Esc, the X button or a tap outside closes it.

import { useCallback, useEffect, useRef } from "react";
import { getCustomer } from "@/lib/api";
import { formatDate, formatRupees } from "@/lib/format";
import type { Customer } from "@/lib/types";
import { useAsync } from "@/lib/useAsync";
import { CloseIcon } from "./Icons";
import PhoneForm from "./PhoneForm";
import { Amount, EmptyState, ErrorBox, ListSkeleton } from "./ui";

export default function CustomerSheet({
  customer,
  onClose,
  onPhoneSaved,
}: {
  customer: Customer;
  onClose: () => void;
  onPhoneSaved: () => void;
}) {
  const closeRef = useRef<HTMLButtonElement>(null);
  // useCallback keeps the loader function the same between renders
  const load = useCallback(() => getCustomer(customer.name), [customer.name]);
  const { data, error, loading, reload } = useAsync(load);

  // Move the keyboard focus into the pop-up, and close it with the Esc key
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

  return (
    <div
      className="fixed inset-0 z-50 flex items-end justify-center bg-black/40 md:items-center"
      onClick={onClose}
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="sheet-title"
        onClick={(event) => event.stopPropagation()}
        style={{ animation: "hk-slide-up 0.2s ease-out" }}
        className="max-h-[92dvh] w-full overflow-y-auto rounded-t-3xl bg-surface p-5 md:max-w-lg md:rounded-3xl"
      >
        <div className="flex items-start justify-between gap-3">
          <div className="min-w-0">
            <h2 id="sheet-title" className="truncate text-2xl font-bold">
              {summary.name}
            </h2>
            <p className="text-muted">
              {summary.balance > 0 ? "Baaki: " : summary.balance < 0 ? "Advance: " : "Kuch baaki nahi: "}
              <Amount value={summary.balance} />
            </p>
            <p className="text-sm text-muted">Last payment: {formatDate(summary.last_payment)}</p>
          </div>
          <button
            ref={closeRef}
            type="button"
            onClick={onClose}
            aria-label="Close"
            className="flex size-12 shrink-0 items-center justify-center rounded-full hover:bg-canvas"
          >
            <CloseIcon />
          </button>
        </div>

        <div className="mt-4">
          <PhoneForm
            customerId={summary.id}
            currentPhone={summary.phone}
            onSaved={() => {
              reload();
              onPhoneSaved();
            }}
          />
        </div>

        <h3 className="mb-2 mt-6 text-lg font-bold">History</h3>
        {loading && !data && <ListSkeleton rows={3} />}
        {error && <ErrorBox message={error} onRetry={reload} />}
        {data && data.history.length === 0 && (
          <EmptyState title="Abhi koi entry nahi" text="Chat mein is customer ka udhaar likhiye, yahan dikhega." />
        )}
        {data && data.history.length > 0 && (
          <ul className="space-y-2">
            {data.history.map((txn, index) => {
              const isCredit = txn.type === "credit";
              return (
                <li
                  key={index}
                  className={`flex items-center justify-between gap-3 rounded-xl px-4 py-3 ${
                    isCredit ? "bg-credit-soft" : "bg-payment-soft"
                  }`}
                >
                  <div className="min-w-0">
                    <p className={`font-semibold ${isCredit ? "text-credit" : "text-payment"}`}>
                      {isCredit ? "Udhaar" : "Payment"}
                    </p>
                    {txn.items && <p className="break-words text-sm text-ink">{txn.items}</p>}
                    <p className="text-sm text-muted">{formatDate(txn.created_at)}</p>
                  </div>
                  <p className={`shrink-0 text-lg font-bold tabular-nums ${isCredit ? "text-credit" : "text-payment"}`}>
                    {isCredit ? "+" : "-"}
                    {formatRupees(txn.amount)}
                  </p>
                </li>
              );
            })}
          </ul>
        )}
      </div>
    </div>
  );
}
