"use client";

// khata/page.tsx
// Job of this file: the Khata screen. A searchable table of all customers,
// biggest balance first: name, phone, address, last payment and balance.
// Clicking a customer opens their full overview in a side panel.
// On a phone the table becomes a simple list.

import { useCallback, useMemo, useState } from "react";
import BillLink from "@/components/BillLink";
import CustomerDrawer from "@/components/CustomerDrawer";
import { SearchIcon } from "@/components/Icons";
import { Amount, Avatar, BalanceWord, EmptyState, ErrorBox, ListSkeleton, PageHeader, Panel } from "@/components/ui";
import { getCustomers } from "@/lib/api";
import { formatDate, formatRupees } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import { showPhone } from "@/lib/phone";
import type { Customer } from "@/lib/types";
import { useAsync } from "@/lib/useAsync";

export default function KhataPage() {
  const { t, locale } = useI18n();
  const { data, error, loading, reload } = useAsync(getCustomers);
  const [query, setQuery] = useState("");
  const [selected, setSelected] = useState<Customer | null>(null);

  // Biggest balance first, then keep only the customers that match the search
  const customers = useMemo(() => {
    const text = query.trim().toLowerCase();
    return [...(data ?? [])]
      .sort((a, b) => b.balance - a.balance)
      .filter(
        (c) =>
          !text || c.name.toLowerCase().includes(text) || (c.phone ?? "").includes(text.replace(/\s/g, "")) || (c.address ?? "").toLowerCase().includes(text),
      );
  }, [data, query]);

  const closeDrawer = useCallback(() => setSelected(null), []);
  const lastPayment = (customer: Customer) => formatDate(customer.last_payment, locale, t("common.never"));

  return (
    <div className="mx-auto max-w-6xl px-4 py-5">
      <PageHeader
        title={t("khata.title")}
        subtitle={data ? `${t("khata.subtitle")} · ${t("khata.count", { count: data.length })}` : t("khata.subtitle")}
      />

      <div className="relative mb-4 max-w-md">
        <label htmlFor="customer-search" className="sr-only">
          {t("khata.searchLabel")}
        </label>
        <SearchIcon width={20} height={20} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-muted" />
        <input
          id="customer-search"
          type="search"
          value={query}
          onChange={(event) => setQuery(event.target.value)}
          placeholder={t("khata.searchPlaceholder")}
          className="min-h-11 w-full rounded-md border border-line-strong bg-surface pl-10 pr-3 hover:border-ink/40"
        />
      </div>

      {loading && !data && <ListSkeleton />}
      {error !== undefined && <ErrorBox error={error} onRetry={reload} />}

      {data && customers.length === 0 && (
        <Panel>
          {data.length === 0 ? (
            <EmptyState
              title={t("khata.emptyTitle")}
              text={t("khata.emptyText")}
              actionHref="/admin/chat/"
              actionLabel={t("khata.openChat")}
            />
          ) : (
            <EmptyState title={t("khata.noMatchTitle")} text={t("khata.noMatchText")} />
          )}
        </Panel>
      )}

      {customers.length > 0 && (
        <>
          {/* Wide screens: a table */}
          <Panel flush className="hidden overflow-hidden md:block">
            <table className="w-full border-collapse">
              <thead>
                <tr>
                  <th className="th">{t("khata.colCustomer")}</th>
                  <th className="th">{t("khata.colPhone")}</th>
                  <th className="th">{t("khata.colAddress")}</th>
                  <th className="th">{t("khata.colLastPayment")}</th>
                  <th className="th text-right">{t("khata.colBalance")}</th>
                  <th className="th text-right">
                    <span className="sr-only">{t("bill.generate")}</span>
                  </th>
                </tr>
              </thead>
              <tbody>
                {customers.map((customer) => (
                  <tr key={customer.id} onClick={() => setSelected(customer)} className="cursor-pointer hover:bg-brand-soft/60">
                    <td className="td">
                      <button
                        type="button"
                        onClick={(event) => {
                          event.stopPropagation();
                          setSelected(customer);
                        }}
                        aria-label={t("khata.openCustomer", { name: customer.name, amount: formatRupees(Math.abs(customer.balance)) })}
                        className="flex items-center gap-3 text-left font-semibold"
                      >
                        <Avatar name={customer.name} />
                        {customer.name}
                      </button>
                    </td>
                    <td className="td tabular-nums">{customer.phone ? showPhone(customer.phone) : <span className="text-muted">{t("common.noPhone")}</span>}</td>
                    <td className="td max-w-64 truncate">{customer.address || <span className="text-muted">{t("common.noAddress")}</span>}</td>
                    <td className="td whitespace-nowrap">{lastPayment(customer)}</td>
                    <td className="td text-right">
                      <Amount value={customer.balance} className="block" />
                      <span className="text-sm text-muted">
                        <BalanceWord value={customer.balance} />
                      </span>
                    </td>
                    <td className="td text-right">
                      <BillLink customer={customer} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </Panel>

          {/* Phones: a simple list */}
          <ul className="divide-y divide-line overflow-hidden rounded-md border border-line bg-surface md:hidden">
            {customers.map((customer) => (
              <li key={customer.id}>
                <button
                  type="button"
                  onClick={() => setSelected(customer)}
                  aria-label={t("khata.openCustomer", { name: customer.name, amount: formatRupees(Math.abs(customer.balance)) })}
                  className="flex min-h-[72px] w-full items-center gap-3 px-3 py-3 text-left hover:bg-brand-soft/60"
                >
                  <Avatar name={customer.name} />
                  <span className="min-w-0 flex-1">
                    <span className="block truncate text-lg font-semibold">{customer.name}</span>
                    <span className="block truncate text-sm text-muted">
                      {customer.phone ? showPhone(customer.phone) : t("common.noPhone")}
                      {customer.address ? ` · ${customer.address}` : ""}
                    </span>
                    <span className="block truncate text-sm text-muted">
                      {t("khata.colLastPayment")}: {lastPayment(customer)}
                    </span>
                  </span>
                  <span className="text-right">
                    <Amount value={customer.balance} className="block text-lg" />
                    <span className="text-sm text-muted">
                      <BalanceWord value={customer.balance} />
                    </span>
                  </span>
                </button>
                <div className="px-3 pb-3">
                  <BillLink customer={customer} fullWidth />
                </div>
              </li>
            ))}
          </ul>
        </>
      )}

      {selected && <CustomerDrawer customer={selected} onClose={closeDrawer} onChanged={reload} />}
    </div>
  );
}
