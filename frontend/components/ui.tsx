// ui.tsx
// Job of this file: small building blocks used on many pages, so the same
// look is not copied around: loading skeletons, empty states, error box,
// status badges, money text and the page title.

import Link from "next/link";
import type { ReactNode } from "react";
import { formatRupees } from "@/lib/format";
import type { ReminderStatus } from "@/lib/types";

/** A gray pulsing block shown while data is loading. */
export function Skeleton({ className = "" }: { className?: string }) {
  return <div className={`animate-pulse rounded-lg bg-line ${className}`} aria-hidden="true" />;
}

/** Placeholder rows for a list that is still loading. */
export function ListSkeleton({ rows = 5 }: { rows?: number }) {
  return (
    <div className="space-y-3" role="status" aria-label="Loading">
      {Array.from({ length: rows }, (_, index) => (
        <Skeleton key={index} className="h-[72px]" />
      ))}
    </div>
  );
}

/** Friendly message for an empty list, with an optional button to go somewhere useful. */
export function EmptyState({
  title,
  text,
  actionHref,
  actionLabel,
}: {
  title: string;
  text: string;
  actionHref?: string;
  actionLabel?: string;
}) {
  return (
    <div className="rounded-2xl border border-dashed border-line bg-surface px-6 py-10 text-center">
      <p className="text-lg font-semibold">{title}</p>
      <p className="mx-auto mt-1 max-w-sm text-muted">{text}</p>
      {actionHref && actionLabel && (
        <Link
          href={actionHref}
          className="mt-4 inline-flex min-h-12 items-center rounded-xl bg-brand px-5 font-semibold text-white hover:bg-brand-dark"
        >
          {actionLabel}
        </Link>
      )}
    </div>
  );
}

/** Error message with a "Try again" button. role="alert" makes screen readers read it out. */
export function ErrorBox({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div role="alert" className="rounded-2xl border border-credit/30 bg-credit-soft px-4 py-4 text-credit">
      <p className="font-medium">{message}</p>
      {onRetry && (
        <button
          type="button"
          onClick={onRetry}
          className="mt-3 min-h-12 rounded-xl border border-credit/40 bg-surface px-5 font-semibold text-credit hover:bg-credit-soft"
        >
          Try again
        </button>
      )}
    </div>
  );
}

/** Page heading with a short line of help under it. */
export function PageTitle({ title, subtitle, action }: { title: string; subtitle?: string; action?: ReactNode }) {
  return (
    <div className="mb-4 flex items-start justify-between gap-3">
      <div>
        <h1 className="text-2xl font-bold">{title}</h1>
        {subtitle && <p className="text-muted">{subtitle}</p>}
      </div>
      {action}
    </div>
  );
}

/** Money text: red when the customer owes, green when clear or in advance. */
export function Amount({ value, className = "" }: { value: number; className?: string }) {
  const color = value > 0 ? "text-credit" : "text-payment";
  return <span className={`font-semibold tabular-nums ${color} ${className}`}>{formatRupees(Math.abs(value))}</span>;
}

// Colours and words for each reminder status
const STATUS_STYLES: Record<ReminderStatus, { label: string; style: string }> = {
  drafted: { label: "Drafted", style: "bg-canvas text-muted border-line" },
  approved: { label: "Approved", style: "bg-info-soft text-info border-info/30" },
  rejected: { label: "Rejected", style: "bg-warn-soft text-warn border-warn/30" },
  sent: { label: "Sent", style: "bg-payment-soft text-payment border-payment/30" },
  failed: { label: "Failed", style: "bg-credit-soft text-credit border-credit/30" },
};

/** Small coloured label for a reminder status. */
export function StatusBadge({ status }: { status: ReminderStatus }) {
  const { label, style } = STATUS_STYLES[status];
  return <span className={`inline-block rounded-full border px-3 py-0.5 text-sm font-semibold ${style}`}>{label}</span>;
}

/** Round badge with the first letter of a name. */
export function Avatar({ name }: { name: string }) {
  return (
    <span
      aria-hidden="true"
      className="flex size-11 shrink-0 items-center justify-center rounded-full bg-brand-soft text-lg font-bold text-brand"
    >
      {name.trim().charAt(0).toUpperCase() || "?"}
    </span>
  );
}
