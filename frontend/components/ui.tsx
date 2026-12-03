"use client";

// ui.tsx
// Job of this file: small building blocks used on many pages, so the same
// look is not copied around: cards, page title, loading skeletons, empty
// states, error box, status tags, money text and a segmented control.
// (The page frame itself, PageContainer and friends, is in layout.tsx.)

import Link from "next/link";
import type { ReactNode } from "react";
import { errorKey } from "@/lib/api";
import { formatRupees } from "@/lib/format";
import { useI18n, type Key } from "@/lib/i18n";
import { Reveal, type RevealFrom } from "./motion";
import type { ReminderStatus } from "@/lib/types";

/** A gray pulsing block shown while data is loading. */
export function Skeleton({ className = "" }: { className?: string }) {
  return <div className={`animate-pulse rounded bg-line ${className}`} aria-hidden="true" />;
}

/** Placeholder rows for a list that is still loading. */
export function ListSkeleton({ rows = 5 }: { rows?: number }) {
  const { t } = useI18n();
  return (
    <div className="space-y-px" role="status" aria-label={t("common.loading")}>
      {Array.from({ length: rows }, (_, index) => (
        <Skeleton key={index} className="h-16 rounded-none" />
      ))}
    </div>
  );
}

/**
 * The white card every page is made of: a thin border, a soft shadow and an optional title bar.
 * It fades in once when it scrolls into view (turn that off with reveal={false} inside dialogs
 * and drawers). `lift` makes it rise a little under the pointer, for cards you can click.
 */
export function Card({
  title,
  action,
  children,
  className = "",
  flush = false,
  reveal = true,
  lift = false,
  from = "bottom",
  delay = 0,
  bodyClassName = "",
}: {
  title?: string;
  action?: ReactNode;
  children: ReactNode;
  className?: string;
  /** True removes the inner padding, for tables that touch the edges. */
  flush?: boolean;
  reveal?: boolean;
  lift?: boolean;
  from?: RevealFrom;
  /** Milliseconds to wait after coming into view (see stagger in motion.tsx). */
  delay?: number;
  /** Extra classes for the inner box that holds the children (for example "space-y-4"). */
  bodyClassName?: string;
}) {
  const classes = `${flush ? "overflow-hidden" : ""} rounded-lg border border-line bg-surface shadow-card ${lift ? "lift" : ""} ${className}`;
  const inner = (
    <>
      {(title || action) && (
        <header className="flex min-h-12 items-center justify-between gap-3 border-b border-line px-4 py-2">
          {title && <h2 className="editorial-label">{title}</h2>}
          {action}
        </header>
      )}
      <div className={`${flush ? "" : "p-4"} ${bodyClassName}`}>{children}</div>
    </>
  );
  if (!reveal) return <section className={classes}>{inner}</section>;
  return (
    <Reveal as="section" from={from} delay={delay} className={classes}>
      {inner}
    </Reveal>
  );
}

/** The title at the top of every page: same size, same place (top left), same space below. */
export function PageTitle({ title, subtitle, action }: { title: string; subtitle?: string; action?: ReactNode }) {
  return (
    <div className="mb-6 flex flex-wrap items-end justify-between gap-3 border-b border-line pb-4">
      <div className="min-w-0">
        <h1 className="break-words text-page font-black leading-tight">{title}</h1>
        {subtitle && <p className="mt-1 text-muted">{subtitle}</p>}
      </div>
      {action && <div className="flex flex-wrap items-center gap-2">{action}</div>}
    </div>
  );
}

/** Message for an empty list, with an optional button to go somewhere useful. */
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
    <div className="px-6 py-8 text-center">
      <p className="font-semibold">{title}</p>
      <p className="mx-auto mt-1 max-w-md text-muted">{text}</p>
      {actionHref && actionLabel && (
        <Link
          href={actionHref}
          className="mt-4 inline-flex min-h-11 items-center rounded-md bg-brand px-4 font-semibold text-white hover:bg-brand-dark"
        >
          {actionLabel}
        </Link>
      )}
    </div>
  );
}

