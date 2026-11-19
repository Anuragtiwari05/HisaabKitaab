"use client";

// products/ProductRow.tsx
// Job of this file: one product row on the Products page.
//   - Name, unit and price are edited right in the row. A change is saved when you leave the
//     box or press Enter; Escape puts the old value back.
//   - Stock is a [-] number [+] stepper (see StockStepper). It saves by itself 0.6 seconds after the
//     last change, never goes below 0, and "Don't track stock" means "not counted".
//   - A switch marks the product in stock or out of stock.
//   - A stock badge: "Stock: 12", "Low stock: 3", "Sold out" or "Not counted".
//   - Move up and down, delete (the page asks first), photo, Hindi and Marathi names.

import { Check, ChevronDown, ChevronUp, Trash2 } from "lucide-react";
import { useEffect, useRef, useState, type KeyboardEvent } from "react";
import { updateProduct } from "@/lib/api";
import { useI18n, type Key } from "@/lib/i18n";
import type { AdminProduct } from "@/lib/types";
import { field, iconButton, invalidField, LOW_STOCK_LIMIT, parsePrice, PhotoButton } from "./shared";
import StockStepper from "./StockStepper";

/** How long to wait after the last tap on [-] or [+] before saving. */
const STOCK_SAVE_DELAY_MS = 600;

type Editable = "name" | "name_hi" | "name_mr" | "unit" | "price";

/** A warning under the stock box. Only low stock and sold out need words: the number and the switch say the rest. */
function StockBadge({ stock, soldOut }: { stock: number | null; soldOut: boolean }) {
  const { t } = useI18n();
  if (stock === null) return null;
  if (soldOut || stock <= 0) return <span className="text-sm font-semibold text-credit">{t("stock.soldOut")}</span>;
  if (stock <= LOW_STOCK_LIMIT) return <span className="text-sm font-semibold text-warn">{t("stock.low", { count: stock })}</span>;
  return null;
}

