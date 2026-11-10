"use client";

// dashboard/page.tsx
// Job of this file: the Dashboard screen. The big numbers (total udhaar,
// how many customers owe, how many are overdue), the top 5 dues and the
// overdue list, all loaded at the same time.

import type { ReactNode } from "react";
import CustomerRow from "@/components/CustomerRow";
import { EmptyState, ErrorBox, PageTitle, Skeleton } from "@/components/ui";
import { getCustomers, getOverdue, getTopDues } from "@/lib/api";
import { formatRupees } from "@/lib/format";
import { useAsync } from "@/lib/useAsync";

/** Loads the three things the dashboard needs at the same time. */
async function loadDashboard() {
  const [customers, topDues, overdue] = await Promise.all([getCustomers(), getTopDues(5), getOverdue()]);
  return { customers, topDues, overdue };
}

/** A card with one big number. */
function StatCard({ label, value, tone }: { label: string; value: string; tone: "red" | "plain" }) {
  return (
    <div className="rounded-2xl border border-line bg-surface p-4">
      <p className="text-muted">{label}</p>
      <p className={`mt-1 text-2xl font-extrabold tabular-nums ${tone === "red" ? "text-credit" : "text-ink"}`}>{value}</p>
    </div>
  );
}

/** A titled group of rows. */
function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="mt-6">
      <h2 className="mb-3 text-lg font-bold">{title}</h2>
      {children}
    </section>
  );
}

export default function DashboardPage() {
  const { data, error, loading, reload } = useAsync(loadDashboard);

  // Only customers who really owe money count
  const owing = (data?.customers ?? []).filter((customer) => customer.balance > 0);
  const totalOutstanding = owing.reduce((sum, customer) => sum + customer.balance, 0);

  return (
    <div className="mx-auto max-w-2xl px-4 py-5">
      <PageTitle title="Dashboard" subtitle="Dukaan ka poora haal ek nazar mein" />

      {loading && !data && (
        <div role="status" aria-label="Loading" className="space-y-3">
          <Skeleton className="h-24" />
          <div className="grid grid-cols-2 gap-3">
            <Skeleton className="h-24" />
            <Skeleton className="h-24" />
          </div>
          <Skeleton className="h-48" />
        </div>
      )}
      {error && <ErrorBox message={error} onRetry={reload} />}

      {data && (
        <>
          <div className="grid grid-cols-2 gap-3">
            <div className="col-span-2">
              <StatCard label="Total udhaar baaki" value={formatRupees(totalOutstanding)} tone="red" />
            </div>
            <StatCard label="Customers jinka baaki hai" value={String(owing.length)} tone="plain" />
            <StatCard label="Overdue customers" value={String(data.overdue.length)} tone={data.overdue.length > 0 ? "red" : "plain"} />
          </div>

          <Section title="Sabse zyada baaki (Top 5)">
            {data.topDues.length === 0 ? (
              <EmptyState title="Kisi ka baaki nahi" text="Jab koi udhaar likhenge, top 5 yahan dikhenge." />
            ) : (
              <ul className="space-y-3">
                {data.topDues.map((customer) => (
                  <li key={customer.id}>
                    <CustomerRow name={customer.name} detail={customer.phone ? "Phone saved" : "Phone nahi"} balance={customer.balance} />
                  </li>
                ))}
              </ul>
            )}
          </Section>

          <Section title="Overdue (bahut din se payment nahi)">
            {data.overdue.length === 0 ? (
              <EmptyState title="Koi overdue nahi" text="Sab customers time par hain. Bahut badhiya!" />
            ) : (
              <ul className="space-y-3">
                {data.overdue.map((customer) => (
                  <li key={customer.id}>
                    <CustomerRow
                      name={customer.name}
                      detail={`${customer.days_overdue ?? 0} din se payment nahi`}
                      balance={customer.balance}
                    />
                  </li>
                ))}
              </ul>
            )}
          </Section>
        </>
      )}
    </div>
  );
}
