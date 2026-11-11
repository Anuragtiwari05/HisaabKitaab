"use client";

// ProductsAdmin.tsx
// Job of this file: the shopkeeper's Products page (/admin/products/).
//   - All products grouped by category, with a search box (Hinglish works too).
//   - Change a product's name, unit or price right in its row: the change is
//     saved when you leave the box or press Enter.
//   - One tap to mark a product available or out of stock.
//   - Add products, delete products (asks first), move products up and down.
//   - Add, rename, reorder and delete categories (only empty ones can be deleted).
// The customer shop and the AI price lookup read the same products, so every
// change here shows up there at once.

import Link from "next/link";
import { useCallback, useMemo, useRef, useState, type FormEvent, type KeyboardEvent } from "react";
import {
  addCategory,
  addProduct,
  ApiError,
  deleteCategory,
  deleteProduct,
  errorKey,
  getAdminCatalogue,
  moveCategory,
  moveProduct,
  updateCategory,
  updateProduct,
} from "@/lib/api";
import { useI18n, type Key } from "@/lib/i18n";
import { productMatches } from "@/lib/shop-search";
import type { AdminCategory, AdminProduct, ShopCategory } from "@/lib/types";
import { useAsync } from "@/lib/useAsync";
import ConfirmDialog from "./ConfirmDialog";
import { ArrowDownIcon, ArrowUpIcon, CheckIcon, PencilIcon, PlusIcon, SearchIcon, StoreIcon, TrashIcon } from "./Icons";
import { EmptyState, ErrorBox, ListSkeleton, PageHeader, Panel } from "./ui";

const field = "min-h-11 w-full rounded-md border border-line-strong bg-surface px-3 hover:border-ink/40";
const iconButton =
  "flex size-11 shrink-0 items-center justify-center rounded-md border border-line-strong bg-surface hover:border-brand hover:bg-brand-soft disabled:cursor-not-allowed disabled:opacity-40 disabled:hover:border-line-strong disabled:hover:bg-surface";

/** What to show above the list after something worked or failed. */
interface Flash {
  kind: "error" | "ok";
  text: string;
}

