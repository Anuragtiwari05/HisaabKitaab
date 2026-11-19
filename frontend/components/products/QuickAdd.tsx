"use client";

// products/QuickAdd.tsx
// Job of this file: "Quick add", a grid for adding 10 to 20 products in one go.
//   - 10 rows at first, 5 more per tap, 20 at most. Rows left empty are ignored.
//   - Each row: name, price, unit, category (an existing one or a new name) and optional stock.
//   - Enter moves to the next box. Lines pasted from a sheet (name, price, unit, stock) fill the rows.
//   - "Save all" saves the good rows one by one. Every row shows "Added" or its problem, and the
//     rows that failed stay on the screen to be fixed. A new category is made once and reused.
// On phones every row is a card, on computers the rows form a table.

import { Check, Plus } from "lucide-react";
import { useRef, useState, type ClipboardEvent, type KeyboardEvent } from "react";
import { addCategory, addProduct, ApiError } from "@/lib/api";
import { useI18n, type Key } from "@/lib/i18n";
import type { AdminCategory } from "@/lib/types";
import {
  COMMON_UNITS,
  field,
  invalidField,
  NEW_CATEGORY,
  parsePrice,
  parseStock,
  plainButton,
  primaryButton,
  QUICK_MAX_ROWS,
  QUICK_MORE_ROWS,
  QUICK_START_ROWS,
} from "./shared";

interface Row {
  key: number;
  name: string;
  price: string;
  unit: string;
  /** "" (not chosen), a category id as text, or NEW_CATEGORY (then newCategory holds the name). */
  category: string;
  newCategory: string;
  stock: string;
  state: "idle" | "added" | "error";
  error: Key | null;
}

let nextKey = 1;

function blankRow(category: string): Row {
  return { key: nextKey++, name: "", price: "", unit: "", category, newCategory: "", stock: "", state: "idle", error: null };
}

/** A row the owner did not touch is ignored. (The category alone does not count: it is pre-filled.) */
function isEmpty(row: Row): boolean {
  return !row.name.trim() && !row.price.trim() && !row.unit.trim() && !row.stock.trim() && !row.newCategory.trim();
}

/** Splits pasted text into lines of boxes: tab separated (from a sheet) or comma separated. */
function parsePaste(text: string): string[][] {
  return text
    .split(/\r?\n/)
    .filter((line) => line.trim() !== "")
    .map((line) => (line.includes("\t") ? line.split("\t") : line.split(",")).map((cell) => cell.trim()));
}

