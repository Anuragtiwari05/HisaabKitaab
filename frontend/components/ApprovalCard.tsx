"use client";

// ApprovalCard.tsx
// Job of this file: the card shown inside the chat when reminders are drafted.
// For each customer it shows the name, the amount owed and the message,
// with Approve and Reject buttons. Nothing is sent until the shopkeeper
// decides about EVERY reminder and taps "Send approved".

import { chooseReminder, submitDecisions, type ApprovalState } from "@/lib/chat-store";
import { formatRupees } from "@/lib/format";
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
  const { reminders, choices, submitted } = approval;
  const undecided = reminders.filter((reminder) => !choices[reminder.reminder_id]).length;
  const approvedCount = reminders.filter((reminder) => choices[reminder.reminder_id] === "approve").length;

  return (
    <section aria-label="Reminders waiting for approval" className="mt-3 space-y-3">
      {reminders.map((reminder) => {
        const choice = choices[reminder.reminder_id];
        return (
          <article key={reminder.reminder_id} className="rounded-2xl border border-line bg-surface p-4 shadow-sm">
            <div className="flex items-start justify-between gap-3">
              <h3 className="text-lg font-bold">{reminder.customer_name}</h3>
              <p className="text-right font-bold text-credit">{formatRupees(reminder.amount)}</p>
            </div>
            {reminder.days_overdue !== null && (
              <p className="text-sm text-muted">{reminder.days_overdue} din se payment nahi aaya</p>
            )}
            <p className="mt-3 whitespace-pre-wrap break-words rounded-xl bg-canvas p-3">{reminder.message}</p>

            <div className="mt-3 grid grid-cols-2 gap-2">
              <button
                type="button"
                disabled={submitted}
                aria-pressed={choice === "approve"}
                aria-label={`Approve reminder for ${reminder.customer_name}`}
                onClick={() => chooseReminder(itemId, reminder.reminder_id, "approve")}
                className={`flex min-h-12 items-center justify-center gap-2 rounded-xl border-2 font-semibold disabled:opacity-60 ${
                  choice === "approve"
                    ? "border-payment bg-payment text-white"
                    : "border-payment/40 bg-surface text-payment hover:bg-payment-soft"
                }`}
              >
                <CheckIcon width={20} height={20} />
                Approve
              </button>
              <button
                type="button"
                disabled={submitted}
                aria-pressed={choice === "reject"}
                aria-label={`Reject reminder for ${reminder.customer_name}`}
                onClick={() => chooseReminder(itemId, reminder.reminder_id, "reject")}
                className={`flex min-h-12 items-center justify-center gap-2 rounded-xl border-2 font-semibold disabled:opacity-60 ${
                  choice === "reject"
                    ? "border-credit bg-credit text-white"
                    : "border-credit/40 bg-surface text-credit hover:bg-credit-soft"
                }`}
              >
                <CloseIcon width={20} height={20} />
                Reject
              </button>
            </div>
          </article>
        );
      })}

      {submitted ? (
        <p className="font-semibold text-muted">Decision bhej diya gaya.</p>
      ) : (
        <>
          <button
            type="button"
            disabled={undecided > 0 || busy}
            onClick={() => void submitDecisions(itemId)}
            className="min-h-14 w-full rounded-xl bg-brand px-5 text-lg font-bold text-white hover:bg-brand-dark disabled:cursor-not-allowed disabled:bg-line disabled:text-muted"
          >
            Send approved ({approvedCount})
          </button>
          {undecided > 0 && (
            <p className="text-sm text-muted">Har reminder par Approve ya Reject chuniye, tab button chalega.</p>
          )}
        </>
      )}
    </section>
  );
}
