"use client";

// products/AddProductForm.tsx
// Job of this file: the "Add a product" form. The owner picks a category (or makes a new one on
// the spot), types the name, price, unit and, if wanted, the stock. After saving, the page offers
// the picture step. A wrong box shows its message under it and the form keeps everything typed.

import { Plus } from "lucide-react";
import { useRef, useState, type FormEvent } from "react";
import { addCategory, addProduct, ApiError, errorKey } from "@/lib/api";
import { useI18n, type Key } from "@/lib/i18n";
import type { AdminCategory, AdminProduct } from "@/lib/types";
import { COMMON_UNITS, field, FieldError, invalidField, NEW_CATEGORY, OTHER_UNIT, parsePrice, parseStock, plainButton, primaryButton } from "./shared";

type Box = "category" | "newCategory" | "name" | "price" | "unit" | "stock";

export default function AddProductForm({
  categories,
  presetCategoryId,
  onAdded,
  onChanged,
  onClose,
}: {
  categories: AdminCategory[];
  /** The category to start with (from "Add product here"), or null. */
  presetCategoryId: number | null;
  /** Called with the new product, so the page can offer the picture step. */
  onAdded: (product: AdminProduct) => void;
  /** Called after something was created, so the page reloads its list. */
  onChanged: () => void;
  onClose: () => void;
}) {
  const { t } = useI18n();
  const [category, setCategory] = useState(presetCategoryId !== null ? String(presetCategoryId) : (categories.length === 0 ? NEW_CATEGORY : ""));
  const [newCategory, setNewCategory] = useState("");
  const [name, setName] = useState("");
  const [price, setPrice] = useState("");
  const [unitChoice, setUnitChoice] = useState(COMMON_UNITS[0]);
  const [unitOther, setUnitOther] = useState("");
  const [stock, setStock] = useState("");
  const [problems, setProblems] = useState<Partial<Record<Box, Key>>>({});
  const [formError, setFormError] = useState<Key | null>(null);
  const [busy, setBusy] = useState(false);
  const nameRef = useRef<HTMLInputElement>(null);

  const unit = unitChoice === OTHER_UNIT ? unitOther.trim() : unitChoice;

  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (busy) return;
    const found: Partial<Record<Box, Key>> = {};
    if (category === "") found.category = "products.categoryRequired";
    if (category === NEW_CATEGORY && newCategory.trim() === "") found.newCategory = "products.categoryRequired";
    if (name.trim() === "") found.name = "products.nameRequired";
    const parsedPrice = parsePrice(price);
    if (parsedPrice === null) found.price = "products.priceInvalid";
    if (unit === "") found.unit = "products.unitRequired";
    const parsedStock = parseStock(stock);
    if (!parsedStock.ok) found.stock = "products.stockInvalid";
    setProblems(found);
    setFormError(null);
    if (Object.keys(found).length > 0 || parsedPrice === null || !parsedStock.ok) return;

    setBusy(true);
    let categoryId = Number(category);
    try {
      if (category === NEW_CATEGORY) {
        try {
          categoryId = (await addCategory(newCategory.trim(), "")).id;
        } catch (problem) {
          if (problem instanceof ApiError && problem.code === "conflict") {
            setProblems({ newCategory: "products.categoryExists" });
            return;
          }
          throw problem;
        }
        // The category exists now: a retry must use it and not create it again
        setCategory(String(categoryId));
        setNewCategory("");
        onChanged();
      }
      const created = await addProduct({ category_id: categoryId, name: name.trim(), price: parsedPrice, unit, stock_quantity: parsedStock.value });
      setName("");
      setPrice("");
      setStock("");
      onAdded(created);
      nameRef.current?.focus(); // ready for the next product
    } catch (problem) {
      setFormError(errorKey(problem));
    } finally {
      setBusy(false);
    }
  };

  const describe = (box: Box) => (problems[box] ? `add-${box}-error` : undefined);

  return (
    <form onSubmit={submit} noValidate aria-labelledby="add-product-title" className="mb-4 rounded-md border border-line bg-surface p-4">
      <h2 id="add-product-title" className="mb-3 text-base font-semibold">
        {t("products.addFormTitle")}
      </h2>
      <div className="grid gap-3 md:grid-cols-2">
        <div>
          <label htmlFor="add-category" className="mb-1 block text-sm font-medium">
            {t("products.category")}
          </label>
          <select
            id="add-category"
            value={category}
            onChange={(event) => setCategory(event.target.value)}
            aria-invalid={Boolean(problems.category)}
            aria-describedby={describe("category")}
            className={`${field} ${problems.category ? invalidField : ""}`}
          >
            <option value="">{t("products.chooseCategory")}</option>
            {categories.map((one) => (
              <option key={one.id} value={one.id}>
                {one.name}
              </option>
            ))}
            <option value={NEW_CATEGORY}>{t("products.newCategory")}</option>
          </select>
          <FieldError id="add-category-error" messageKey={problems.category} />
        </div>

        {category === NEW_CATEGORY && (
          <div>
            <label htmlFor="add-new-category" className="mb-1 block text-sm font-medium">
              {t("products.newCategoryName")}
            </label>
            <input
              id="add-new-category"
              value={newCategory}
              onChange={(event) => setNewCategory(event.target.value)}
              maxLength={40}
              aria-invalid={Boolean(problems.newCategory)}
              aria-describedby={describe("newCategory")}
              className={`${field} ${problems.newCategory ? invalidField : ""}`}
            />
            <FieldError id="add-newCategory-error" messageKey={problems.newCategory} />
          </div>
        )}

        <div className={category === NEW_CATEGORY ? "md:col-span-2" : ""}>
          <label htmlFor="add-name" className="mb-1 block text-sm font-medium">
            {t("products.productName")}
          </label>
          <input
            id="add-name"
            ref={nameRef}
            value={name}
            onChange={(event) => setName(event.target.value)}
            maxLength={80}
            autoComplete="off"
            aria-invalid={Boolean(problems.name)}
            aria-describedby={describe("name")}
            className={`${field} ${problems.name ? invalidField : ""}`}
          />
          <FieldError id="add-name-error" messageKey={problems.name} />
        </div>

        <div>
          <label htmlFor="add-price" className="mb-1 block text-sm font-medium">
            {t("products.price")}
          </label>
          <input
            id="add-price"
            type="number"
            inputMode="numeric"
            min={1}
            step={1}
            value={price}
            onChange={(event) => setPrice(event.target.value)}
            aria-invalid={Boolean(problems.price)}
            aria-describedby={describe("price")}
            className={`${field} tabular-nums ${problems.price ? invalidField : ""}`}
          />
          <FieldError id="add-price-error" messageKey={problems.price} />
        </div>

        <div>
          <label htmlFor="add-unit" className="mb-1 block text-sm font-medium">
            {t("products.unit")}
          </label>
          <select id="add-unit" value={unitChoice} onChange={(event) => setUnitChoice(event.target.value)} className={field}>
            {COMMON_UNITS.map((one) => (
              <option key={one} value={one}>
                {one}
              </option>
            ))}
            <option value={OTHER_UNIT}>{t("products.unitOther")}</option>
          </select>
          {unitChoice === OTHER_UNIT && (
            <div className="mt-2">
              <label htmlFor="add-unit-other" className="mb-1 block text-sm font-medium">
                {t("products.unitOtherLabel")}
              </label>
              <input
                id="add-unit-other"
                value={unitOther}
                onChange={(event) => setUnitOther(event.target.value)}
                maxLength={30}
                placeholder={t("products.unitHint")}
                aria-invalid={Boolean(problems.unit)}
                aria-describedby={describe("unit")}
                className={`${field} ${problems.unit ? invalidField : ""}`}
              />
              <FieldError id="add-unit-error" messageKey={problems.unit} />
            </div>
          )}
        </div>

        <div>
          <label htmlFor="add-stock" className="mb-1 block text-sm font-medium">
            {t("stock.optional")}
          </label>
          <input
            id="add-stock"
            type="number"
            inputMode="numeric"
            min={0}
            step={1}
            value={stock}
            onChange={(event) => setStock(event.target.value)}
            aria-invalid={Boolean(problems.stock)}
            aria-describedby={problems.stock ? "add-stock-error" : "add-stock-hint"}
            className={`${field} tabular-nums ${problems.stock ? invalidField : ""}`}
          />
          <p id="add-stock-hint" className="mt-1 text-sm text-muted">
            {t("stock.hint")}
          </p>
          <FieldError id="add-stock-error" messageKey={problems.stock} />
        </div>
      </div>

      {formError && (
        <p role="alert" className="mt-3 rounded-md border border-credit/40 bg-credit-soft px-3 py-2 text-credit">
          {t(formError)}
        </p>
      )}

      <div className="mt-4 flex flex-wrap gap-2">
        <button type="submit" disabled={busy} className={primaryButton}>
          <Plus size={18} aria-hidden="true" />
          {busy ? t("common.saving") : t("products.add")}
        </button>
        <button type="button" onClick={onClose} className={plainButton}>
          {t("common.close")}
        </button>
      </div>
    </form>
  );
}
