"use client";

// ApprovalCard.tsx
// Job of this file: the block shown inside the chat when reminders are drafted.
// For each customer it shows the name, the amount owed and the message,
// with Approve and Reject buttons. Nothing is sent until the shopkeeper
// decides about EVERY reminder and taps the send button.

import { chooseReminder, submitDecisions, type ApprovalState } from "@/lib/chat-store";
import { formatRupees } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import { CheckIcon, CloseIcon } from "./Icons";

export default function ApprovalCard({
  itemId,
  approval,
  busy,
}: {
  itemId: string;
  approval: ApprovalState;
  busy: boolean;
}) {
  const { t } = useI18n();
  const { reminders, choices, submitted } = approval;
  const undecided = reminders.filter((reminder) => !choices[reminder.reminder_id]).length;
  const approvedCount = reminders.filter((reminder) => choices[reminder.reminder_id] === "approve").length;

  return (
    <section aria-label={t("approval.aria")} className="mt-3 space-y-3">
      {reminders.map((reminder) => {
        const choice = choices[reminder.reminder_id];
        return (
          <article key={reminder.reminder_id} className="rounded-md border border-line-strong bg-surface text-ink">
            <header className="flex items-start justify-between gap-3 border-b border-line bg-subtle px-3 py-2">
              <div>
                <h3 className="font-semibold">{reminder.customer_name}</h3>
                {reminder.days_overdue !== null && (
                  <p className="text-sm text-muted">{t("approval.daysSince", { days: reminder.days_overdue })}</p>
                )}
              </div>
              <p className="font-semibold tabular-nums text-credit">{formatRupees(reminder.amount)}</p>
            </header>
            <p className="whitespace-pre-wrap break-words px-3 py-3">{reminder.message}</p>

            <div className="grid grid-cols-2 border-t border-line">
              <button
                type="button"
                disabled={submitted}
                aria-pressed={choice === "approve"}
                aria-label={t("approval.approveFor", { name: reminder.customer_name })}
                onClick={() => chooseReminder(itemId, reminder.reminder_id, "approve")}
                className={`flex min-h-12 items-center justify-center gap-2 font-semibold disabled:opacity-60 ${
                  choice === "approve" ? "bg-payment text-white" : "text-payment hover:bg-payment-soft"
                }`}
              >
                <CheckIcon width={20} height={20} />
                {t("approval.approve")}
              </button>
              <button
                type="button"
                disabled={submitted}
                aria-pressed={choice === "reject"}
                aria-label={t("approval.rejectFor", { name: reminder.customer_name })}
                onClick={() => chooseReminder(itemId, reminder.reminder_id, "reject")}
                className={`flex min-h-12 items-center justify-center gap-2 border-l border-line font-semibold disabled:opacity-60 ${
                  choice === "reject" ? "bg-credit text-white" : "text-credit hover:bg-credit-soft"
                }`}
              >
                <CloseIcon width={20} height={20} />
                {t("approval.reject")}
              </button>
            </div>
          </article>
        );
      })}

      {submitted ? (
        <p className="font-medium text-muted">{t("approval.done")}</p>
      ) : (
        <>
          <button
            type="button"
            disabled={undecided > 0 || busy}
            onClick={() => void submitDecisions(itemId)}
            className="min-h-12 w-full rounded-md bg-brand px-6 font-semibold text-white hover:bg-brand-dark disabled:cursor-not-allowed disabled:bg-line disabled:text-muted"
          >
            {t("approval.send", { count: approvedCount })}
          </button>
          {undecided > 0 && <p className="text-sm text-muted">{t("approval.chooseAll")}</p>}
        </>
      )}
    </section>
  );
}
