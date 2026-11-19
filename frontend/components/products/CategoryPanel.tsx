"use client";

// products/CategoryPanel.tsx
// Job of this file: the "Manage categories" panel of the Products page. The owner can add a
// category, rename it (and give it Hindi and Marathi names), move it up or down, change its
// picture, and delete it when it is empty. On phones the panel is closed until it is opened.

import { ChevronDown, ChevronUp, Pencil, Plus, Trash2 } from "lucide-react";
import { useState, type FormEvent } from "react";
import { addCategory, ApiError, moveCategory, updateCategory } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import type { AdminCategory } from "@/lib/types";
import { field, iconButton, plainButton, PhotoButton, primaryButton } from "./shared";

export default function CategoryPanel({
  categories,
  open,
  onToggle,
  orderLocked,
  onChanged,
  onFail,
  onAskDelete,
  onOpenPhoto,
}: {
  categories: AdminCategory[];
  open: boolean;
  onToggle: () => void;
  /** True while a search or filter is on: moving a category is then not allowed. */
  orderLocked: boolean;
  onChanged: () => void;
  onFail: (problem: unknown) => void;
  onAskDelete: (category: AdminCategory) => void;
  onOpenPhoto: (category: AdminCategory) => void;
}) {
  const { t } = useI18n();
  const [editingId, setEditingId] = useState<number | null>(null);

  const submitNew = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const form = event.currentTarget;
    const name = String(new FormData(form).get("name") ?? "").trim();
    if (!name) return onFail(new ApiError("server", "name"));
    try {
      await addCategory(name, "");
      form.reset();
      onChanged();
    } catch (problem) {
      onFail(problem);
    }
  };

  const submitRename = async (event: FormEvent<HTMLFormElement>, category: AdminCategory) => {
    event.preventDefault();
    const values = new FormData(event.currentTarget);
    const name = String(values.get("name") ?? "").trim();
    if (!name) return onFail(new ApiError("server", "name"));
    try {
      await updateCategory(category.id, {
        name,
        name_hi: String(values.get("name_hi") ?? "").trim(),
        name_mr: String(values.get("name_mr") ?? "").trim(),
      });
      setEditingId(null);
      onChanged();
    } catch (problem) {
      onFail(problem);
    }
  };

  return (
    <section className="mb-4 rounded-lg border border-line bg-surface shadow-card" aria-label={t("products.manageCategories")}>
      <button
        type="button"
        onClick={onToggle}
        aria-expanded={open}
        aria-controls="category-panel-body"
        className="flex min-h-12 w-full items-center justify-between gap-3 px-4 py-2 text-left font-semibold hover:bg-subtle"
      >
        <span>
          {open ? t("products.hideCategories") : t("products.manageCategories")} ({categories.length})
        </span>
        <ChevronDown size={20} aria-hidden="true" className={open ? "rotate-180" : ""} />
      </button>

      {open && (
        <div id="category-panel-body" className="border-t border-line p-3">
          <p className="mb-3 text-sm text-muted">{t("products.categoriesHelp")}</p>

          <form onSubmit={submitNew} className="mb-3 grid gap-2 sm:grid-cols-[minmax(0,1fr)_auto] sm:items-end">
            <label className="block">
              <span className="mb-1 block text-sm font-medium">{t("products.categoryName")}</span>
              <input name="name" required maxLength={40} className={field} />
            </label>
            <button type="submit" className={primaryButton}>
              <Plus size={18} aria-hidden="true" />
              {t("products.addCategory")}
            </button>
          </form>

          <ul className="divide-y divide-line rounded-md border border-line">
            {categories.map((category, position) =>
              editingId === category.id ? (
                <li key={category.id} className="bg-subtle p-3">
                  <form onSubmit={(event) => submitRename(event, category)} className="grid gap-2 sm:grid-cols-3">
                    <label className="block">
                      <span className="mb-1 block text-sm font-medium">{t("products.categoryName")}</span>
                      <input name="name" required autoFocus defaultValue={category.name} maxLength={40} className={field} />
                    </label>
                    <label className="block">
                      <span className="mb-1 block text-sm font-medium">{t("products.nameHi")}</span>
                      <input name="name_hi" defaultValue={category.name_hi ?? ""} maxLength={80} lang="hi" className={field} />
                    </label>
                    <label className="block">
                      <span className="mb-1 block text-sm font-medium">{t("products.nameMr")}</span>
                      <input name="name_mr" defaultValue={category.name_mr ?? ""} maxLength={80} lang="mr" className={field} />
                    </label>
                    <div className="flex gap-2 sm:col-span-3">
                      <button type="submit" className={primaryButton}>
                        {t("products.save")}
                      </button>
                      <button type="button" onClick={() => setEditingId(null)} className={plainButton}>
                        {t("products.cancel")}
                      </button>
                    </div>
                  </form>
                </li>
              ) : (
                <li key={category.id} className="flex flex-wrap items-center justify-between gap-2 px-3 py-2">
                  <div className="flex min-w-0 items-center gap-3">
                    <PhotoButton name={category.name} photo={category} onOpen={() => onOpenPhoto(category)} size="size-14" />
                    <div className="min-w-0">
                      <p className="truncate font-semibold">{category.name}</p>
                      <p className="text-sm text-muted">{t("products.productsInCategory", { count: category.products.length })}</p>
                    </div>
                  </div>
                  <div className="flex items-center gap-1.5">
                    <button type="button" onClick={() => setEditingId(category.id)} aria-label={`${t("products.rename")}: ${category.name}`} title={t("products.rename")} className={iconButton}>
                      <Pencil size={18} aria-hidden="true" />
                    </button>
                    <button
                      type="button"
                      onClick={() => moveCategory(category.id, "up").then(onChanged, onFail)}
                      disabled={orderLocked || position === 0}
                      aria-label={`${t("products.moveUp")}: ${category.name}`}
                      title={t("products.moveUp")}
                      className={iconButton}
                    >
                      <ChevronUp size={18} aria-hidden="true" />
                    </button>
                    <button
                      type="button"
                      onClick={() => moveCategory(category.id, "down").then(onChanged, onFail)}
                      disabled={orderLocked || position === categories.length - 1}
                      aria-label={`${t("products.moveDown")}: ${category.name}`}
                      title={t("products.moveDown")}
                      className={iconButton}
                    >
                      <ChevronDown size={18} aria-hidden="true" />
                    </button>
                    <button
                      type="button"
                      onClick={() => onAskDelete(category)}
                      aria-label={`${t("products.delete")}: ${category.name}`}
                      title={t("products.delete")}
                      className={`${iconButton} text-credit hover:border-credit hover:bg-credit-soft`}
                    >
                      <Trash2 size={18} aria-hidden="true" />
                    </button>
                  </div>
                </li>
              ),
            )}
          </ul>
        </div>
      )}
    </section>
  );
}
