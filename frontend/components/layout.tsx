"use client";

// layout.tsx
// Job of this file: the page frame pieces that EVERY page shares, so alignment is the same everywhere:
//   PageContainer  one centred column with one set of side gaps (16px on phones, 24 on tablets, 32 on
//                  computers) and the same space above and below. Five widths: "full" (the customer shop, which
//                  uses wide screens like a quick-commerce app), "wide",
//                  "default" (owner pages with tables), "narrow" (settings, bills) and "form" (one card).
//   SiteHeader     the yellow top bar of pages without a side bar: logo on the left, actions on the right,
//                  always 64px high.
//   FormCard       the single centred white card that holds a form.
//   FormField      a label above any input, with an optional help and error line.
//   inputClass     the one look of a text box: 48px high, full width.
// Spacing uses only Tailwind's 4, 8, 12, 16, 24 and 32 pixel steps (1, 2, 3, 4, 6, 8).

import Link from "next/link";
import type { ButtonHTMLAttributes, ReactNode } from "react";

export const PAGE_WIDTHS = {
  full: "max-w-[1760px]",
  wide: "max-w-7xl",
  default: "max-w-[1440px]",
  narrow: "max-w-3xl",
  form: "max-w-xl",
} as const;
export type PageWidth = keyof typeof PAGE_WIDTHS;

/** The look of every text box, select and text area: 48px high, full width, same border. */
export const inputClass =
  "min-h-12 w-full min-w-0 rounded-xl border border-line-strong bg-surface px-4 text-ink placeholder:text-muted hover:border-ink/40";

export function PageContainer({
  size = "default",
  as: Tag = "div",
  flush = false,
  className = "",
  children,
  ...aria
}: {
  size?: PageWidth;
  as?: "div" | "main" | "section" | "footer" | "nav";
  "aria-label"?: string;
  "aria-labelledby"?: string;
  /** True removes the space above and below (for bars and rows that sit inside a page). */
  flush?: boolean;
  className?: string;
  children: ReactNode;
}) {
  return (
    <Tag className={`mx-auto w-full ${PAGE_WIDTHS[size]} px-4 sm:px-6 lg:px-8 ${flush ? "" : "py-6"} ${className}`} {...aria}>
      {children}
    </Tag>
  );
}

/** The yellow bar at the top of pages that have no side bar. `children` are the actions on the right. */
export function SiteHeader({
  size = "default",
  brandLabel,
  children,
}: {
  size?: PageWidth;
  /** What a screen reader says for the logo link, for example "Back to the home page". */
  brandLabel?: string;
  children?: ReactNode;
}) {
  return (
    <header className="bg-header text-on-primary shadow-header print:hidden">
      <PageContainer size={size} flush className="flex h-16 items-center justify-between gap-3">
        <Link href="/" aria-label={brandLabel} className="inline-flex min-h-11 items-center font-display text-xl font-black tracking-tight sm:text-2xl">
          HisaabKitaab
        </Link>
        <div className="flex items-center gap-2">{children}</div>
      </PageContainer>
    </header>
  );
}

/** The one centred card that holds a form (login, sign up, forgot password, the home card). */
export function FormCard({ children, wide = false, dark = false, className = "" }: { children: ReactNode; wide?: boolean; dark?: boolean; className?: string }) {
  return (
    <div className={`anim-pop mx-auto w-full rounded-[1.75rem] border p-5 sm:p-8 ${dark ? "border-sidebar bg-sidebar text-cream" : "border-line bg-surface shadow-card"} ${wide ? "max-w-lg" : "max-w-md"} ${className}`}>
      {children}
    </div>
  );
}

/** A label above any form control, with an optional help line and error line. Put the control in `children`. */
export function FormField({
  label,
  htmlFor,
  help,
  error,
  children,
}: {
  label: string;
  htmlFor: string;
  help?: ReactNode;
  error?: string | null;
  children: ReactNode;
}) {
  return (
    <div>
      <label htmlFor={htmlFor} className="editorial-label mb-2 block">
        {label}
      </label>
      {children}
      {help && <p className="mt-1 text-sm text-muted">{help}</p>}
      {error && (
        <p role="alert" className="mt-1 text-sm font-medium text-credit">
          {error}
        </p>
      )}
    </div>
  );
}

export function Button({
  appearance = "ink",
  className = "",
  type = "button",
  ...props
}: ButtonHTMLAttributes<HTMLButtonElement> & { appearance?: "ink" | "yellow" }) {
  const color = appearance === "yellow"
    ? "bg-primary text-on-primary hover:bg-yellow-light"
    : "bg-action text-white hover:bg-action-dark";
  return <button type={type} className={`inline-flex min-h-11 items-center justify-center gap-2 rounded-full px-5 py-2 font-bold disabled:opacity-60 ${color} ${className}`} {...props} />;
}
