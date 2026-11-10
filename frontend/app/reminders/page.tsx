"use client";

// reminders/page.tsx
// Job of this file: the Reminders screen. The history of every reminder
// that was drafted, with a coloured badge for its status
// (drafted, approved, rejected, sent, failed).

import { EmptyState, ErrorBox, ListSkeleton, PageTitle, StatusBadge } from "@/components/ui";
import { getReminders } from "@/lib/api";
import { formatDateTime } from "@/lib/format";
import { useAsync } from "@/lib/useAsync";

export default function RemindersPage() {
  const { data, error, loading, reload } = useAsync(getReminders);

  return (
    <div className="mx-auto max-w-2xl px-4 py-5">
      <PageTitle title="Reminders" subtitle="Bheje gaye aur taiyar kiye gaye reminders" />

      {loading && !data && <ListSkeleton rows={4} />}
      {error && <ErrorBox message={error} onRetry={reload} />}

      {data && data.length === 0 && (
        <EmptyState
          title="Abhi koi reminder nahi"
          text="Chat mein 'Reminders bhejo' likhiye. Jinka paisa bahut din se baaki hai, unke liye message taiyar ho jayega."
          actionHref="/"
          actionLabel="Chat kholiye"
        />
      )}

      <ul className="space-y-3">
        {data?.map((reminder) => (
          <li key={reminder.id} className="rounded-2xl border border-line bg-surface p-4">
            <div className="flex items-center justify-between gap-3">
              <p className="truncate text-lg font-semibold">{reminder.customer_name}</p>
              <StatusBadge status={reminder.status} />
            </div>
            <p className="text-sm text-muted">{formatDateTime(reminder.created_at)}</p>
            <p className="mt-2 line-clamp-4 whitespace-pre-wrap break-words text-ink">{reminder.message}</p>
          </li>
        ))}
      </ul>
    </div>
  );
}
