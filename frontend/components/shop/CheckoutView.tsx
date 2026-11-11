"use client";

// shop/CheckoutView.tsx
// Job of this file: the checkout page. The customer fills in name, phone,
// address (landmark and note are optional), sees the order summary, the free delivery
// message and the total, and taps the green "Order on WhatsApp" button.
// Every text is translated (English, Hindi, Marathi).
//
// What happens on that tap:
//   1. The form is checked here first (quick feedback), then the server checks again.
//   2. The cart is sent to the server. The server uses the CURRENT prices from its
//      database and works out the total itself. The WhatsApp message to the shopkeeper
//      always lists the product names in English, so the shopkeeper can read it.
//   3. If an item became unavailable or its price changed, nothing is ordered. The
//      customer sees what changed and the updated cart, and can order again.
//   4. If it worked, the parent opens WhatsApp with the ready message.

import { useEffect, useRef, useState, type FormEvent } from "react";
import { ApiError, placeOrder } from "@/lib/api";
import { formatRupees } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import { localName } from "@/lib/names";
import { cleanPhone } from "@/lib/phone";
import type { CartChange, CheckoutDetails, PlacedOrder } from "@/lib/types";
import { WhatsAppIcon } from "../Icons";
import { cartCount, cartTotal, DeliveryProgress, type CartItem } from "./CartPanel";

const SAVED_DETAILS_KEY = "hisaabkitaab-customer-v1";
type Field = "name" | "phone" | "address";

/** Reads the details the customer typed last time (never the note). */
function loadSavedDetails(): CheckoutDetails {
  const empty = { name: "", phone: "", address: "", landmark: "", note: "" };
  try {
    const saved = JSON.parse(window.localStorage.getItem(SAVED_DETAILS_KEY) ?? "{}");
    return {
      ...empty,
      name: String(saved.name ?? ""),
      phone: String(saved.phone ?? ""),
      address: String(saved.address ?? ""),
      landmark: String(saved.landmark ?? ""),
    };
  } catch {
    return empty;
  }
}

