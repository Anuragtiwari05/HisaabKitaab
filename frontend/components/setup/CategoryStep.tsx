"use client";

// setup/CategoryStep.tsx
// Job of this file: step 1 of the setup guide. The owner types a category name (Dairy, Snacks...)
// and taps "Add category", as many times as wanted. The categories made so far show as chips.
// "Next" works once there is at least one category. It uses POST /api/admin/categories.

import { Plus } from "lucide-react";
import { useState, type FormEvent } from "react";
import { addCategory, ApiError, errorKey } from "@/lib/api";
import { useI18n, type Key } from "@/lib/i18n";
import { field, plainButton, primaryButton } from "../products/shared";

export interface SetupCategory {
  id: number;
  name: string;
}

export default function CategoryStep({
  categories,
  onAdded,
  onNext,
}: {
  categories: SetupCategory[];
  onAdded: (category: SetupCategory) => void;
  onNext: () => void;
}) {
  const { t } = useI18n();
  const [name, setName] = useState("");
  const [problem, setProblem] = useState<Key | null>(null);
  const [busy, setBusy] = useState(false);

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    const clean = name.trim();
    if (busy || !clean) return;
    setBusy(true);
    setProblem(null);
    try {
      const created = await addCategory(clean, "");
      onAdded({ id: created.id, name: clean });
      setName("");
    } catch (error) {
      setProblem(error instanceof ApiError && error.code === "conflict" ? "products.categoryExists" : errorKey(error));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div>
      <h2 className="text-xl font-bold">{t("setup.cat.title")}</h2>
      <p className="mt-1 text-muted">{t("setup.cat.hint")}</p>

      <form onSubmit={submit} noValidate className="mt-4">
        <label htmlFor="setup-category" className="mb-1 block font-medium">
          {t("setup.cat.label")}
        </label>
        <div className="flex flex-col gap-3 sm:flex-row">
          <input
            id="setup-category"
            value={name}
            onChange={(event) => {
              setName(event.target.value);
              setProblem(null);
            }}
            maxLength={40}
            autoComplete="off"
            autoFocus
            placeholder={t("setup.cat.placeholder")}
            aria-invalid={problem !== null}
            aria-describedby={problem ? "setup-category-problem" : undefined}
            className={`${field} min-h-12 flex-1`}
          />
          <button type="submit" disabled={busy || !name.trim()} className={`${plainButton} min-h-12 shrink-0`}>
            <Plus size={18} aria-hidden="true" />
            {t("setup.cat.add")}
          </button>
        </div>
        {problem && (
          <p id="setup-category-problem" role="alert" className="mt-1 text-sm font-semibold text-credit">
            {t(problem)}
          </p>
        )}
      </form>

      {categories.length > 0 && (
        <section aria-labelledby="setup-cat-list" className="mt-6">
          <h3 id="setup-cat-list" className="mb-2 text-sm font-semibold uppercase tracking-wide text-muted">
            {t("setup.cat.yours")}
          </h3>
          <ul className="flex flex-wrap gap-2">
            {categories.map((category) => (
              <li key={category.id} className="rounded-full border border-line-strong bg-yellow-light px-4 py-1.5 font-semibold">
                {category.name}
              </li>
            ))}
          </ul>
        </section>
      )}

      <div className="mt-6">
        <button type="button" onClick={onNext} disabled={categories.length === 0} className={`${primaryButton} min-h-12 w-full text-lg`}>
          {t("setup.next")}
        </button>
        {categories.length === 0 && <p className="mt-2 text-center text-sm text-muted">{t("setup.cat.need")}</p>}
      </div>
    </div>
  );
}