export default function ProductRow({
  product,
  isFirst,
  isLast,
  onChanged,
  onFail,
  onAskDelete,
  onOpenPhoto,
  onMove,
}: {
  product: AdminProduct;
  isFirst: boolean;
  isLast: boolean;
  onChanged: () => void;
  onFail: (error: unknown) => void;
  onAskDelete: (product: AdminProduct) => void;
  onOpenPhoto: (product: AdminProduct) => void;
  onMove: (product: AdminProduct, direction: "up" | "down") => void;
}) {
  const { t } = useI18n();
  const [status, setStatus] = useState<"idle" | "saving" | "saved" | "invalid">("idle");
  const [invalidKey, setInvalidKey] = useState<Key | null>(null);
  // The switch shows the new state at once, before the server answers
  const [pendingAvailable, setPendingAvailable] = useState<boolean | null>(null);
  const available = pendingAvailable ?? product.is_available;
  // The Hindi and Marathi name boxes are hidden until asked for, to keep the row short
  const [showNames, setShowNames] = useState(false);

  /** The text a box shows for the saved value. */
  const savedText = (which: Editable): string => {
    if (which === "price") return String(product.price);
    return product[which] ?? "";
  };

  /** Saves one changed field. `reset` puts the old text back in the box when the save fails. */
  const save = async (changes: Parameters<typeof updateProduct>[1], reset?: () => void) => {
    setStatus("saving");
    try {
      await updateProduct(product.id, changes);
      setStatus("saved");
      setTimeout(() => setStatus("idle"), 1800);
      onChanged();
    } catch (error) {
      reset?.();
      setStatus("idle");
      onFail(error);
    }
  };

  const reject = (key: Key, restore: () => void) => {
    setInvalidKey(key);
    setStatus("invalid");
    restore();
  };

  /** Called when a box loses focus or Enter is pressed: checks the text and saves it if it changed. */
  const commit = (which: Editable, input: HTMLInputElement) => {
    const text = input.value.trim();
    const restore = () => {
      input.value = savedText(which);
    };
    if (which === "name_hi" || which === "name_mr") {
      // Hindi and Marathi names may be empty (then the shop shows English)
      setStatus("idle");
      if (text !== savedText(which)) void save({ [which]: text }, restore);
      return;
    }
    if (which === "price") {
      const price = parsePrice(text);
      if (price === null) return reject("products.priceInvalid", restore);
      setStatus("idle");
      if (price !== product.price) void save({ price }, restore);
      return;
    }
    if (text === "") return reject(which === "name" ? "products.nameRequired" : "products.unitRequired", restore);
    setStatus("idle");
    if (text !== product[which]) void save({ [which]: text }, restore);
  };

  const onKey = (which: Editable) => (event: KeyboardEvent<HTMLInputElement>) => {
    if (event.key === "Enter") {
      event.preventDefault();
      commit(which, event.currentTarget);
    } else if (event.key === "Escape") {
      event.currentTarget.value = savedText(which);
      setStatus("idle");
    }
  };

  const toggleAvailable = async () => {
    const next = !available;
    setPendingAvailable(next);
    try {
      await updateProduct(product.id, { is_available: next });
      onChanged();
    } catch (error) {
      onFail(error);
    } finally {
      setPendingAvailable(null);
    }
  };

  // ----- Stock stepper: shows what was just chosen until the server has saved it -----
  const [stockEdit, setStockEdit] = useState<{ value: number | null; settled: boolean } | null>(null);
  const stockTimer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const unsavedStock = useRef<{ value: number | null } | null>(null);
  if (stockEdit?.settled && product.stock_quantity === stockEdit.value) setStockEdit(null);
  const shownStock = stockEdit ? stockEdit.value : product.stock_quantity;

  const saveStock = async (value: number | null) => {
    unsavedStock.current = null;
    setStatus("saving");
    try {
      await updateProduct(product.id, { stock_quantity: value });
      setStatus("saved");
      setTimeout(() => setStatus("idle"), 1800);
      // Newer taps keep their own pending edit; this one is only settled when it is still the latest
      setStockEdit((current) => (current && current.value === value ? { value, settled: true } : current));
      setTimeout(() => setStockEdit((current) => (current?.settled ? null : current)), 3000);
      onChanged();
    } catch (error) {
      setStockEdit(null);
      setStatus("idle");
      onFail(error);
    }
  };

  const changeStock = (value: number | null) => {
    setStockEdit({ value, settled: false });
    unsavedStock.current = { value };
    if (stockTimer.current) clearTimeout(stockTimer.current);
    stockTimer.current = setTimeout(() => void saveStock(value), STOCK_SAVE_DELAY_MS);
  };

  // Leaving the page within the delay must not lose the last change
  const productId = product.id;
  useEffect(
    () => () => {
      if (stockTimer.current) clearTimeout(stockTimer.current);
      const unsaved = unsavedStock.current;
      if (unsaved) void updateProduct(productId, { stock_quantity: unsaved.value }).catch(() => undefined);
    },
    [productId],
  );

  const invalid = status === "invalid";

  return (
    // Two blocks: the fields on the left (they wrap on narrow screens) and the buttons on the right
    <li className="grid gap-3 border-b border-line px-4 py-4 last:border-b-0 md:grid-cols-[minmax(0,1fr)_auto] md:gap-x-6">
      <div className="min-w-0 space-y-3">
        <div className="flex items-center gap-3">
          <PhotoButton name={product.name} photo={product} onOpen={() => onOpenPhoto(product)} size="size-14" />
          {/* key={...} makes the box show the new saved value after a reload */}
          <input
            key={`name-${product.id}-${product.name}`}
            defaultValue={product.name}
            maxLength={80}
            aria-label={`${t("products.productName")}: ${product.name}`}
            aria-invalid={invalid}
            onBlur={(event) => commit("name", event.currentTarget)}
            onKeyDown={onKey("name")}
            className={`${field} min-w-0 flex-1 font-semibold ${invalid ? invalidField : ""}`}
          />
        </div>

        <div className="flex flex-wrap items-start gap-3">
          <input
            key={`unit-${product.id}-${product.unit}`}
            defaultValue={product.unit}
            maxLength={30}
            aria-label={`${t("products.unit")}: ${product.name}`}
            onBlur={(event) => commit("unit", event.currentTarget)}
            onKeyDown={onKey("unit")}
            className={`${field} !w-28`}
          />
          <div className="relative w-32">
            <span aria-hidden="true" className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-muted">
              Rs.
            </span>
            <input
              key={`price-${product.id}-${product.price}`}
              type="number"
              inputMode="numeric"
              min={1}
              step={1}
              defaultValue={product.price}
              aria-label={`${t("products.price")}: ${product.name}`}
              onBlur={(event) => commit("price", event.currentTarget)}
              onKeyDown={onKey("price")}
              className={`${field} pl-11 tabular-nums`}
            />
          </div>

          <div>
            <StockStepper value={shownStock} onChange={changeStock} label={t("stock.for", { name: product.name })} />
            <div className="empty:hidden">
              <StockBadge stock={shownStock} soldOut={shownStock !== null && shownStock <= 0} />
            </div>
          </div>

          <button
            type="button"
            role="switch"
            aria-checked={available}
            aria-label={t("products.toggleStock", { name: product.name })}
            onClick={toggleAvailable}
            className={`flex min-h-12 items-center gap-2 rounded-md border px-3 font-medium ${
              available ? "border-payment/40 bg-payment-soft text-payment" : "border-credit/40 bg-credit-soft text-credit"
            }`}
          >
            <span aria-hidden="true" className={`flex h-6 w-10 shrink-0 items-center rounded-full p-0.5 ${available ? "bg-payment" : "bg-credit"}`}>
              <span className={`size-5 rounded-full bg-white transition-transform ${available ? "translate-x-4" : ""}`} />
            </span>
            {available ? t("products.inStock") : t("products.outOfStock")}
          </button>
        </div>
      </div>

      {/* Buttons stay together at the right end of the row */}
      <div className="relative flex flex-wrap items-center gap-2 pb-5 md:justify-end md:self-start md:pb-0">
        <button type="button" onClick={() => onMove(product, "up")} disabled={isFirst} aria-label={`${t("products.moveUp")}: ${product.name}`} title={t("products.moveUp")} className={iconButton}>
          <ChevronUp size={18} aria-hidden="true" />
        </button>
        <button type="button" onClick={() => onMove(product, "down")} disabled={isLast} aria-label={`${t("products.moveDown")}: ${product.name}`} title={t("products.moveDown")} className={iconButton}>
          <ChevronDown size={18} aria-hidden="true" />
        </button>
        <button type="button" onClick={() => onAskDelete(product)} aria-label={`${t("products.delete")}: ${product.name}`} title={t("products.delete")} className={`${iconButton} text-credit hover:border-credit hover:bg-credit-soft`}>
          <Trash2 size={18} aria-hidden="true" />
        </button>
        <button
          type="button"
          onClick={() => setShowNames((open) => !open)}
          aria-expanded={showNames}
          aria-label={`${t("products.namesOther")}: ${product.name}`}
          title={t("products.namesOther")}
          className={`${iconButton} text-sm font-bold`}
        >
          {"अ"}
        </button>
        {/* Small status next to the buttons, announced to screen readers */}
        <span className="absolute bottom-0 right-0 whitespace-nowrap text-sm md:bottom-auto md:top-full md:mt-1" role="status">
          {status === "saving" && <span className="text-muted">{t("common.saving")}</span>}
          {status === "saved" && (
            <span className="inline-flex items-center gap-1 text-payment">
              <Check size={14} aria-hidden="true" />
              {t("products.saved")}
            </span>
          )}
          {invalid && invalidKey && <span className="text-credit">{t(invalidKey)}</span>}
        </span>
      </div>

      {showNames && (
        <div className="grid gap-3 md:col-span-full md:grid-cols-2">
          <label className="block">
            <span className="mb-1 block text-sm font-medium">{t("products.nameHi")}</span>
            <input
              key={`hi-${product.id}-${product.name_hi ?? ""}`}
              defaultValue={product.name_hi ?? ""}
              maxLength={80}
              lang="hi"
              onBlur={(event) => commit("name_hi", event.currentTarget)}
              onKeyDown={onKey("name_hi")}
              className={field}
            />
          </label>
          <label className="block">
            <span className="mb-1 block text-sm font-medium">{t("products.nameMr")}</span>
            <input
              key={`mr-${product.id}-${product.name_mr ?? ""}`}
              defaultValue={product.name_mr ?? ""}
              maxLength={80}
              lang="mr"
              onBlur={(event) => commit("name_mr", event.currentTarget)}
              onKeyDown={onKey("name_mr")}
              className={field}
            />
          </label>
          <p className="text-sm text-muted md:col-span-2">{t("products.namesHelp")}</p>
        </div>
      )}
    </li>
  );
}
