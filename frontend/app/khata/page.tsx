"use client";

// khata/page.tsx
// Job of this file: the Khata screen. A searchable list of all customers,
// biggest balance first. Tapping a customer opens their history and phone form.

import { useCallback, useMemo, useState } from "react";
import CustomerRow from "@/components/CustomerRow";
import CustomerSheet from "@/components/CustomerSheet";
import { SearchIcon } from "@/components/Icons";
import { EmptyState, ErrorBox, ListSkeleton, PageTitle } from "@/components/ui";
import { getCustomers } from "@/lib/api";
import { formatDate } from "@/lib/format";
import { showPhone } from "@/lib/phone";
import type { Customer } from "@/lib/types";
import { useAsync } from "@/lib/useAsync";

export default function KhataPage() {
  const { data, error, loading, reload } = useAsync(getCustomers);
  const [query, setQuery] = useState("");
  const [selected, setSelected] = useState<Customer | null>(null);

  // Biggest balance first, then keep only the customers that match the search
  const customers = useMemo(() => {
    const text = query.trim().toLowerCase();
    return [...(data ?? [])]
      .sort((a, b) => b.balance - a.balance)
      .filter((c) => !text || c.name.toLowerCase().includes(text) || (c.phone ?? "").includes(text));
  }, [data, query]);

  const closeSheet = useCallback(() => setSelected(null), []);

  return (
    <div className="mx-auto max-w-2xl px-4 py-5">
      <PageTitle title="Khata" subtitle="Sab customers aur unka baaki" />

      <div className="relative mb-4">
        <label htmlFor="customer-search" className="sr-only">
          Customer ka naam ya number dhundhiye
        </label>
        <SearchIcon className="pointer-events-none absolute left-4 top-1/2 -translate-y-1/2 text-muted" />
        <input
          id="customer-search"
          type="search"
          value={query}
          onChange={(event) => setQuery(event.target.value)}
          placeholder="Naam ya number dhundhiye"
          className="min-h-12 w-full rounded-2xl border border-line bg-surface pl-12 pr-4"
        />
      </div>

      {loading && !data && <ListSkeleton />}
      {error && <ErrorBox message={error} onRetry={reload} />}

      {data && data.length === 0 && (
        <EmptyState
          title="Abhi koi customer nahi"
          text="Chat mein likhiye, jaise 'Sharma ji 2 kg dal udhaar'. Customer apne aap ban jayega."
          actionHref="/"
          actionLabel="Chat kholiye"
        />
      )}
      {data && data.length > 0 && customers.length === 0 && (
        <EmptyState title="Koi match nahi mila" text="Naam ka spelling check kijiye ya search saaf kijiye." />
      )}

      <ul className="space-y-3">
        {customers.map((customer) => (
          <li key={customer.id}>
            <CustomerRow
              name={customer.name}
              detail={
                <>
                  <span className="block">{customer.phone ? showPhone(customer.phone) : "Phone nahi"}</span>
                  <span className="block">Last payment: {formatDate(customer.last_payment)}</span>
                </>
              }
              balance={customer.balance}
              onClick={() => setSelected(customer)}
            />
          </li>
        ))}
      </ul>

      {selected && <CustomerSheet customer={selected} onClose={closeSheet} onPhoneSaved={reload} />}
    </div>
  );
}
