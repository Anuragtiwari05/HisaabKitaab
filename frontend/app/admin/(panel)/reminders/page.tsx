"use client";

// reminders/page.tsx
// Job of this file: the Reminders screen. The history of every reminder
// that was drafted, with a status tag (drafted, approved, rejected, sent,
// failed). A table on wide screens and simple cards on a phone.

import { EmptyState, ErrorBox, ListSkeleton, PageHeader, Panel, StatusTag } from "@/components/ui";
import { getReminders } from "@/lib/api";
import { formatDateTime } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import { useAsync } from "@/lib/useAsync";

export default function RemindersPage() {
  const { t, locale } = useI18n();
  const { data, error, loading, reload } = useAsync(getReminders);

  return (
    <div className="mx-auto max-w-6xl px-4 py-5">
      <PageHeader title={t("reminders.title")} subtitle={t("reminders.subtitle")} />

      {loading && !data && <ListSkeleton rows={4} />}
      {error !== undefined && <ErrorBox error={error} onRetry={reload} />}

      {data && data.length === 0 && (
        <Panel>
          <EmptyState
            title={t("reminders.emptyTitle")}
            text={t("reminders.emptyText")}
            actionHref="/admin/chat/"
            actionLabel={t("khata.openChat")}
          />
        </Panel>
      )}

      {data && data.length > 0 && (
        <>
          {/* Wide screens: a table */}
          <Panel flush className="hidden overflow-hidden md:block">
            <table className="w-full border-collapse">
              <thead>
                <tr>
                  <th className="th">{t("reminders.colCustomer")}</th>
                  <th className="th">{t("reminders.colDate")}</th>
                  <th className="th">{t("reminders.colStatus")}</th>
                  <th className="th">{t("reminders.colMessage")}</th>
                </tr>
              </thead>
              <tbody>
                {data.map((reminder) => (
                  <tr key={reminder.id}>
                    <td className="td whitespace-nowrap font-semibold">{reminder.customer_name}</td>
                    <td className="td whitespace-nowrap text-muted">{formatDateTime(reminder.created_at, locale)}</td>
                    <td className="td">
                      <StatusTag status={reminder.status} />
                    </td>
                    <td className="td max-w-xl">
                      <p className="line-clamp-3 whitespace-pre-wrap break-words">{reminder.message}</p>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </Panel>

          {/* Phones: cards */}
          <ul className="space-y-3 md:hidden">
            {data.map((reminder) => (
              <li key={reminder.id} className="rounded-md border border-line bg-surface p-3">
                <div className="flex items-center justify-between gap-3">
                  <p className="truncate text-lg font-semibold">{reminder.customer_name}</p>
                  <StatusTag status={reminder.status} />
                </div>
                <p className="text-sm text-muted">{formatDateTime(reminder.created_at, locale)}</p>
                <p className="mt-2 line-clamp-4 whitespace-pre-wrap break-words">{reminder.message}</p>
              </li>
            ))}
          </ul>
        </>
      )}
    </div>
  );
}
