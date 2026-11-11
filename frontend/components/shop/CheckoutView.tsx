"use client";

// shop/CheckoutView.tsx
// Job of this file: the checkout page. The customer fills in name, phone,
// address (landmark and note are optional), sees the order summary and the
// total, and taps "Order on WhatsApp".
//
// What happens on that tap:
//   1. The form is checked here first (quick feedback), then the server checks again.
//   2. The cart is sent to the server. The server uses the CURRENT prices from its
//      database and works out the total itself.
//   3. If an item became unavailable or its price changed, nothing is ordered. The
//      customer sees what changed and the updated cart, and can order again.
//   4. If it worked, the parent opens WhatsApp with the ready message.

import { useEffect, useRef, useState, type FormEvent } from "react";
import { ApiError, placeOrder } from "@/lib/api";
import { formatRupees } from "@/lib/format";
import { cleanPhone } from "@/lib/phone";
import type { CartChange, CheckoutDetails, PlacedOrder } from "@/lib/types";
import { WhatsAppIcon } from "../Icons";
import { cartCount, cartTotal, type CartItem } from "./CartPanel";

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

/** A sentence for each change the server reported. */
function describeChange(change: CartChange): string {
  const name = change.name || "An item";
  if (change.reason === "price_changed") {
    return `${name}: the price changed from ${formatRupees(change.old_price ?? 0)} to ${formatRupees(change.new_price ?? 0)}.`;
  }
  if (change.reason === "unavailable") return `${name} is out of stock, so it was removed from your cart.`;
  return `${name} is no longer sold, so it was removed from your cart.`;
}