export default function QuickAdd({
  categories,
  onChanged,
  onClose,
}: {
  categories: AdminCategory[];
  /** Called after products were saved, so the page reloads its list. */
  onChanged: () => void;
  onClose: () => void;
}) {
  const { t } = useI18n();
  const [lastCategory, setLastCategory] = useState(categories.length > 0 ? String(categories[0].id) : NEW_CATEGORY);
  const [rows, setRows] = useState<Row[]>(() => Array.from({ length: QUICK_START_ROWS }, () => blankRow(categories.length > 0 ? String(categories[0].id) : NEW_CATEGORY)));
  const [busy, setBusy] = useState(false);
  const [summary, setSummary] = useState<{ added: number; failed: number } | null>(null);
  const [nothing, setNothing] = useState(false);
  // New categories made during this session, by lowercase name, so a second row reuses them
  const made = useRef(new Map<string, number>());
  const box = useRef<HTMLDivElement>(null);

  const change = (key: number, changes: Partial<Row>) =>
    setRows((current) => current.map((row) => (row.key === key ? { ...row, ...changes, state: row.state === "added" ? "added" : "idle", error: null } : row)));

  /** Enter moves to the next box of the grid. */
  const onEnter = (event: KeyboardEvent<HTMLElement>) => {
    if (event.key !== "Enter") return;
    event.preventDefault();
    const boxes = Array.from(box.current?.querySelectorAll<HTMLElement>("[data-qa]:not(:disabled)") ?? []);
    boxes[boxes.indexOf(event.currentTarget) + 1]?.focus();
  };

  /** Lines pasted into a name box fill this row and the ones below it. */
  const onPaste = (event: ClipboardEvent<HTMLInputElement>, index: number) => {
    const text = event.clipboardData.getData("text");
    if (!/[\n\t]/.test(text)) return; // a single word is pasted normally
    event.preventDefault();
    const lines = parsePaste(text);
    setRows((current) => {
      const next = [...current];
      while (next.length < Math.min(QUICK_MAX_ROWS, index + lines.length)) next.push(blankRow(lastCategory));
      lines.forEach((cells, offset) => {
        const target = next[index + offset];
        if (!target || target.state === "added") return;
        next[index + offset] = {
          ...target,
          name: cells[0] ?? "",
          price: (cells[1] ?? "").replace(/[^\d]/g, ""),
          unit: cells[2] ?? "",
          stock: (cells[3] ?? "").replace(/[^\d]/g, ""),
          state: "idle",
          error: null,
        };
      });
      return next;
    });
  };

  /** The id of the category a row wants, making a new one when needed (once per name). */
  const categoryIdFor = async (row: Row): Promise<number> => {
    if (row.category !== NEW_CATEGORY) return Number(row.category);
    const name = row.newCategory.trim();
    const lower = name.toLowerCase();
    const known = categories.find((one) => one.name.toLowerCase() === lower)?.id ?? made.current.get(lower);
    if (known !== undefined) return known;
    const created = await addCategory(name, "");
    made.current.set(lower, created.id);
    return created.id;
  };

  const saveAll = async () => {
    if (busy) return;
    const todo = rows.filter((row) => row.state !== "added" && !isEmpty(row));
    setSummary(null);
    setNothing(todo.length === 0);
    if (todo.length === 0) return;
    setBusy(true);
    let added = 0;
    let failed = 0;
    const result = new Map<number, Pick<Row, "state" | "error">>();
    const publish = () => setRows((current) => current.map((row) => (result.has(row.key) ? { ...row, ...result.get(row.key)! } : row)));

    for (const row of todo) {
      const price = parsePrice(row.price);
      const stock = parseStock(row.stock);
      let problem: Key | null = null;
      if (!row.name.trim()) problem = "products.nameRequired";
      else if (price === null) problem = "products.priceInvalid";
      else if (!row.unit.trim()) problem = "products.unitRequired";
      else if (row.category === "" || (row.category === NEW_CATEGORY && !row.newCategory.trim())) problem = "products.categoryRequired";
      else if (!stock.ok) problem = "products.stockInvalid";

      if (problem === null && price !== null && stock.ok) {
        try {
          const categoryId = await categoryIdFor(row);
          await addProduct({ category_id: categoryId, name: row.name.trim(), price, unit: row.unit.trim(), stock_quantity: stock.value });
          result.set(row.key, { state: "added", error: null });
          added += 1;
          publish();
          continue;
        } catch (error) {
          problem = error instanceof ApiError && error.code === "conflict" ? "products.categoryExists" : "quickadd.rowFailed";
        }
      }
      result.set(row.key, { state: "error", error: problem });
      failed += 1;
      publish();
    }
    setSummary({ added, failed });
    setBusy(false);
    if (added > 0) onChanged();
  };

  return (
    <section aria-labelledby="quick-add-title" className="mb-4 rounded-lg border border-line bg-surface shadow-card p-4">
      <h2 id="quick-add-title" className="text-base font-semibold">
        {t("quickadd.title")}
      </h2>
      <p className="mb-3 text-sm text-muted">{t("quickadd.help")}</p>

      <div ref={box}>
        {/* Column titles (computers only; on phones every box has its own label) */}
        <div aria-hidden="true" className="mb-1 hidden gap-2 px-3 text-sm font-medium text-muted md:grid md:grid-cols-[minmax(0,2fr)_90px_120px_minmax(0,1.4fr)_100px]">
          <span>{t("quickadd.name")}</span>
          <span>{t("products.price")}</span>
          <span>{t("products.unit")}</span>
          <span>{t("products.category")}</span>
          <span>{t("stock.label")}</span>
        </div>

        <ol className="space-y-2">
          {rows.map((row, index) => {
            const locked = row.state === "added" || busy;
            const id = `qa-${row.key}`;
            const bad = row.state === "error";
            const label = "mb-1 block text-sm font-medium md:sr-only";
            return (
              <li key={row.key} className={`rounded-md border p-3 md:grid md:grid-cols-[minmax(0,2fr)_90px_120px_minmax(0,1.4fr)_100px] md:items-start md:gap-2 md:py-2 ${row.state === "added" ? "border-payment/40 bg-payment-soft" : bad ? "border-credit/50" : "border-line"}`}>
                <p className="mb-2 flex items-center justify-between text-sm font-semibold text-muted md:hidden">
                  {t("quickadd.row", { number: index + 1 })}
                  {row.state === "added" && (
                    <span className="inline-flex items-center gap-1 text-payment">
                      <Check size={14} aria-hidden="true" />
                      {t("quickadd.added")}
                    </span>
                  )}
                </p>
                <div className="mb-2 md:mb-0">
                  <label htmlFor={`${id}-name`} className={label}>
                    {t("quickadd.name")} ({t("quickadd.row", { number: index + 1 })})
                  </label>
                  <input id={`${id}-name`} data-qa value={row.name} disabled={locked} maxLength={80} autoComplete="off" onChange={(e) => change(row.key, { name: e.target.value })} onKeyDown={onEnter} onPaste={(e) => onPaste(e, index)} aria-invalid={bad} className={`${field} ${bad ? invalidField : ""}`} />
                </div>
                <div className="mb-2 grid grid-cols-2 gap-2 md:contents">
                  <div>
                    <label htmlFor={`${id}-price`} className={label}>
                      {t("products.price")} ({index + 1})
                    </label>
                    <input id={`${id}-price`} data-qa type="number" inputMode="numeric" min={1} step={1} value={row.price} disabled={locked} onChange={(e) => change(row.key, { price: e.target.value })} onKeyDown={onEnter} className={`${field} tabular-nums`} />
                  </div>
                  <div>
                    <label htmlFor={`${id}-unit`} className={label}>
                      {t("products.unit")} ({index + 1})
                    </label>
                    <input id={`${id}-unit`} data-qa list="quick-units" value={row.unit} disabled={locked} maxLength={30} placeholder={t("products.unitHint")} onChange={(e) => change(row.key, { unit: e.target.value })} onKeyDown={onEnter} className={field} />
                  </div>
                </div>
                <div className="mb-2 md:mb-0">
                  <label htmlFor={`${id}-category`} className={label}>
                    {t("products.category")} ({index + 1})
                  </label>
                  <select
                    id={`${id}-category`}
                    data-qa
                    value={row.category}
                    disabled={locked}
                    onChange={(e) => {
                      change(row.key, { category: e.target.value });
                      setLastCategory(e.target.value);
                    }}
                    onKeyDown={onEnter}
                    className={field}
                  >
                    <option value="">{t("products.chooseCategory")}</option>
                    {categories.map((one) => (
                      <option key={one.id} value={one.id}>
                        {one.name}
                      </option>
                    ))}
                    <option value={NEW_CATEGORY}>{t("products.newCategory")}</option>
                  </select>
                  {row.category === NEW_CATEGORY && (
                    <input aria-label={`${t("products.newCategoryName")} (${index + 1})`} data-qa value={row.newCategory} disabled={locked} maxLength={40} placeholder={t("products.newCategoryName")} onChange={(e) => change(row.key, { newCategory: e.target.value })} onKeyDown={onEnter} className={`${field} mt-1`} />
                  )}
                </div>
                <div>
                  <label htmlFor={`${id}-stock`} className={label}>
                    {t("stock.optional")} ({index + 1})
                  </label>
                  <input id={`${id}-stock`} data-qa type="number" inputMode="numeric" min={0} step={1} value={row.stock} disabled={locked} placeholder={t("stock.placeholder")} onChange={(e) => change(row.key, { stock: e.target.value })} onKeyDown={onEnter} className={`${field} tabular-nums`} />
                </div>
                {(row.error || row.state === "added") && (
                  <p role={row.error ? "alert" : "status"} className={`mt-1 text-sm font-medium md:col-span-full ${row.error ? "text-credit" : "hidden text-payment md:block"}`}>
                    {row.error ? t(row.error) : t("quickadd.added")}
                  </p>
                )}
              </li>
            );
          })}
        </ol>
        <datalist id="quick-units">
          {COMMON_UNITS.map((one) => (
            <option key={one} value={one} />
          ))}
        </datalist>
      </div>

      <div className="mt-3 flex flex-wrap items-center gap-2">
        <button type="button" onClick={saveAll} disabled={busy} className={primaryButton}>
          {busy ? t("quickadd.saving") : t("quickadd.save")}
        </button>
        <button
          type="button"
          disabled={busy || rows.length >= QUICK_MAX_ROWS}
          onClick={() => setRows((current) => [...current, ...Array.from({ length: Math.min(QUICK_MORE_ROWS, QUICK_MAX_ROWS - current.length) }, () => blankRow(lastCategory))])}
          className={plainButton}
        >
          <Plus size={18} aria-hidden="true" />
          {t("quickadd.addRows")}
        </button>
        <button type="button" onClick={onClose} className={plainButton}>
          {t("quickadd.close")}
        </button>
      </div>
      {rows.length >= QUICK_MAX_ROWS && <p className="mt-2 text-sm text-muted">{t("quickadd.maxRows")}</p>}

      <div role="status" className="mt-2 font-medium">
        {nothing && <span className="text-warn">{t("quickadd.nothing")}</span>}
        {summary && (
          <span className={summary.failed > 0 ? "text-credit" : "text-payment"}>
            {summary.failed > 0 ? t("quickadd.summary", { added: summary.added, failed: summary.failed }) : t("quickadd.summaryOk", { added: summary.added })}
          </span>
        )}
      </div>
    </section>
  );
}
