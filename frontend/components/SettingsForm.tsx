"use client";

// SettingsForm.tsx
// Job of this file: the "Shop details" panel of the Settings page. The Shop ID is shown but cannot
// be changed (the link and the QR code depend on it). Everything else can be edited: shop name,
// owner name, WhatsApp number for orders, address and phone (printed on bills), the free delivery
// amount and the overdue days. The server checks every box again and answers with a short code
// and the box name, which is shown under that box in the owner's language.

import { useState, type FormEvent } from "react";
import { saveShopSettings } from "@/lib/api";
import { useI18n, type Key } from "@/lib/i18n";
import { ownerErrorField, ownerErrorKey } from "@/lib/owner-errors";
import type { OwnerShop } from "@/lib/types";
import Field from "./owner/Field";
import { Panel } from "./ui";

/** The ten digits of a stored WhatsApp number (91 and ten digits). */
function tenDigits(stored: string): string {
  return stored.length === 12 && stored.startsWith("91") ? stored.slice(2) : stored;
}

/** A whole number from a box, or null when the text is not one. */
function wholeNumber(text: string): number | null {
  return /^\d{1,9}$/.test(text.trim()) ? Number(text.trim()) : null;
}

export default function SettingsForm({ shop, onSaved }: { shop: OwnerShop; onSaved: (shop: OwnerShop) => void }) {
  const { t } = useI18n();
  const [form, setForm] = useState({
    name: shop.name,
    owner: shop.owner_name,
    whatsapp: tenDigits(shop.whatsapp_number),
    address: shop.address ?? "",
    phone: shop.phone ?? "",
    freeDelivery: String(shop.free_delivery_above),
    overdueDays: String(shop.overdue_days),
  });
  const [busy, setBusy] = useState(false);
  const [saved, setSaved] = useState(false);
  const [fieldError, setFieldError] = useState<{ field: string; key: Key } | null>(null);
  const [generalError, setGeneralError] = useState<Key | null>(null);

  const link = typeof window === "undefined" ? `/s/${shop.slug}/` : `${window.location.origin}/s/${shop.slug}/`;

  const set = (name: keyof typeof form) => (event: { target: { value: string } }) => {
    setForm((previous) => ({ ...previous, [name]: event.target.value }));
    setSaved(false);
  };
  const errorFor = (field: string): string | null => (fieldError?.field === field ? t(fieldError.key) : null);

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    if (busy) return;
    setFieldError(null);
    setGeneralError(null);
    setSaved(false);
    const amount = wholeNumber(form.freeDelivery);
    if (amount === null) return setFieldError({ field: "free_delivery_above", key: "owner.err.amount_invalid" });
    const days = wholeNumber(form.overdueDays);
    if (days === null) return setFieldError({ field: "overdue_days", key: "owner.err.days_invalid" });

    setBusy(true);
    try {
      const answer = await saveShopSettings({
        name: form.name,
        owner_name: form.owner,
        whatsapp_number: form.whatsapp.replace(/\D/g, ""),
        address: form.address,
        phone: form.phone,
        free_delivery_above: amount,
        overdue_days: days,
      });
      onSaved(answer);
      setSaved(true);
    } catch (error) {
      const key = ownerErrorKey(error);
      const field = ownerErrorField(error);
      if (field) setFieldError({ field, key });
      else setGeneralError(key);
    } finally {
      setBusy(false);
    }
  };

  return (
    <Panel title={t("settings.shopPanel")}>
      <form onSubmit={submit} noValidate className="max-w-xl">
        <div className="mb-4 rounded-md border border-line bg-canvas px-3 py-2">
          <p className="text-sm text-muted">{t("settings.shopId")}</p>
          <p className="break-all text-lg font-semibold">{shop.slug}</p>
          <p className="mt-1 text-sm text-muted">{t("settings.link")}</p>
          <p className="break-all">{link}</p>
          <p className="mt-1 text-sm text-muted">{t("settings.shopIdNote")}</p>
        </div>

        <Field label={t("settings.shopName")} value={form.name} onChange={set("name")} maxLength={60} required error={errorFor("name")} />
        <Field label={t("settings.ownerName")} value={form.owner} onChange={set("owner")} maxLength={60} required error={errorFor("owner_name")} />
        <Field
          label={t("settings.whatsapp")}
          prefix="+91"
          type="tel"
          inputMode="numeric"
          value={form.whatsapp}
          onChange={set("whatsapp")}
          required
          error={errorFor("whatsapp_number")}
        />
        <Field label={t("settings.address")} value={form.address} onChange={set("address")} maxLength={200} error={errorFor("address")} />
        <Field label={t("settings.phone")} type="tel" value={form.phone} onChange={set("phone")} maxLength={30} error={errorFor("phone")} />
        <Field
          label={t("settings.freeDelivery")}
          inputMode="numeric"
          value={form.freeDelivery}
          onChange={set("freeDelivery")}
          help={t("settings.freeDeliveryHelp")}
          error={errorFor("free_delivery_above")}
        />
        <Field
          label={t("settings.overdueDays")}
          inputMode="numeric"
          value={form.overdueDays}
          onChange={set("overdueDays")}
          help={t("settings.overdueHelp")}
          error={errorFor("overdue_days")}
        />

        {generalError && (
          <p role="alert" className="mb-4 rounded-md border border-credit/40 bg-credit-soft px-3 py-2 text-credit">
            {t(generalError)}
          </p>
        )}
        <div className="flex flex-wrap items-center gap-3">
          <button
            type="submit"
            disabled={busy}
            className="min-h-12 rounded-md bg-brand px-6 font-semibold text-white hover:bg-brand-dark disabled:cursor-not-allowed disabled:opacity-60"
          >
            {busy ? t("common.saving") : t("settings.save")}
          </button>
          <p role="status" className="font-medium text-payment">
            {saved ? t("settings.saved") : ""}
          </p>
        </div>
      </form>
    </Panel>
  );
}
