"use client";

// ProductsAdmin.tsx
// Job of this file: the owner's Products page (/admin/products/). It holds the page state and
// puts the parts together (the parts live in components/products/):
//   - Checklist and the empty state for a shop that is not set up yet.
//   - Add product, Quick add (many at once), then the picture step for a new product.
//   - The list: search (Hinglish works), a category filter and status chips
//     (All, In stock, Out of stock, Low stock). Every row is edited in place, including the stock.
//   - Manage categories: add, rename, reorder, picture, delete (only when empty).
// The customer shop and the AI price lookup read the same products, so every change shows up
// there at once. Everything here works only on the logged in owner's own shop (the server
// takes the shop from the login cookie).

import { Plus, Rows3, Search, Store } from "lucide-react";
import Link from "next/link";
import { useCallback, useEffect, useMemo, useState } from "react";
import { ApiError, deleteCategory, deleteProduct, errorKey, getAdminCatalogue, getLoginStatus, moveProduct } from "@/lib/api";
import { useI18n, type Key } from "@/lib/i18n";
import { productMatches } from "@/lib/shop-search";
import type { AdminCategory, AdminProduct, ShopCategory } from "@/lib/types";
import { useAsync } from "@/lib/useAsync";
import ConfirmDialog from "./ConfirmDialog";
import PhotoDialog from "./PhotoDialog";
import AddProductForm from "./products/AddProductForm";
import CategoryPanel from "./products/CategoryPanel";
import Checklist from "./products/Checklist";
import PhotoOffer from "./products/PhotoOffer";
import ProductRow from "./products/ProductRow";
import QuickAdd from "./products/QuickAdd";
import { field, type Flash, LOW_STOCK_LIMIT, plainButton, primaryButton } from "./products/shared";
import { EmptyState, ErrorBox, ListSkeleton, PageHeader, Panel } from "./ui";

type StatusFilter = "all" | "in" | "out" | "low";
type Mode = "none" | "add" | "quick";

/** True when the product passes the status chip. */
function passesStatus(product: AdminProduct, status: StatusFilter): boolean {
  if (status === "in") return product.is_available && !product.sold_out;
  if (status === "out") return !product.is_available || product.sold_out;
  if (status === "low") return product.stock_quantity !== null && product.stock_quantity <= LOW_STOCK_LIMIT;
  return true;
}