export default function CheckoutView({
  items,
  refreshing,
  onBack,
  onChangesFound,
  onPlaced,
}: {
  items: CartItem[];
  /** True while the shop prices are being loaded again (after the cart changed). */
  refreshing: boolean;
  onBack: () => void;
  /** The server said the cart changed. The parent reloads the shop prices and cleans the cart. */
  onChangesFound: (changes: CartChange[]) => void;
  /** The order was saved. */
  onPlaced: (order: PlacedOrder, details: CheckoutDetails) => void;
}) {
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

  /** Checks the form in the browser. Returns the first wrong field, or null. */
  const validate = (): Field | null => {
    const found: Partial<Record<Field, string>> = {};
    if (details.name.trim().length < 2) found.name = "Please enter your name.";
    if (!cleanPhone(details.phone)) found.phone = "Enter a 10 digit mobile number starting with 6, 7, 8 or 9.";
    if (details.address.trim().length < 5) found.address = "Please enter your full address.";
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
        setProblem("You have sent several orders in a short time. Please wait a while, or call the shop directly.");
      } else {
        const field = result.field as Field | null;
        if (field && ["name", "phone", "address"].includes(field)) {
          setErrors({ [field]: result.message });
          document.getElementById(`checkout-${field}`)?.focus();
        } else {
          setProblem(result.message);
        }
      }
    } catch (error) {
      setProblem(
        error instanceof ApiError && error.code === "network"
          ? "We could not reach the shop. Please check your internet and try again."
          : "Something went wrong while placing your order. Please try again in a moment.",
      );
    } finally {
      setBusy(false);
    }
  };

  const input =
    "min-h-12 w-full rounded-md border bg-surface px-3 hover:border-ink/40 aria-[invalid=true]:border-credit";
  const label = "mb-1 block font-medium";
  const errorText = (field: Field) =>
    errors[field] ? (
      <p id={`checkout-${field}-error`} className="mt-1 text-credit">
        {errors[field]}
      </p>
    ) : null;
  const total = cartTotal(items);

  return (
    <div className="mx-auto max-w-5xl px-4 py-5">
      <button type="button" onClick={onBack} className="mb-3 inline-flex min-h-11 items-center font-medium text-brand hover:underline">
        Back to the shop
      </button>
      <h1 className="mb-4 text-[26px] font-semibold leading-tight">Checkout</h1>

      {changes.length > 0 && (
        <div role="alert" className="mb-4 rounded-md border border-warn/40 bg-warn-soft px-4 py-3 text-warn">
          <p className="font-semibold">Your cart changed while you were shopping</p>
          <ul className="mt-1 list-disc space-y-1 pl-5">
            {changes.map((change) => (
              <li key={`${change.product_id}-${change.reason}`}>{describeChange(change)}</li>
            ))}
          </ul>
          <p className="mt-2">{items.length > 0 ? "Please check the updated cart and total below, then press Order on WhatsApp again." : "Your cart is now empty."}</p>
        </div>
      )}

      {problem && (
        <div role="alert" className="mb-4 rounded-md border border-credit/40 bg-credit-soft px-4 py-3 text-credit">
          {problem}
        </div>
      )}

      <form onSubmit={submit} noValidate className="grid items-start gap-5 lg:grid-cols-[1fr_380px]">
        <section aria-labelledby="details-heading" className="space-y-4 rounded-md border border-line bg-surface p-4">
          <h2 id="details-heading" className="text-xl font-semibold">
            Your details
          </h2>

          <div>
            <label htmlFor="checkout-name" className={label}>
              Name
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
              Mobile number
            </label>
            <input
              id="checkout-phone"
              type="tel"
              inputMode="numeric"
              autoComplete="tel-national"
              placeholder="10 digit number"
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
              Full address
            </label>
            <textarea
              id="checkout-address"
              rows={3}
              autoComplete="street-address"
              placeholder="House or flat number, building, street, area"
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
              Landmark <span className="font-normal text-muted">(optional)</span>
            </label>
            <input
              id="checkout-landmark"
              value={details.landmark}
              maxLength={120}
              placeholder="For example, near the temple"
              onChange={(event) => set("landmark", event.target.value)}
              className={`${input} border-line-strong`}
            />
          </div>

          <div>
            <label htmlFor="checkout-note" className={label}>
              Note for the shop <span className="font-normal text-muted">(optional)</span>
            </label>
            <textarea
              id="checkout-note"
              rows={2}
              value={details.note}
              maxLength={300}
              placeholder="For example, please deliver after 6 PM"
              onChange={(event) => set("note", event.target.value)}
              className={`${input} border-line-strong py-2`}
            />
          </div>
        </section>

        <section aria-labelledby="summary-heading" className="rounded-md border border-line bg-surface lg:sticky lg:top-4">
          <h2 id="summary-heading" className="px-4 pt-4 text-xl font-semibold">
            Order summary
          </h2>
          {items.length === 0 ? (
            <p className="px-4 py-6 text-muted">Your cart is empty. Go back to the shop and add some items.</p>
          ) : (
            <ul className="mt-3 divide-y divide-line border-y border-line">
              {items.map(({ product, qty }) => (
                <li key={product.id} className="flex items-start justify-between gap-3 px-4 py-2.5">
                  <span className="min-w-0">
                    <span className="block font-medium leading-snug">{product.name}</span>
                    <span className="text-muted">
                      {product.unit} · {formatRupees(product.price)} x {qty}
                    </span>
                  </span>
                  <span className="font-semibold tabular-nums">{formatRupees(product.price * qty)}</span>
                </li>
              ))}
            </ul>
          )}
          <div className="p-4">
            <div className="flex items-baseline justify-between">
              <p className="text-lg font-semibold">Total ({cartCount(items)} {cartCount(items) === 1 ? "item" : "items"})</p>
              <p className="text-2xl font-bold tabular-nums">{formatRupees(total)}</p>
            </div>
            <button
              type="submit"
              disabled={busy || refreshing || items.length === 0}
              className="mt-3 inline-flex min-h-12 w-full items-center justify-center gap-2 rounded-md bg-brand px-4 text-lg font-semibold text-white hover:bg-brand-dark disabled:cursor-not-allowed disabled:opacity-60"
            >
              <WhatsAppIcon width={22} height={22} />
              {busy ? "Placing your order..." : refreshing ? "Updating prices..." : "Order on WhatsApp"}
            </button>
            <p className="mt-2 text-muted">
              We save your order and open WhatsApp with the message ready. Press send there so the shop gets it.
            </p>
          </div>
        </section>
      </form>
    </div>
  );
}
