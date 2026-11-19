"use client";

// reminders/page.tsx
// Job of this file: the Reminders screen. The history of every reminder
// that was drafted, with a status tag (drafted, approved, rejected, sent,
// failed). A table on wide screens and simple cards on a phone.

import { EmptyState, ErrorBox, ListSkeleton, PageTitle, Card, StatusTag } from "@/components/ui";
import { getReminders } from "@/lib/api";
import { formatDateTime } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import { useAsync } from "@/lib/useAsync";
import { PageContainer } from "@/components/layout";

export default function RemindersPage() {
  const { t, locale } = useI18n();
  const { data, error, loading, reload } = useAsync(getReminders);

  return (
    <PageContainer size="default">
      <PageTitle title={t("reminders.title")} subtitle={t("reminders.subtitle")} />

      {loading && !data && <ListSkeleton rows={4} />}
      {error !== undefined && <ErrorBox error={error} onRetry={reload} />}

      {data && data.length === 0 && (
        <Card>
          <EmptyState
            title={t("reminders.emptyTitle")}
            text={t("reminders.emptyText")}
            actionHref="/admin/chat/"
            actionLabel={t("khata.openChat")}
          />
        </Card>
      )}

      {data && data.length > 0 && (
        <>
          {/* Wide screens: a table */}
          <Card flush className="hidden overflow-hidden xl:block">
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
          </Card>

          {/* Phones: cards */}
          <ul className="space-y-3 xl:hidden">
            {data.map((reminder) => (
              <li key={reminder.id} className="rounded-lg border border-line bg-surface shadow-card p-3">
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
    </PageContainer>
  );
}