/** Error message with a "Try again" button. Pass the error, or a translation key directly. */
export function ErrorBox({ error, messageKey, onRetry }: { error?: unknown; messageKey?: Key; onRetry?: () => void }) {
  const { t } = useI18n();
  return (
    <div role="alert" className="rounded-md border border-credit/40 bg-credit-soft px-4 py-3 text-credit">
      <p className="font-medium">{t(messageKey ?? errorKey(error))}</p>
      {onRetry && (
        <button
          type="button"
          onClick={onRetry}
          className="mt-2 min-h-11 rounded-md border border-credit/50 bg-surface px-4 font-semibold text-credit hover:bg-credit-soft"
        >
          {t("common.tryAgain")}
        </button>
      )}
    </div>
  );
}

/** Money for a balance: red when the customer owes, green when clear or in advance. */
export function Amount({ value, className = "" }: { value: number; className?: string }) {
  const color = value > 0 ? "text-credit" : "text-payment";
  return <span className={`font-semibold tabular-nums ${color} ${className}`}>{formatRupees(Math.abs(value))}</span>;
}

/** The word under a balance: due, clear or advance. */
export function BalanceWord({ value }: { value: number }) {
  const { t } = useI18n();
  return <>{value > 0 ? t("common.due") : value === 0 ? t("common.clear") : t("common.advance")}</>;
}

// Colours for each reminder status
const STATUS_STYLES: Record<ReminderStatus, string> = {
  drafted: "bg-subtle text-muted border-line-strong",
  approved: "bg-info-soft text-info border-info/30",
  rejected: "bg-warn-soft text-warn border-warn/30",
  sent: "bg-payment-soft text-payment border-payment/30",
  failed: "bg-credit-soft text-credit border-credit/30",
};

/** A small rectangular tag for a reminder status. */
export function StatusTag({ status }: { status: ReminderStatus }) {
  const { t } = useI18n();
  return (
    <span className={`inline-block rounded border px-2 py-0.5 text-sm font-semibold ${STATUS_STYLES[status]}`}>
      {t(`status.${status}` as Key)}
    </span>
  );
}

/** A square badge with the first letter of a name. */
export function Avatar({ name, size = "md" }: { name: string; size?: "md" | "lg" }) {
  const box = size === "lg" ? "size-12 text-xl" : "size-10 text-lg";
  return (
    <span aria-hidden="true" className={`flex ${box} shrink-0 items-center justify-center rounded bg-brand-soft font-bold text-brand`}>
      {name.trim().charAt(0).toUpperCase() || "?"}
    </span>
  );
}

/** A row of buttons where exactly one is chosen, like 7 / 14 / 30 days. */
export function Segmented<T extends string | number>({
  label,
  value,
  options,
  onChange,
}: {
  label: string;
  value: T;
  options: { value: T; label: string }[];
  onChange: (value: T) => void;
}) {
  return (
    <div role="radiogroup" aria-label={label} className="inline-flex overflow-hidden rounded-md border border-line-strong bg-surface">
      {options.map((option, index) => {
        const selected = option.value === value;
        return (
          <button
            key={String(option.value)}
            type="button"
            role="radio"
            aria-checked={selected}
            onClick={() => onChange(option.value)}
            className={`min-h-11 px-4 font-medium ${index > 0 ? "border-l border-line-strong" : ""} ${
              selected ? "bg-brand text-white" : "text-ink hover:bg-subtle"
            }`}
          >
            {option.label}
          </button>
        );
      })}
    </div>
  );
}

/** One number with a label, used in rows of figures. */
export function Stat({
  label,
  value,
  tone = "plain",
  hero = false,
}: {
  label: string;
  value: ReactNode;
  tone?: "plain" | "red" | "green";
  hero?: boolean;
}) {
  const color = tone === "red" ? "text-credit" : tone === "green" ? "text-payment" : "text-ink";
  return (
    <div>
      <p className="editorial-label text-muted">{label}</p>
      {/* Big standalone numbers use normal (proportional) digits, tables use tabular ones */}
      <p className={`font-display font-extrabold tabular-nums leading-tight ${hero ? "text-5xl" : "text-2xl"} ${color}`}>{value}</p>
    </div>
  );
}
