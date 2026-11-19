"use client";

// products/PhotoOffer.tsx
// Job of this file: the small box that appears right after a product was added. It offers the
// next step for the picture: upload a photo, make one with AI, or skip. (More choices, such as
// a free Pexels photo, are in the Photo box of the product row.)

import { Sparkles, Upload } from "lucide-react";
import { useRef, useState, type ChangeEvent } from "react";
import { ApiError, errorKey, generateAiPhoto, uploadPhoto } from "@/lib/api";
import { useI18n, type Key } from "@/lib/i18n";
import type { AdminProduct } from "@/lib/types";
import { plainButton } from "./shared";

/** The translation key for what went wrong with a photo (the server sends short codes in "detail"). */
function photoErrorKey(error: unknown): Key {
  if (error instanceof ApiError) {
    const codes: Record<string, Key> = {
      too_large: "photo.errTooLarge",
      bad_type: "photo.errBadType",
      corrupt: "photo.errCorrupt",
      ai_no_quota: "photo.errAiNoQuota",
      ai_rate_limited: "photo.errAiBusy",
    };
    if (error.detail && error.detail in codes) return codes[error.detail];
    if (error.detail?.startsWith("ai_")) return "photo.errAiFailed";
  }
  return errorKey(error);
}

export default function PhotoOffer({
  product,
  onFinished,
}: {
  product: AdminProduct;
  /** Called when the picture was saved (true) or the owner chose to skip (false). */
  onFinished: (saved: boolean) => void;
}) {
  const { t } = useI18n();
  const [busy, setBusy] = useState<"upload" | "ai" | null>(null);
  const [errorText, setErrorText] = useState<Key | null>(null);
  const fileRef = useRef<HTMLInputElement>(null);

  const run = async (kind: "upload" | "ai", action: () => Promise<unknown>) => {
    setBusy(kind);
    setErrorText(null);
    try {
      await action();
      onFinished(true);
    } catch (problem) {
      setErrorText(photoErrorKey(problem));
    } finally {
      setBusy(null);
    }
  };

  const onFile = (event: ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (file) void run("upload", () => uploadPhoto("product", product.id, file));
  };

  return (
    <section aria-labelledby="photo-offer-title" className="mb-4 rounded-lg border border-line border-l-4 border-l-primary bg-hero-soft px-4 py-3 shadow-card">
      <h2 id="photo-offer-title" className="font-semibold">
        {t("products.photoTitle", { name: product.name })}
      </h2>
      <p className="text-sm text-muted">{busy === "ai" ? t("photo.aiBusy") : busy === "upload" ? t("products.photoWorking") : t("products.photoText")}</p>
      <div className="mt-3 flex flex-wrap gap-2">
        <input ref={fileRef} type="file" accept="image/jpeg,image/png,image/webp" onChange={onFile} className="sr-only" tabIndex={-1} aria-hidden="true" />
        <button type="button" disabled={busy !== null} onClick={() => fileRef.current?.click()} className={plainButton}>
          <Upload size={18} aria-hidden="true" />
          {t("photo.upload")}
        </button>
        <button
          type="button"
          disabled={busy !== null}
          onClick={() => run("ai", () => generateAiPhoto("product", product.id))}
          className="inline-flex min-h-11 items-center gap-2 rounded-lg bg-action px-4 font-semibold text-white hover:bg-action-dark disabled:opacity-60"
        >
          <Sparkles size={18} aria-hidden="true" />
          {t("photo.ai")}
        </button>
        <button type="button" disabled={busy !== null} onClick={() => onFinished(false)} className={plainButton}>
          {t("products.photoSkip")}
        </button>
      </div>
      {errorText && (
        <p role="alert" className="mt-2 text-credit">
          {t(errorText)}
        </p>
      )}
    </section>
  );
}