export default function ProductsAdmin() {
  const { t } = useI18n();
  const { data, error, loading, reload } = useAsync(getAdminCatalogue);
  const [query, setQuery] = useState("");
  const [categoryFilter, setCategoryFilter] = useState("all");
  const [status, setStatus] = useState<StatusFilter>("all");
  const [flash, setFlash] = useState<Flash | null>(null);
  const [mode, setMode] = useState<Mode>("none");
  const [presetCategory, setPresetCategory] = useState<number | null>(null);
  // On computers the category panel starts open; on phones it starts closed. (It is drawn only after
  // the list has loaded, so the server render and the first browser render show the same thing.)
  const [categoriesOpen, setCategoriesOpen] = useState(() => typeof window !== "undefined" && window.matchMedia("(min-width: 768px)").matches);
  const [confirm, setConfirm] = useState<{ kind: "product"; product: AdminProduct } | { kind: "category"; category: AdminCategory } | null>(null);
  const [deleting, setDeleting] = useState(false);
  // A product that was just added: the page offers the picture step
  const [photoOffer, setPhotoOffer] = useState<AdminProduct | null>(null);
  // The product or category whose photo box is open
  const [photoTarget, setPhotoTarget] = useState<{ kind: "product"; item: AdminProduct } | { kind: "category"; item: AdminCategory } | null>(null);
  // The link to the customer shop of this owner
  const [shopSlug, setShopSlug] = useState("");

  useEffect(() => {
    getLoginStatus()
      .then((login) => setShopSlug(login.shop?.slug ?? ""))
      .catch(() => {
        // Without it the link just opens the home page
      });
  }, []);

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

  const categories = useMemo(() => data ?? [], [data]);
  const allProducts = useMemo(() => categories.flatMap((category) => category.products), [categories]);
  const hasPhoto = allProducts.some((product) => product.image_id !== null || Boolean(product.static_image_url));
  const searching = query.trim() !== "";
  const filtering = searching || status !== "all";

  // The categories with only the products that pass the search, the category filter and the status chip
  const visible: AdminCategory[] = useMemo(() => {
    return categories
      .filter((category) => categoryFilter === "all" || String(category.id) === categoryFilter)
      .map((category) => ({
        ...category,
        products: category.products.filter((p) => passesStatus(p, status) && productMatches(p, category as ShopCategory, query)),
      }))
      .filter((category) => category.products.length > 0 || (!filtering && categoryFilter !== "all"));
  }, [categories, categoryFilter, status, query, filtering]);

  const openAdd = (categoryId: number | null) => {
    setPresetCategory(categoryId);
    setMode("add");
    setPhotoOffer(null);
  };

  const move = (product: AdminProduct, direction: "up" | "down") => moveProduct(product.id, direction).then(changed, fail);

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
  const totalProducts = allProducts.length;
  const brandNew = data !== undefined && categories.length === 0 && totalProducts === 0;

  const chips: { value: StatusFilter; label: string }[] = [
    { value: "all", label: t("products.filterAll") },
    { value: "in", label: t("products.inStock") },
    { value: "out", label: t("products.outOfStock") },
    { value: "low", label: t("products.filterLow") },
  ];

  return (
    <div className="mx-auto max-w-6xl px-4 py-5">
      <PageHeader
        title={t("products.title")}
        subtitle={data ? `${t("products.subtitle")} · ${t("products.count", { count: totalProducts })}` : t("products.subtitle")}
        action={
          <div className="flex flex-wrap gap-2">
            <Link href={shopSlug ? `/s/${encodeURIComponent(shopSlug)}/` : "/"} className={plainButton}>
              <Store size={18} aria-hidden="true" />
              {t("products.viewShop")}
            </Link>
            <button type="button" onClick={() => (mode === "quick" ? setMode("none") : setMode("quick"))} aria-expanded={mode === "quick"} className={plainButton}>
              <Rows3 size={18} aria-hidden="true" />
              {t("products.quickAdd")}
            </button>
            <button type="button" onClick={() => (mode === "add" ? setMode("none") : openAdd(null))} aria-expanded={mode === "add"} className={primaryButton}>
              <Plus size={18} aria-hidden="true" />
              {t("products.addProduct")}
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

      {data && <Checklist hasProducts={totalProducts > 0} hasPhoto={hasPhoto} onAdd={() => openAdd(null)} onQuickAdd={() => setMode("quick")} />}

      {photoOffer && (
        <PhotoOffer
          key={photoOffer.id}
          product={photoOffer}
          onFinished={(saved) => {
            setPhotoOffer(null);
            if (saved) {
              setFlash({ kind: "ok", text: t("products.photoSaved") });
              reload();
            }
          }}
        />
      )}

      {mode === "add" && data && (
        <AddProductForm
          key={presetCategory ?? "none"}
          categories={categories}
          presetCategoryId={presetCategory}
          onAdded={(product) => {
            setFlash({ kind: "ok", text: t("products.addedOk", { name: product.name }) });
            setPhotoOffer(product);
            reload();
          }}
          onChanged={reload}
          onClose={() => setMode("none")}
        />
      )}

      {mode === "quick" && data && <QuickAdd categories={categories} onChanged={reload} onClose={() => setMode("none")} />}

      {loading && !data && <ListSkeleton />}
      {error !== undefined && <ErrorBox error={error} onRetry={reload} />}

      {brandNew && (
        <Panel className="mb-4">
          <div className="px-4 py-8 text-center">
            <span aria-hidden="true" className="mx-auto flex size-20 items-center justify-center rounded-full bg-yellow-light text-ink">
              <Store size={40} />
            </span>
            <p className="mt-4 text-lg font-semibold">{t("products.newShopTitle")}</p>
            <p className="mx-auto mt-1 max-w-md text-muted">{t("products.newShopText")}</p>
            <div className="mt-4 flex flex-wrap justify-center gap-2">
              <button type="button" onClick={() => openAdd(null)} className={primaryButton}>
                <Plus size={18} aria-hidden="true" />
                {t("products.addProduct")}
              </button>
              <button type="button" onClick={() => setMode("quick")} className={plainButton}>
                <Rows3 size={18} aria-hidden="true" />
                {t("products.quickAdd")}
              </button>
            </div>
          </div>
        </Panel>
      )}

      {data && categories.length > 0 && (
        <CategoryPanel
          categories={categories}
          open={categoriesOpen}
          onToggle={() => setCategoriesOpen((open) => !open)}
          orderLocked={filtering || categoryFilter !== "all"}
          onChanged={changed}
          onFail={fail}
          onAskDelete={askDeleteCategory}
          onOpenPhoto={(category) => setPhotoTarget({ kind: "category", item: category })}
        />
      )}

      {data && totalProducts > 0 && (
        <>
          {/* Search, category and status */}
          <div className="mb-3 grid gap-3 md:grid-cols-[minmax(0,1fr)_minmax(0,16rem)]">
            <div className="relative">
              <label htmlFor="product-search" className="sr-only">
                {t("products.searchLabel")}
              </label>
              <Search size={20} aria-hidden="true" className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-muted" />
              <input
                id="product-search"
                type="search"
                value={query}
                onChange={(event) => setQuery(event.target.value)}
                placeholder={t("products.searchPlaceholder")}
                autoComplete="off"
                className={`${field} pl-10`}
              />
            </div>
            <div>
              <label htmlFor="product-category-filter" className="sr-only">
                {t("products.filterCategory")}
              </label>
              <select id="product-category-filter" value={categoryFilter} onChange={(event) => setCategoryFilter(event.target.value)} className={field}>
                <option value="all">{t("products.allCategories")}</option>
                {categories.map((category) => (
                  <option key={category.id} value={category.id}>
                    {category.name}
                  </option>
                ))}
              </select>
            </div>
          </div>
          <div role="group" aria-label={t("products.filterStatus")} className="mb-3 flex flex-wrap gap-2">
            {chips.map((chip) => (
              <button
                key={chip.value}
                type="button"
                aria-pressed={status === chip.value}
                onClick={() => setStatus(chip.value)}
                className={`min-h-11 rounded-full border px-4 font-medium ${
                  status === chip.value ? "border-brand bg-brand text-white" : "border-line-strong bg-surface hover:border-brand hover:bg-brand-soft"
                }`}
              >
                {chip.label}
              </button>
            ))}
          </div>
          <p className="mb-4 text-muted">{filtering ? t("products.orderFiltered") : t("products.order")}</p>
        </>
      )}

      {data && totalProducts > 0 && visible.every((category) => category.products.length === 0) && (
        <Panel>
          <EmptyState title={t("products.noMatchTitle")} text={searching ? t("products.noMatchText") : t("products.noFilterMatch")} />
        </Panel>
      )}

      <div className="space-y-5">
        {visible.map((category) => (
          <section key={category.id} aria-labelledby={`category-${category.id}`} className="overflow-hidden rounded-md border border-line bg-surface">
            <header className="flex flex-wrap items-center justify-between gap-2 border-b border-line bg-subtle px-3 py-2">
              <h2 id={`category-${category.id}`} className="text-lg font-semibold">
                {category.name} <span className="text-base font-normal text-muted">({category.products.length})</span>
              </h2>
              <button type="button" onClick={() => openAdd(category.id)} className="inline-flex min-h-11 items-center gap-2 rounded-md px-3 font-semibold text-brand hover:bg-brand-soft">
                <Plus size={18} aria-hidden="true" />
                {t("products.addHere")}
              </button>
            </header>
            {category.products.length === 0 ? (
              <p className="px-3 py-4 text-muted">{t("products.emptyCategory")}</p>
            ) : (
              <ul>
                {category.products.map((product, index) => (
                  <ProductRow
                    key={product.id}
                    product={product}
                    isFirst={filtering || index === 0}
                    isLast={filtering || index === category.products.length - 1}
                    onChanged={changed}
                    onFail={fail}
                    onMove={move}
                    onAskDelete={(p) => setConfirm({ kind: "product", product: p })}
                    onOpenPhoto={(p) => setPhotoTarget({ kind: "product", item: p })}
                  />
                ))}
              </ul>
            )}
          </section>
        ))}
      </div>

      {photoTarget && (
        <PhotoDialog
          key={`${photoTarget.kind}-${photoTarget.item.id}`}
          kind={photoTarget.kind}
          id={photoTarget.item.id}
          name={photoTarget.item.name}
          photo={photoTarget.item}
          onClose={() => setPhotoTarget(null)}
          onChanged={changed}
        />
      )}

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