// ======================================================================
// One product row
// ======================================================================
function ProductRow({
  product,
  isFirst,
  isLast,
  onChanged,
  onFail,
  onAskDelete,
}: {
  product: AdminProduct;
  isFirst: boolean;
  isLast: boolean;
  onChanged: () => void;
  onFail: (error: unknown) => void;
  onAskDelete: (product: AdminProduct) => void;
}) {
  const { t } = useI18n();
  const [status, setStatus] = useState<"idle" | "saving" | "saved" | "invalid">("idle");
  const [invalidKey, setInvalidKey] = useState<Key | null>(null);
  // The switch shows the new state at once, before the server answers
  const [pendingAvailable, setPendingAvailable] = useState<boolean | null>(null);
  const available = pendingAvailable ?? product.is_available;

  /** Saves one changed field. `reset` puts the old text back in the box when the value is not acceptable. */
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

  /** Called when a box loses focus or Enter is pressed: checks the text and saves it if it changed. */
  const commit = (which: "name" | "unit" | "price", input: HTMLInputElement) => {
    const text = input.value.trim();
    const restore = () => {
      input.value = which === "price" ? String(product.price) : product[which];
    };
    if (which === "price") {
      const price = Number(text);
      if (!Number.isInteger(price) || price < 1) {
        setInvalidKey("products.priceInvalid");
        setStatus("invalid");
        restore();
        return;
      }
      setStatus("idle");
      if (price !== product.price) void save({ price }, restore);
      return;
    }
    if (text === "") {
      setInvalidKey(which === "name" ? "products.nameRequired" : "products.unitRequired");
      setStatus("invalid");
      restore();
      return;
    }
    setStatus("idle");
    if (text !== product[which]) void save({ [which]: text }, restore);
  };

  const onEnter = (which: "name" | "unit" | "price") => (event: KeyboardEvent<HTMLInputElement>) => {
    if (event.key === "Enter") {
      event.preventDefault();
      commit(which, event.currentTarget);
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

  return (
    <li className="grid gap-2 border-b border-line px-3 py-3 last:border-b-0 md:grid-cols-[minmax(0,1fr)_110px_130px_150px_auto] md:items-center">
      {/* key={...} makes the box show the new saved value after a reload */}
      <input
        key={`name-${product.id}-${product.name}`}
        defaultValue={product.name}
        maxLength={80}
        aria-label={`${t("products.productName")}: ${product.name}`}
        onBlur={(event) => commit("name", event.currentTarget)}
        onKeyDown={onEnter("name")}
        className={`${field} font-semibold`}
      />
      <div className="grid grid-cols-2 gap-2 md:contents">
        <input
          key={`unit-${product.id}-${product.unit}`}
          defaultValue={product.unit}
          maxLength={30}
          aria-label={`${t("products.unit")}: ${product.name}`}
          onBlur={(event) => commit("unit", event.currentTarget)}
          onKeyDown={onEnter("unit")}
          className={field}
        />
        <div className="relative">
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
            onKeyDown={onEnter("price")}
            className={`${field} pl-11 tabular-nums`}
          />
        </div>
      </div>

      <button
        type="button"
        role="switch"
        aria-checked={available}
        aria-label={t("products.toggleStock", { name: product.name })}
        onClick={toggleAvailable}
        className={`flex min-h-11 items-center gap-2 rounded-md border px-3 font-medium ${
          available ? "border-payment/40 bg-payment-soft text-payment" : "border-credit/40 bg-credit-soft text-credit"
        }`}
      >
        <span aria-hidden="true" className={`flex h-6 w-10 shrink-0 items-center rounded-full p-0.5 ${available ? "bg-payment" : "bg-credit"}`}>
          <span className={`size-5 rounded-full bg-white transition-transform ${available ? "translate-x-4" : ""}`} />
        </span>
        {available ? t("products.inStock") : t("products.outOfStock")}
      </button>

      <div className="flex items-center gap-1.5">
        <button type="button" onClick={() => moveProduct(product.id, "up").then(onChanged, onFail)} disabled={isFirst} aria-label={`${t("products.moveUp")}: ${product.name}`} title={t("products.moveUp")} className={iconButton}>
          <ArrowUpIcon width={18} height={18} />
        </button>
        <button type="button" onClick={() => moveProduct(product.id, "down").then(onChanged, onFail)} disabled={isLast} aria-label={`${t("products.moveDown")}: ${product.name}`} title={t("products.moveDown")} className={iconButton}>
          <ArrowDownIcon width={18} height={18} />
        </button>
        <button type="button" onClick={() => onAskDelete(product)} aria-label={`${t("products.delete")}: ${product.name}`} title={t("products.delete")} className={`${iconButton} text-credit hover:border-credit hover:bg-credit-soft`}>
          <TrashIcon width={18} height={18} />
        </button>
        {/* Small status next to the buttons, announced to screen readers */}
        <span className="ml-1 min-w-16 text-sm" role="status">
          {status === "saving" && <span className="text-muted">{t("common.saving")}</span>}
          {status === "saved" && (
            <span className="inline-flex items-center gap-1 text-payment">
              <CheckIcon width={14} height={14} />
              {t("products.saved")}
            </span>
          )}
          {status === "invalid" && invalidKey && <span className="text-credit">{t(invalidKey)}</span>}
        </span>
      </div>
    </li>
  );
}

// ======================================================================
// The form that adds a product to one category
// ======================================================================
function AddProductForm({ category, onAdded, onFail }: { category: AdminCategory; onAdded: () => void; onFail: (error: unknown) => void }) {
  const { t } = useI18n();
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const nameRef = useRef<HTMLInputElement>(null);

  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const form = event.currentTarget;
    const data = new FormData(form);
    const name = String(data.get("name") ?? "").trim();
    const unit = String(data.get("unit") ?? "").trim();
    const price = Number(data.get("price"));
    if (!name || !unit || !Number.isInteger(price) || price < 1) {
      onFail(new ApiError("server", !name ? "name" : !unit ? "unit" : "price"));
      return;
    }
    setBusy(true);
    try {
      await addProduct({ category_id: category.id, name, unit, price });
      form.reset();
      onAdded();
      nameRef.current?.focus(); // ready for the next product
    } catch (error) {
      onFail(error);
    } finally {
      setBusy(false);
    }
  };

  if (!open) {
    return (
      <div className="border-t border-line px-3 py-2">
        <button
          type="button"
          onClick={() => setOpen(true)}
          className="inline-flex min-h-11 items-center gap-2 rounded-md px-3 font-semibold text-brand hover:bg-brand-soft"
        >
          <PlusIcon width={18} height={18} />
          {t("products.addProduct")}
        </button>
      </div>
    );
  }

  return (
    <form onSubmit={submit} className="grid gap-2 border-t border-line bg-subtle px-3 py-3 md:grid-cols-[minmax(0,1fr)_110px_130px_auto] md:items-end">
      <label className="block">
        <span className="mb-1 block text-sm font-medium">{t("products.productName")}</span>
        <input ref={nameRef} name="name" required autoFocus maxLength={80} className={field} />
      </label>
      <label className="block">
        <span className="mb-1 block text-sm font-medium">{t("products.unit")}</span>
        <input name="unit" required maxLength={30} placeholder={t("products.unitHint")} className={field} />
      </label>
      <label className="block">
        <span className="mb-1 block text-sm font-medium">{t("products.price")}</span>
        <input name="price" type="number" inputMode="numeric" min={1} step={1} required className={`${field} tabular-nums`} />
      </label>
      <div className="flex gap-2">
        <button type="submit" disabled={busy} className="min-h-11 flex-1 rounded-md bg-brand px-4 font-semibold text-white hover:bg-brand-dark disabled:opacity-60">
          {t("products.add")}
        </button>
        <button type="button" onClick={() => setOpen(false)} className="min-h-11 rounded-md border border-line-strong bg-surface px-4 font-medium hover:border-brand hover:bg-brand-soft">
          {t("products.cancel")}
        </button>
      </div>
    </form>
  );
}

// ======================================================================
// The page
// ======================================================================
export default function ProductsAdmin() {
  const { t } = useI18n();
  const { data, error, loading, reload } = useAsync(getAdminCatalogue);
  const [query, setQuery] = useState("");
  const [flash, setFlash] = useState<Flash | null>(null);
  const [addingCategory, setAddingCategory] = useState(false);
  const [editingId, setEditingId] = useState<number | null>(null);
  const [confirm, setConfirm] = useState<{ kind: "product"; product: AdminProduct } | { kind: "category"; category: AdminCategory } | null>(null);
  const [deleting, setDeleting] = useState(false);

  /** Shows an error above the list. `conflictKey` says what a 409 means in this situation. */
  const fail = useCallback(
    (problem: unknown, conflictKey: Key = "products.categoryExists") => {
      if (problem instanceof ApiError && problem.code === "conflict") setFlash({ kind: "error", text: t(conflictKey) });
      else if (problem instanceof ApiError && problem.code === "server" && ["name", "unit", "price"].includes(problem.detail ?? "")) {
        const keys: Record<string, Key> = { name: "products.nameRequired", unit: "products.unitRequired", price: "products.priceInvalid" };
        setFlash({ kind: "error", text: t(keys[problem.detail ?? "name"]) });
      } else setFlash({ kind: "error", text: t(errorKey(problem)) });
    },
    [t],
  );

  /** Reloads the list after a change. */
  const changed = useCallback(() => {
    setFlash(null);
    reload();
  }, [reload]);

  // Keep only the products that match the search (categories left empty are hidden while searching)
  const visible: AdminCategory[] = useMemo(() => {
    const all = data ?? [];
    if (!query.trim()) return all;
    return all
      .map((category) => ({ ...category, products: category.products.filter((p) => productMatches(p, category as ShopCategory, query)) }))
      .filter((category) => category.products.length > 0);
  }, [data, query]);

  const submitCategory = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const form = event.currentTarget;
    const values = new FormData(form);
    const name = String(values.get("name") ?? "").trim();
    if (!name) return fail(new ApiError("server", "name"));
    try {
      await addCategory(name, String(values.get("emoji") ?? "").trim());
      form.reset();
      setAddingCategory(false);
      changed();
    } catch (problem) {
      fail(problem);
    }
  };

  const renameCategory = async (event: FormEvent<HTMLFormElement>, category: AdminCategory) => {
    event.preventDefault();
    const values = new FormData(event.currentTarget);
    const name = String(values.get("name") ?? "").trim();
    if (!name) return fail(new ApiError("server", "name"));
    try {
      await updateCategory(category.id, { name, emoji: String(values.get("emoji") ?? "").trim() });
      setEditingId(null);
      changed();
    } catch (problem) {
      fail(problem);
    }
  };

  /** Delete button on a category: only an empty one can go. */
  const askDeleteCategory = (category: AdminCategory) => {
    if (category.products.length > 0) setFlash({ kind: "error", text: t("products.categoryHasProducts") });
    else setConfirm({ kind: "category", category });
  };

  const confirmDelete = async () => {
    if (!confirm) return;
    setDeleting(true);
    try {
      if (confirm.kind === "product") await deleteProduct(confirm.product.id);
      else await deleteCategory(confirm.category.id);
      setConfirm(null);
      changed();
    } catch (problem) {
      setConfirm(null);
      fail(problem, "products.categoryHasProducts");
    } finally {
      setDeleting(false);
    }
  };

  const closeConfirm = useCallback(() => setConfirm(null), []);
  const totalProducts = (data ?? []).reduce((sum, category) => sum + category.products.length, 0);

  return (
    <div className="mx-auto max-w-6xl px-4 py-5">
      <PageHeader
        title={t("products.title")}
        subtitle={data ? `${t("products.subtitle")} · ${t("products.count", { count: totalProducts })}` : t("products.subtitle")}
        action={
          <div className="flex flex-wrap gap-2">
            <Link href="/" className="inline-flex min-h-11 items-center gap-2 rounded-md border border-line-strong bg-surface px-4 font-medium hover:border-brand hover:bg-brand-soft">
              <StoreIcon width={18} height={18} />
              {t("products.viewShop")}
            </Link>
            <button
              type="button"
              onClick={() => setAddingCategory((open) => !open)}
              className="inline-flex min-h-11 items-center gap-2 rounded-md bg-brand px-4 font-semibold text-white hover:bg-brand-dark"
            >
              <PlusIcon width={18} height={18} />
              {t("products.addCategory")}
            </button>
          </div>
        }
      />

      {flash && (
        <div
          role={flash.kind === "error" ? "alert" : "status"}
          className={`mb-4 rounded-md border px-4 py-3 font-medium ${
            flash.kind === "error" ? "border-credit/40 bg-credit-soft text-credit" : "border-payment/40 bg-payment-soft text-payment"
          }`}
        >
          {flash.text}
        </div>
      )}

      {addingCategory && (
        <form onSubmit={submitCategory} className="mb-4 grid gap-2 rounded-md border border-line bg-surface p-3 sm:grid-cols-[100px_minmax(0,1fr)_auto] sm:items-end">
          <label className="block">
            <span className="mb-1 block text-sm font-medium">{t("products.categoryIcon")}</span>
            <input name="emoji" maxLength={8} placeholder="🥕" className={field} />
          </label>
          <label className="block">
            <span className="mb-1 block text-sm font-medium">{t("products.categoryName")}</span>
            <input name="name" required autoFocus maxLength={40} className={field} />
          </label>
          <div className="flex gap-2">
            <button type="submit" className="min-h-11 flex-1 rounded-md bg-brand px-4 font-semibold text-white hover:bg-brand-dark">
              {t("products.add")}
            </button>
            <button type="button" onClick={() => setAddingCategory(false)} className="min-h-11 rounded-md border border-line-strong bg-surface px-4 font-medium hover:border-brand hover:bg-brand-soft">
              {t("products.cancel")}
            </button>
          </div>
        </form>
      )}

      <div className="relative mb-4 max-w-md">
        <label htmlFor="product-search" className="sr-only">
          {t("products.searchLabel")}
        </label>
        <SearchIcon width={20} height={20} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-muted" />
        <input
          id="product-search"
          type="search"
          value={query}
          onChange={(event) => setQuery(event.target.value)}
          placeholder={t("products.searchPlaceholder")}
          autoComplete="off"
          className="min-h-11 w-full rounded-md border border-line-strong bg-surface pl-10 pr-3 hover:border-ink/40"
        />
      </div>

      <p className="mb-4 text-muted">{t("products.order")}</p>

      {loading && !data && <ListSkeleton />}
      {error !== undefined && <ErrorBox error={error} onRetry={reload} />}

      {data && data.length === 0 && (
        <Panel>
          <EmptyState title={t("products.emptyTitle")} text={t("products.emptyText")} />
        </Panel>
      )}
      {data && data.length > 0 && visible.length === 0 && (
        <Panel>
          <EmptyState title={t("products.noMatchTitle")} text={t("products.noMatchText")} />
        </Panel>
      )}

      <div className="space-y-5">
        {visible.map((category) => {
          // Moving a category is only allowed when the full list is shown
          const position = (data ?? []).findIndex((c) => c.id === category.id);
          const searching = query.trim() !== "";
          return (
            <section key={category.id} aria-labelledby={`category-${category.id}`} className="overflow-hidden rounded-md border border-line bg-surface">
              {editingId === category.id ? (
                <form onSubmit={(event) => renameCategory(event, category)} className="grid gap-2 border-b border-line bg-subtle p-3 sm:grid-cols-[100px_minmax(0,1fr)_auto] sm:items-end">
                  <label className="block">
                    <span className="mb-1 block text-sm font-medium">{t("products.categoryIcon")}</span>
                    <input name="emoji" defaultValue={category.emoji} maxLength={8} className={field} />
                  </label>
                  <label className="block">
                    <span className="mb-1 block text-sm font-medium">{t("products.categoryName")}</span>
                    <input name="name" required autoFocus defaultValue={category.name} maxLength={40} className={field} />
                  </label>
                  <div className="flex gap-2">
                    <button type="submit" className="min-h-11 flex-1 rounded-md bg-brand px-4 font-semibold text-white hover:bg-brand-dark">
                      {t("products.save")}
                    </button>
                    <button type="button" onClick={() => setEditingId(null)} className="min-h-11 rounded-md border border-line-strong bg-surface px-4 font-medium hover:border-brand hover:bg-brand-soft">
                      {t("products.cancel")}
                    </button>
                  </div>
                </form>
              ) : (
                <header className="flex flex-wrap items-center justify-between gap-2 border-b border-line bg-subtle px-3 py-2">
                  <h2 id={`category-${category.id}`} className="flex items-center gap-2 text-lg font-semibold">
                    <span aria-hidden="true" className="text-2xl">
                      {category.emoji}
                    </span>
                    {category.name}
                    <span className="text-base font-normal text-muted">({category.products.length})</span>
                  </h2>
                  <div className="flex items-center gap-1.5">
                    <button type="button" onClick={() => setEditingId(category.id)} aria-label={`${t("products.rename")}: ${category.name}`} title={t("products.rename")} className={iconButton}>
                      <PencilIcon width={18} height={18} />
                    </button>
                    <button
                      type="button"
                      onClick={() => moveCategory(category.id, "up").then(changed, fail)}
                      disabled={searching || position <= 0}
                      aria-label={`${t("products.moveUp")}: ${category.name}`}
                      title={t("products.moveUp")}
                      className={iconButton}
                    >
                      <ArrowUpIcon width={18} height={18} />
                    </button>
                    <button
                      type="button"
                      onClick={() => moveCategory(category.id, "down").then(changed, fail)}
                      disabled={searching || position === (data ?? []).length - 1}
                      aria-label={`${t("products.moveDown")}: ${category.name}`}
                      title={t("products.moveDown")}
                      className={iconButton}
                    >
                      <ArrowDownIcon width={18} height={18} />
                    </button>
                    <button
                      type="button"
                      onClick={() => askDeleteCategory(category)}
                      aria-label={`${t("products.delete")}: ${category.name}`}
                      title={t("products.delete")}
                      className={`${iconButton} text-credit hover:border-credit hover:bg-credit-soft`}
                    >
                      <TrashIcon width={18} height={18} />
                    </button>
                  </div>
                </header>
              )}

              {category.products.length === 0 ? (
                <p className="px-3 py-4 text-muted">{t("products.emptyCategory")}</p>
              ) : (
                <ul>
                  {category.products.map((product, index) => (
                    <ProductRow
                      key={product.id}
                      product={product}
                      isFirst={searching || index === 0}
                      isLast={searching || index === category.products.length - 1}
                      onChanged={changed}
                      onFail={fail}
                      onAskDelete={(p) => setConfirm({ kind: "product", product: p })}
                    />
                  ))}
                </ul>
              )}

              <AddProductForm category={category} onAdded={changed} onFail={fail} />
            </section>
          );
        })}
      </div>

      {confirm && (
        <ConfirmDialog
          title={
            confirm.kind === "product"
              ? t("products.confirmDeleteProduct", { name: confirm.product.name })
              : t("products.confirmDeleteCategory", { name: confirm.category.name })
          }
          text={confirm.kind === "product" ? t("products.confirmDeleteProductText") : t("products.confirmDeleteCategoryText")}
          confirmLabel={t("products.confirmYes")}
          cancelLabel={t("products.confirmNo")}
          busy={deleting}
          onConfirm={confirmDelete}
          onCancel={closeConfirm}
        />
      )}
    </div>
  );
}
