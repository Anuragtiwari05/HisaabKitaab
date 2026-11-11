"use client";

// products/Checklist.tsx
// Job of this file: the "Set up your shop" checklist at the top of the Products page.
//   Step 1  Add your first products      done when the shop has at least one product
//   Step 2  Add photos                   done when a product has a picture (or the owner skipped it)
//   Step 3  Share your shop              done when the Share page was opened and used
//                                        (the Share page saves hisaabkitaab-shared = "1")
// With no products it is the full guide; with products it shrinks to one line per step and it
// disappears once all three are done. The "done" marks of step 2 (skipped) and step 3 are kept
// in the browser only.

import { Check, Plus, Rows3, Share2 } from "lucide-react";
import Link from "next/link";
import { useSyncExternalStore } from "react";
import { useI18n } from "@/lib/i18n";
import { plainButton, primaryButton } from "./shared";

const SHARED_KEY = "hisaabkitaab-shared";
const SKIPPED_KEY = "hisaabkitaab-photos-skipped";

const listeners = new Set<() => void>();

function subscribe(listener: () => void): () => void {
  listeners.add(listener);
  window.addEventListener("storage", listener);
  window.addEventListener("focus", listener); // coming back from the Share page
  return () => {
    listeners.delete(listener);
    window.removeEventListener("storage", listener);
    window.removeEventListener("focus", listener);
  };
}

function flag(key: string): boolean {
  try {
    return window.localStorage.getItem(key) === "1";
  } catch {
    return false;
  }
}

/** A yes/no that the browser remembers. The server render says no. */
function useFlag(key: string): boolean {
  return useSyncExternalStore(subscribe, () => flag(key), () => false);
}

function setFlag(key: string): void {
  try {
    window.localStorage.setItem(key, "1");
  } catch {
    // The step then stays open, which is harmless
  }
  listeners.forEach((listener) => listener());
}

/** The round mark in front of a step: a check when done, else its number. */
function Mark({ done, number }: { done: boolean; number: number }) {
  const { t } = useI18n();
  return (
    <span
      className={`flex size-8 shrink-0 items-center justify-center rounded-full border-2 text-sm font-bold ${
        done ? "border-payment bg-payment text-white" : "border-line-strong text-ink"
      }`}
    >
      {done ? <Check size={16} aria-label={t("checklist.done")} /> : <span aria-label={t("checklist.step", { number })}>{number}</span>}
    </span>
  );
}

export default function Checklist({
  hasProducts,
  hasPhoto,
  onAdd,
  onQuickAdd,
}: {
  hasProducts: boolean;
  hasPhoto: boolean;
  onAdd: () => void;
  onQuickAdd: () => void;
}) {
  const { t } = useI18n();
  const shared = useFlag(SHARED_KEY);
  const skipped = useFlag(SKIPPED_KEY);
  const photoDone = hasPhoto || skipped;
  const done = [hasProducts, photoDone, shared];
  const count = done.filter(Boolean).length;
  if (count === 3) return null;
  const compact = hasProducts;

  const steps = [
    {
      title: t("checklist.step1"),
      text: t("checklist.step1Text"),
      actions: (
        <>
          <button type="button" onClick={onAdd} className={primaryButton}>
            <Plus size={18} aria-hidden="true" />
            {t("products.addProduct")}
          </button>
          <button type="button" onClick={onQuickAdd} className={plainButton}>
            <Rows3 size={18} aria-hidden="true" />
            {t("products.quickAdd")}
          </button>
        </>
      ),
    },
    {
      title: t("checklist.step2"),
      text: t("checklist.step2Text"),
      actions: hasProducts ? (
        <button type="button" onClick={() => setFlag(SKIPPED_KEY)} className={plainButton}>
          {t("checklist.skip")}
        </button>
      ) : null,
    },
    {
      title: t("checklist.step3"),
      text: t("checklist.step3Text"),
      actions: (
        <Link href="/admin/share/" className={plainButton}>
          <Share2 size={18} aria-hidden="true" />
          {t("checklist.share")}
        </Link>
      ),
    },
  ];

  return (
    <section aria-labelledby="checklist-title" className="mb-4 rounded-xl border border-line bg-yellow-light p-4">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <h2 id="checklist-title" className="text-lg font-semibold">
          {t("checklist.title")}
        </h2>
        <p className="font-medium" role="status">
          {t("checklist.progress", { done: count })}
        </p>
      </div>
      <ol className="space-y-3">
        {steps.map((step, index) => (
          <li key={step.title} className="flex gap-3">
            <Mark done={done[index]} number={index + 1} />
            <div className="min-w-0 flex-1">
              <p className={`font-semibold ${done[index] ? "text-payment" : ""}`}>{step.title}</p>
              {!done[index] && (
                <>
                  {!compact && <p className="text-sm text-muted">{step.text}</p>}
                  {step.actions && <div className="mt-2 flex flex-wrap gap-2">{step.actions}</div>}
                </>
              )}
            </div>
          </li>
        ))}
      </ol>
    </section>
  );
}