export default function CheckoutView({
  slug,
  items,
  freeDeliveryAbove,
  refreshing,
  onBack,
  onChangesFound,
  onPlaced,
}: {
  /** The Shop ID the order is sent to. */
  slug: string;
  items: CartItem[];
  freeDeliveryAbove: number;
  /** True while the shop prices are being loaded again (after the cart changed). */
  refreshing: boolean;
  onBack: () => void;
  /** The server said the cart changed. The parent reloads the shop prices and cleans the cart. */
  onChangesFound: (changes: CartChange[]) => void;
  /** The order was saved. */
  onPlaced: (order: PlacedOrder, details: CheckoutDetails) => void;
}) {
  const { t, lang } = useI18n();
  const [details, setDetails] = useState<CheckoutDetails>({ name: "", phone: "", address: "", landmark: "", note: "" });
  const [errors, setErrors] = useState<Partial<Record<Field, string>>>({});
  const [busy, setBusy] = useState(false);
  const [changes, setChanges] = useState<CartChange[]>([]);
  const [problem, setProblem] = useState<string | null>(null);
  const firstLoad = useRef(true);

  // Fill in the details from the last visit (after the first paint, so the server and browser agree)
  useEffect(() => {
    if (firstLoad.current) {
      firstLoad.current = false;
      setDetails(loadSavedDetails());
    }
    window.scrollTo({ top: 0 });
  }, []);

  const set = (field: keyof CheckoutDetails, value: string) => {
    setDetails((current) => ({ ...current, [field]: value }));
    if (field in errors) setErrors((current) => ({ ...current, [field]: undefined }));
  };

  /** The sentence for each change the server reported (in the chosen language). */
  const describeChange = (change: CartChange): string => {
    const name = change.name || t("shop.anItem");
    if (change.reason === "price_changed") {
      return t("shop.changedPrice", { name, old: formatRupees(change.old_price ?? 0), new: formatRupees(change.new_price ?? 0) });
    }
    return t(change.reason === "unavailable" ? "shop.changedUnavailable" : "shop.changedRemoved", { name });
  };

  /** Checks the form in the browser. Returns the first wrong field, or null. */
  const validate = (): Field | null => {
    const found: Partial<Record<Field, string>> = {};
    if (details.name.trim().length < 2) found.name = t("shop.errName");
    if (!cleanPhone(details.phone)) found.phone = t("shop.errPhone");
    if (details.address.trim().length < 5) found.address = t("shop.errAddress");
    setErrors(found);
    return (["name", "phone", "address"] as Field[]).find((field) => found[field]) ?? null;
  };

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    if (busy) return;
    setProblem(null);
    setChanges([]);
    const firstWrong = validate();
    if (firstWrong) {
      document.getElementById(`checkout-${firstWrong}`)?.focus();
      return;
    }

    setBusy(true);
    try {
      const result = await placeOrder(
        slug,
        items.map(({ product, qty }) => ({ product_id: product.id, quantity: qty, expected_price: product.price })),
        { ...details, phone: cleanPhone(details.phone) ?? details.phone },
      );
      if (result.kind === "ok") {
        try {
          // Remember the details for next time (not the note)
          window.localStorage.setItem(
            SAVED_DETAILS_KEY,
            JSON.stringify({ name: details.name, phone: details.phone, address: details.address, landmark: details.landmark }),
          );
        } catch {
          // Saving is only a convenience
        }
        onPlaced(result.order, details);
        return;
      }
      if (result.kind === "changed") {
        setChanges(result.changes);
        onChangesFound(result.changes);
      } else if (result.kind === "limited") {
        setProblem(t("shop.limited"));
      } else {
        // The server names the wrong field; we show OUR translated message for it
        const field = result.field as Field | null;
        if (field === "name" || field === "phone" || field === "address") {
          const messages: Record<Field, string> = { name: t("shop.errName"), phone: t("shop.errPhone"), address: t("shop.errAddress") };
          setErrors({ [field]: messages[field] });
          document.getElementById(`checkout-${field}`)?.focus();
        } else {
          setProblem(t("shop.orderError"));
        }
      }
    } catch (error) {
      setProblem(error instanceof ApiError && error.code === "network" ? t("shop.networkError") : t("shop.orderError"));
    } finally {
      setBusy(false);
    }
  };

  const input = "min-h-12 w-full rounded-lg border bg-surface px-3 hover:border-ink/40 aria-[invalid=true]:border-credit";
  const label = "mb-1 block font-medium";
  const errorText = (field: Field) =>
    errors[field] ? (
      <p id={`checkout-${field}-error`} className="mt-1 text-credit">
        {errors[field]}
      </p>
    ) : null;
  const total = cartTotal(items);
  const count = cartCount(items);

  return (
    <div className="mx-auto max-w-5xl px-4 py-5">
      <button type="button" onClick={onBack} className="mb-3 inline-flex min-h-11 items-center font-medium text-action hover:underline">
        {t("shop.backToShop")}
      </button>
      <h1 className="mb-4 text-[26px] font-bold leading-tight">{t("shop.checkoutTitle")}</h1>

      {changes.length > 0 && (
        <div role="alert" className="mb-4 rounded-xl border border-warn/40 bg-warn-soft px-4 py-3 text-warn">
          <p className="font-semibold">{t("shop.changedTitle")}</p>
          <ul className="mt-1 list-disc space-y-1 pl-5">
            {changes.map((change) => (
              <li key={`${change.product_id}-${change.reason}`}>{describeChange(change)}</li>
            ))}
          </ul>
          <p className="mt-2">{items.length > 0 ? t("shop.changedCheck") : t("shop.changedEmpty")}</p>
        </div>
      )}

      {problem && (
        <div role="alert" className="mb-4 rounded-xl border border-credit/40 bg-credit-soft px-4 py-3 text-credit">
          {problem}
        </div>
      )}

      <form onSubmit={submit} noValidate className="grid items-start gap-5 lg:grid-cols-[1fr_380px]">
        <section aria-labelledby="details-heading" className="space-y-4 rounded-xl border border-line bg-surface p-4">
          <h2 id="details-heading" className="text-xl font-bold">
            {t("shop.yourDetails")}
          </h2>

          <div>
            <label htmlFor="checkout-name" className={label}>
              {t("shop.name")}
            </label>
            <input
              id="checkout-name"
              autoComplete="name"
              value={details.name}
              maxLength={80}
              onChange={(event) => set("name", event.target.value)}
              aria-invalid={Boolean(errors.name)}
              aria-describedby={errors.name ? "checkout-name-error" : undefined}
              className={`${input} ${errors.name ? "border-credit" : "border-line-strong"}`}
            />
            {errorText("name")}
          </div>

          <div>
            <label htmlFor="checkout-phone" className={label}>
              {t("shop.phone")}
            </label>
            <input
              id="checkout-phone"
              type="tel"
              inputMode="numeric"
              autoComplete="tel-national"
              placeholder={t("shop.phonePlaceholder")}
              value={details.phone}
              maxLength={16}
              onChange={(event) => set("phone", event.target.value)}
              aria-invalid={Boolean(errors.phone)}
              aria-describedby={errors.phone ? "checkout-phone-error" : undefined}
              className={`${input} ${errors.phone ? "border-credit" : "border-line-strong"}`}
            />
            {errorText("phone")}
          </div>

          <div>
            <label htmlFor="checkout-address" className={label}>
              {t("shop.address")}
            </label>
            <textarea
              id="checkout-address"
              rows={3}
              autoComplete="street-address"
              placeholder={t("shop.addressPlaceholder")}
              value={details.address}
              maxLength={300}
              onChange={(event) => set("address", event.target.value)}
              aria-invalid={Boolean(errors.address)}
              aria-describedby={errors.address ? "checkout-address-error" : undefined}
              className={`${input} py-2 ${errors.address ? "border-credit" : "border-line-strong"}`}
            />
            {errorText("address")}
          </div>

          <div>
            <label htmlFor="checkout-landmark" className={label}>
              {t("shop.landmark")} <span className="font-normal text-muted">{t("shop.optional")}</span>
            </label>
            <input
              id="checkout-landmark"
              value={details.landmark}
              maxLength={120}
              placeholder={t("shop.landmarkPlaceholder")}
              onChange={(event) => set("landmark", event.target.value)}
              className={`${input} border-line-strong`}
            />
          </div>

          <div>
            <label htmlFor="checkout-note" className={label}>
              {t("shop.note")} <span className="font-normal text-muted">{t("shop.optional")}</span>
            </label>
            <textarea
              id="checkout-note"
              rows={2}
              value={details.note}
              maxLength={300}
              placeholder={t("shop.notePlaceholder")}
              onChange={(event) => set("note", event.target.value)}
              className={`${input} border-line-strong py-2`}
            />
          </div>
        </section>

        <section aria-labelledby="summary-heading" className="rounded-xl border border-line bg-surface lg:sticky lg:top-4">
          <h2 id="summary-heading" className="px-4 pt-4 text-xl font-bold">
            {t("shop.orderSummary")}
          </h2>
          {items.length === 0 ? (
            <p className="px-4 py-6 text-muted">{t("shop.cartEmptyCheckout")}</p>
          ) : (
            <ul className="mt-3 divide-y divide-line border-y border-line">
              {items.map(({ product, qty }) => (
                <li key={product.id} className="flex items-start justify-between gap-3 px-4 py-2.5">
                  <span className="min-w-0">
                    <span className="block font-medium leading-snug">{localName(product, lang)}</span>
                    <span className="text-sm text-muted">
                      {product.unit} · {formatRupees(product.price)} x {qty}
                    </span>
                  </span>
                  <span className="font-semibold tabular-nums">{formatRupees(product.price * qty)}</span>
                </li>
              ))}
            </ul>
          )}
          <div className="space-y-3 p-4">
            {items.length > 0 && <DeliveryProgress total={total} threshold={freeDeliveryAbove} />}
            <div className="flex items-baseline justify-between">
              <p className="text-lg font-semibold">{t("shop.totalItems", { count })}</p>
              <p className="text-2xl font-bold tabular-nums">{formatRupees(total)}</p>
            </div>
            <button
              type="submit"
              disabled={busy || refreshing || items.length === 0}
              className="inline-flex min-h-12 w-full items-center justify-center gap-2 rounded-xl bg-action px-4 text-lg font-bold text-white hover:bg-action-dark disabled:cursor-not-allowed disabled:opacity-60"
            >
              <WhatsAppIcon width={22} height={22} />
              {busy ? t("shop.placing") : refreshing ? t("shop.updatingPrices") : t("shop.orderOnWhatsapp")}
            </button>
            <p className="text-sm text-muted">{t("shop.checkoutNote")}</p>
          </div>
        </section>
      </form>
    </div>
  );
}
