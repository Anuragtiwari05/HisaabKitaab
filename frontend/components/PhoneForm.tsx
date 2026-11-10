"use client";

// PhoneForm.tsx
// Job of this file: a small form to add or change a customer's phone number.
// It checks the number while the shopkeeper types (10 digits, starting with
// 6 to 9) before sending it to the backend, which checks it again.

import { useState, type FormEvent } from "react";
import { errorMessage, updatePhone } from "@/lib/api";
import { cleanPhone, PHONE_HELP, showPhone } from "@/lib/phone";

export default function PhoneForm({
  customerId,
  currentPhone,
  onSaved,
}: {
  customerId: number;
  currentPhone: string | null;
  /** Called after the number is saved, so the lists can refresh. */
  onSaved: () => void;
}) {
  const [value, setValue] = useState(showPhone(currentPhone));
  const [problem, setProblem] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);

  async function save(event: FormEvent) {
    event.preventDefault();
    setSaved(false);
    // Check in the browser first, to answer quickly
    const digits = cleanPhone(value);
    if (!digits) {
      setProblem(PHONE_HELP);
      return;
    }
    setProblem(null);
    setSaving(true);
    try {
      await updatePhone(customerId, digits);
      setSaved(true);
      onSaved();
    } catch (error) {
      setProblem(errorMessage(error));
    } finally {
      setSaving(false);
    }
  }

  return (
    <form onSubmit={save} noValidate className="rounded-2xl border border-line bg-canvas p-4">
      <label htmlFor="phone-input" className="block font-semibold">
        Add or edit phone number
      </label>
      <p id="phone-help" className="text-sm text-muted">
        WhatsApp reminders ke liye number zaroori hai.
      </p>
      <div className="mt-2 flex gap-2">
        <input
          id="phone-input"
          type="tel"
          inputMode="numeric"
          autoComplete="off"
          value={value}
          onChange={(event) => {
            setValue(event.target.value);
            setSaved(false);
          }}
          placeholder="98765 43210"
          aria-invalid={problem !== null}
          aria-describedby={problem ? "phone-error" : "phone-help"}
          className="min-h-12 min-w-0 flex-1 rounded-xl border border-line bg-surface px-4"
        />
        <button
          type="submit"
          disabled={saving}
          className="min-h-12 rounded-xl bg-brand px-5 font-semibold text-white hover:bg-brand-dark disabled:opacity-60"
        >
          {saving ? "Saving..." : "Save"}
        </button>
      </div>
      {problem && (
        <p id="phone-error" role="alert" className="mt-2 text-credit">
          {problem}
        </p>
      )}
      {saved && (
        <p role="status" className="mt-2 font-semibold text-payment">
          Number save ho gaya.
        </p>
      )}
    </form>
  );
}
