"use client";

// setup/ProductStep.tsx
// Job of this file: step 2 of the setup guide. The owner picks a category, types the name, price and
// unit, can add a photo, and sets the stock with a big [-] number [+] stepper (50 chips, for example).
// "Save product" saves it and empties the form, so the next product can be typed straight away, and
// the product joins the list "Added so far".
//
// The photo is optional, and it needs the product to exist first, so it is done right after saving:
//   Upload photo       the chosen file is uploaded in the background
//   Generate with AI   the server draws a picture in the background (can take up to a minute)
//   Find free photo    opens the photo box of the product (free Pexels photos)
// The last two are small links next to the upload button. Everything uses the same endpoints as the
// Products page (POST /api/admin/products, POST /api/admin/products/{id}/image and /ai).

import { Plus, Upload, X } from "lucide-react";
import { useRef, useState, type ChangeEvent, type FormEvent } from "react";
import { addProduct, errorKey, generateAiPhoto, getAdminCatalogue, uploadPhoto } from "@/lib/api";
import { useI18n, type Key } from "@/lib/i18n";
import type { AdminProduct } from "@/lib/types";
import PhotoDialog from "../PhotoDialog";
import ProductImage from "../shop/ProductImage";
import { COMMON_UNITS, field, FieldError, invalidField, OTHER_UNIT, parsePrice, plainButton, primaryButton } from "../products/shared";
import StockStepper from "../products/StockStepper";
import type { SetupCategory } from "./CategoryStep";

const MAX_BYTES = 5 * 1024 * 1024;
const ALLOWED = ["image/jpeg", "image/png", "image/webp"];

type Box = "category" | "name" | "price" | "unit" | "photo";
type PhotoWish = "none" | "free" | "ai";

