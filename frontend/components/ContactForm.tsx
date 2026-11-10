"use client";

// ContactForm.tsx
// Job of this file: a small form to add or change a customer's phone number
// and address. The phone is checked while saving (10 digits, starting with
// 6 to 9) before it is sent to the backend, which checks it again.

import { useState, type FormEvent } from "react";
import { errorKey, updateAddress, updatePhone } from "@/lib/api";
import { useI18n, type Key } from "@/lib/i18n";
import { cleanPhone, showPhone } from "@/lib/phone";

export default function ContactForm({
  customerId,
  phone,
  address,
  onSaved,
}: {
  customerId: number;
  phone: string | null;
  address: string | null;
  /** Called after saving, so the lists can refresh. */
  onSaved: () => void;
}) {
  const { t } = useI18n();
  const [phoneText, setPhoneText] = useState(showPhone(phone));
  const [addressText, setAddressText] = useState(address ?? "");
  const [problem, setProblem] = useState<Key | null>(null);
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);

  async function save(event: FormEvent) {
    event.preventDefault();
    setSaved(false);

    // Check the phone in the browser first, to answer quickly
    const digits = phoneText.trim() ? cleanPhone(phoneText) : null;
    if (phoneText.trim() && !digits) {
      setProblem("customer.invalidPhone");
      return;
    }
    setProblem(null);
    setSaving(true);
    try {
      // Only send what really changed
      if (digits && digits !== cleanPhone(showPhone(phone))) await updatePhone(customerId, digits);
      if (addressText.trim() !== (address ?? "").trim()) await updateAddress(customerId, addressText);
      setSaved(true);
      onSaved();
    } catch (error) {
      setProblem(errorKey(error));
    } finally {
      setSaving(false);
    }
  }

  const fieldClass = "w-full rounded-md border border-line-strong bg-surface px-3 py-2 hover:border-ink/40";

  return (
    <form onSubmit={save} noValidate className="space-y-4">
      <div>
        <label htmlFor="contact-phone" className="mb-1 block font-medium">
          {t("customer.phone")}
        </label>
        <input
          id="contact-phone"
          type="tel"
          inputMode="numeric"
          autoComplete="off"
          value={phoneText}
          onChange={(event) => {
            setPhoneText(event.target.value);
            setSaved(false);
          }}
          placeholder="98765 43210"
          aria-invalid={problem === "customer.invalidPhone"}
          aria-describedby="contact-phone-hint"
          className={`${fieldClass} min-h-11`}
        />
        <p id="contact-phone-hint" className="mt-1 text-sm text-muted">
          {t("customer.phoneHint")}
        </p>
      </div>

      <div>
        <label htmlFor="contact-address" className="mb-1 block font-medium">
          {t("customer.address")}
        </label>
        <textarea
          id="contact-address"
          rows={2}
          maxLength={300}
          value={addressText}
          onChange={(event) => {
            setAddressText(event.target.value);
            setSaved(false);
          }}
          placeholder={t("customer.addressPlaceholder")}
          className={`${fieldClass} resize-y`}
        />
      </div>

      <div className="flex flex-wrap items-center gap-3">
        <button
          type="submit"
          disabled={saving}
          className="min-h-11 rounded-md bg-brand px-5 font-semibold text-white hover:bg-brand-dark disabled:opacity-60"
        >
          {saving ? t("common.saving") : t("customer.saveContact")}
        </button>
        {problem && (
          <p role="alert" className="text-credit">
            {t(problem)}
          </p>
        )}
        {saved && (
          <p role="status" className="font-medium text-payment">
            {t("customer.savedOk")}
          </p>
        )}
      </div>
    </form>
  );
}