export default function ProductStep({
  categories,
  added,
  onAdded,
  onChanged,
  onNext,
  onBack,
}: {
  categories: SetupCategory[];
  /** The products saved in this guide so far (newest last). */
  added: AdminProduct[];
  onAdded: (product: AdminProduct) => void;
  /** A product of the list changed (for example it got its photo). */
  onChanged: (id: number, changes: Partial<AdminProduct>) => void;
  onNext: () => void;
  onBack: () => void;
}) {
  const { t } = useI18n();
  const [category, setCategory] = useState(String(categories[0]?.id ?? ""));
  const [name, setName] = useState("");
  const [price, setPrice] = useState("");
  const [unitChoice, setUnitChoice] = useState(COMMON_UNITS[0]);
  const [unitOther, setUnitOther] = useState("");
  const [stock, setStock] = useState<number | null>(null);
  const [file, setFile] = useState<File | null>(null);
  const [wish, setWish] = useState<PhotoWish>("none");
  const [problems, setProblems] = useState<Partial<Record<Box, Key>>>({});
  const [formError, setFormError] = useState<Key | null>(null);
  const [note, setNote] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  // Products whose photo is being made or uploaded right now
  const [photoBusy, setPhotoBusy] = useState<Record<number, boolean>>({});
  const [dialogFor, setDialogFor] = useState<AdminProduct | null>(null);
  const nameRef = useRef<HTMLInputElement>(null);
  const fileRef = useRef<HTMLInputElement>(null);

  const unit = unitChoice === OTHER_UNIT ? unitOther.trim() : unitChoice;

  const pickFile = (event: ChangeEvent<HTMLInputElement>) => {
    const chosen = event.target.files?.[0];
    event.target.value = ""; // so the same file can be chosen again
    if (!chosen) return;
    if (!ALLOWED.includes(chosen.type)) return setProblems((p) => ({ ...p, photo: "photo.errBadType" }));
    if (chosen.size > MAX_BYTES) return setProblems((p) => ({ ...p, photo: "photo.errTooLarge" }));
    setProblems((p) => ({ ...p, photo: undefined }));
    setFile(chosen);
    setWish("none");
  };

  /** "Find free photo" and "Generate with AI" are choices: tap again to undo. */
  const chooseWish = (next: Exclude<PhotoWish, "none">) => {
    setWish((current) => (current === next ? "none" : next));
    setFile(null);
    setProblems((p) => ({ ...p, photo: undefined }));
  };

  /** Loads the product again (after the photo box closed) to pick up its new photo. */
  const refreshPhoto = async (id: number) => {
    try {
      const fresh = (await getAdminCatalogue()).flatMap((one) => one.products).find((one) => one.id === id);
      if (fresh) onChanged(id, fresh);
    } catch {
      // The list simply keeps the old picture
    }
  };

  /** Runs one photo job for a saved product without making the owner wait. */
  const photoJob = async (product: AdminProduct, job: () => Promise<{ image_id: number }>) => {
    setPhotoBusy((current) => ({ ...current, [product.id]: true }));
    try {
      const result = await job();
      onChanged(product.id, { image_id: result.image_id });
    } catch {
      setNote(t("setup.prod.photoFailed", { name: product.name }));
    } finally {
      setPhotoBusy((current) => ({ ...current, [product.id]: false }));
    }
  };

  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (busy) return;
    const found: Partial<Record<Box, Key>> = {};
    if (category === "") found.category = "products.categoryRequired";
    if (name.trim() === "") found.name = "products.nameRequired";
    const parsedPrice = parsePrice(price);
    if (parsedPrice === null) found.price = "products.priceInvalid";
    if (unit === "") found.unit = "products.unitRequired";
    setProblems(found);
    setFormError(null);
    setNote(null);
    if (Object.keys(found).length > 0 || parsedPrice === null) return;

    setBusy(true);
    try {
      const created = await addProduct({ category_id: Number(category), name: name.trim(), price: parsedPrice, unit, stock_quantity: stock });
      onAdded(created);
      // The form is empty again for the next product (the category and the unit stay)
      const chosenFile = file;
      const chosenWish = wish;
      setName("");
      setPrice("");
      setStock(null);
      setFile(null);
      setWish("none");
      nameRef.current?.focus();
      if (chosenFile) void photoJob(created, () => uploadPhoto("product", created.id, chosenFile));
      else if (chosenWish === "ai") void photoJob(created, () => generateAiPhoto("product", created.id));
      else if (chosenWish === "free") setDialogFor(created);
    } catch (problem) {
      setFormError(errorKey(problem));
    } finally {
      setBusy(false);
    }
  };

  const describe = (box: Box) => (problems[box] ? `setup-${box}-error` : undefined);
  const smallLink = (active: boolean) => `inline-flex min-h-9 items-center text-sm font-semibold underline ${active ? "text-ink" : "text-action"}`;

  if (categories.length === 0) {
    return (
      <div>
        <h2 className="text-xl font-bold">{t("setup.prod.title")}</h2>
        <p className="mt-2 text-muted">{t("setup.prod.noCategory")}</p>
        <button type="button" onClick={onBack} className={`${primaryButton} mt-4 min-h-12 w-full text-lg`}>
          {t("setup.back")}
        </button>
      </div>
    );
  }

  return (
    <div>
      <h2 className="text-xl font-bold">{t("setup.prod.title")}</h2>

      <form onSubmit={submit} noValidate className="mt-4 space-y-4">
        <div>
          <label htmlFor="setup-category-pick" className="mb-1 block font-medium">
            {t("products.category")}
          </label>
          <select
            id="setup-category-pick"
            value={category}
            onChange={(event) => setCategory(event.target.value)}
            aria-invalid={Boolean(problems.category)}
            className={`${field} min-h-12`}
          >
            {categories.map((one) => (
              <option key={one.id} value={one.id}>
                {one.name}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label htmlFor="setup-name" className="mb-1 block font-medium">
            {t("products.productName")}
          </label>
          <input
            id="setup-name"
            ref={nameRef}
            value={name}
            onChange={(event) => setName(event.target.value)}
            maxLength={80}
            autoComplete="off"
            aria-invalid={Boolean(problems.name)}
            aria-describedby={describe("name")}
            className={`${field} min-h-12 ${problems.name ? invalidField : ""}`}
          />
          <FieldError id="setup-name-error" messageKey={problems.name} />
        </div>

        <div className="grid grid-cols-2 gap-3">
          <div>
            <label htmlFor="setup-price" className="mb-1 block font-medium">
              {t("products.price")}
            </label>
            <input
              id="setup-price"
              type="number"
              inputMode="numeric"
              min={1}
              step={1}
              value={price}
              onChange={(event) => setPrice(event.target.value)}
              aria-invalid={Boolean(problems.price)}
              aria-describedby={describe("price")}
              className={`${field} min-h-12 tabular-nums ${problems.price ? invalidField : ""}`}
            />
            <FieldError id="setup-price-error" messageKey={problems.price} />
          </div>
          <div>
            <label htmlFor="setup-unit" className="mb-1 block font-medium">
              {t("products.unit")}
            </label>
            <select id="setup-unit" value={unitChoice} onChange={(event) => setUnitChoice(event.target.value)} className={`${field} min-h-12`}>
              {COMMON_UNITS.map((one) => (
                <option key={one} value={one}>
                  {one}
                </option>
              ))}
              <option value={OTHER_UNIT}>{t("products.unitOther")}</option>
            </select>
          </div>
        </div>
        {unitChoice === OTHER_UNIT && (
          <div>
            <label htmlFor="setup-unit-other" className="mb-1 block font-medium">
              {t("products.unitOtherLabel")}
            </label>
            <input
              id="setup-unit-other"
              value={unitOther}
              onChange={(event) => setUnitOther(event.target.value)}
              maxLength={30}
              placeholder={t("products.unitHint")}
              aria-invalid={Boolean(problems.unit)}
              aria-describedby={describe("unit")}
              className={`${field} min-h-12 ${problems.unit ? invalidField : ""}`}
            />
            <FieldError id="setup-unit-error" messageKey={problems.unit} />
          </div>
        )}

        <div>
          <p className="mb-1 font-medium">{t("setup.prod.photo")}</p>
          <input ref={fileRef} type="file" accept="image/jpeg,image/png,image/webp" onChange={pickFile} className="sr-only" tabIndex={-1} aria-hidden="true" />
          <div className="flex flex-wrap items-center gap-x-4 gap-y-1">
            <button type="button" onClick={() => fileRef.current?.click()} className={plainButton}>
              <Upload size={18} aria-hidden="true" />
              {t("photo.upload")}
            </button>
            <button type="button" onClick={() => chooseWish("free")} aria-pressed={wish === "free"} className={smallLink(wish === "free")}>
              {t("photo.find")}
            </button>
            <button type="button" onClick={() => chooseWish("ai")} aria-pressed={wish === "ai"} className={smallLink(wish === "ai")}>
              {t("photo.ai")}
            </button>
          </div>
          {file && (
            <p className="mt-1 flex items-center gap-1 text-sm text-muted">
              <span className="min-w-0 truncate">{file.name}</span>
              <button type="button" onClick={() => setFile(null)} aria-label={t("photo.remove")} className="flex size-8 shrink-0 items-center justify-center rounded-md hover:bg-subtle">
                <X size={16} aria-hidden="true" />
              </button>
            </p>
          )}
          {!file && wish !== "none" && <p className="mt-1 text-sm text-muted">{t("setup.prod.photoLater")}</p>}
          <FieldError id="setup-photo-error" messageKey={problems.photo} />
        </div>

        <div>
          <p className="mb-1 font-medium">{t("stock.label")}</p>
          <StockStepper big value={stock} onChange={setStock} label={t("stock.label")} />
        </div>

        {formError && (
          <p role="alert" className="rounded-md border border-credit/40 bg-credit-soft px-3 py-2 text-credit">
            {t(formError)}
          </p>
        )}

        <button type="submit" disabled={busy} className={`${primaryButton} min-h-12 w-full text-lg`}>
          <Plus size={20} aria-hidden="true" />
          {busy ? t("common.saving") : t("setup.prod.save")}
        </button>
      </form>

      {note && (
        <p role="status" className="mt-3 rounded-md border border-warn/40 bg-warn-soft px-3 py-2 text-warn">
          {note}
        </p>
      )}

      {added.length > 0 && (
        <section aria-labelledby="setup-added" className="mt-6">
          <h3 id="setup-added" className="mb-2 text-sm font-semibold uppercase tracking-wide text-muted">
            {t("setup.prod.listTitle", { count: added.length })}
          </h3>
          <ul className="divide-y divide-line rounded-lg border border-line bg-surface shadow-card">
            {added.map((product) => (
              <li key={product.id} className="flex items-center gap-3 px-3 py-2">
                <ProductImage imageId={product.image_id} src={product.static_image_url} name={product.name} className="size-12 shrink-0 rounded-md" letterSize="text-xl" />
                <div className="min-w-0 flex-1">
                  <p className="truncate font-semibold">{product.name}</p>
                  <p className="truncate text-sm text-muted">
                    Rs. {product.price} · {product.unit}
                  </p>
                </div>
                <p className="shrink-0 text-sm text-muted" role={photoBusy[product.id] ? "status" : undefined}>
                  {photoBusy[product.id]
                    ? t("common.loading")
                    : product.stock_quantity === null
                      ? t("stock.notCounted")
                      : t("stock.count", { count: product.stock_quantity })}
                </p>
              </li>
            ))}
          </ul>
        </section>
      )}

      <div className="mt-6 flex items-center justify-between gap-3">
        <button type="button" onClick={onBack} className="inline-flex min-h-11 items-center font-medium text-muted hover:text-ink hover:underline">
          {t("setup.back")}
        </button>
        <button type="button" onClick={onNext} className={`${plainButton} min-h-12 px-8 text-lg`}>
          {t("setup.next")}
        </button>
      </div>

      {dialogFor && (
        <PhotoDialog
          key={dialogFor.id}
          kind="product"
          id={dialogFor.id}
          name={dialogFor.name}
          photo={dialogFor}
          onClose={() => setDialogFor(null)}
          onChanged={() => void refreshPhoto(dialogFor.id)}
        />
      )}
    </div>
  );
}
