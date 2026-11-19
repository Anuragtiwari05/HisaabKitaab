"use client";

// PhotoDialog.tsx
// Job of this file: the box where the shopkeeper manages the photo of ONE product
// or category (opened from the Products page). It offers:
//   Upload photo      the phone camera or gallery (or a file on a computer)
//   Find free photo   searches Pexels and shows up to 9 photos to pick from
//   Remove photo      the shop then shows a letter tile
// The server checks and shrinks every photo (JPEG, PNG or WebP, up to 5 MB, saved as a
// small WebP). Photos from Pexels show the photographer's credit.
// Esc, the close button or a tap outside closes it.

import { useEffect, useRef, useState, type ChangeEvent, type FormEvent } from "react";
import { ApiError, choosePexelsPhoto, errorKey, generateAiPhoto, removePhoto, searchFreePhotos, uploadPhoto, type PhotoKind } from "@/lib/api";
import { useI18n, type Key } from "@/lib/i18n";
import type { FreePhoto, PhotoInfo } from "@/lib/types";
import { CloseIcon, ImageIcon, SearchIcon, SparklesIcon, TrashIcon, UploadIcon } from "./Icons";
import ProductImage from "./shop/ProductImage";

const MAX_BYTES = 5 * 1024 * 1024;
const ALLOWED = ["image/jpeg", "image/png", "image/webp"];

/** The translation key for what went wrong with a photo (the server sends short codes in "detail"). */
function photoErrorKey(error: unknown): Key {
  if (error instanceof ApiError) {
    const codes: Record<string, Key> = {
      too_large: "photo.errTooLarge",
      bad_type: "photo.errBadType",
      corrupt: "photo.errCorrupt",
      pexels_not_configured: "photo.errNoKey",
      pexels_bad_key: "photo.errKey",
      pexels_rate_limited: "photo.errBusy",
      ai_no_quota: "photo.errAiNoQuota",
      ai_rate_limited: "photo.errAiBusy",
    };
    if (error.detail && error.detail in codes) return codes[error.detail];
    if (error.detail?.startsWith("pexels_")) return "photo.errPexels";
    if (error.detail?.startsWith("ai_")) return "photo.errAiFailed";
  }
  return errorKey(error);
}

export default function PhotoDialog({
  kind,
  id,
  name,
  photo,
  onClose,
  onChanged,
}: {
  kind: PhotoKind;
  id: number;
  name: string;
  photo: PhotoInfo;
  onClose: () => void;
  /** Called after the photo changed, so the list behind can reload. */
  onChanged: () => void;
}) {
  const { t } = useI18n();
  const closeRef = useRef<HTMLButtonElement>(null);
  const fileRef = useRef<HTMLInputElement>(null);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<{ kind: "ok" | "error"; text: string } | null>(null);
  const [searching, setSearching] = useState(false);
  const [query, setQuery] = useState(name);
  const [results, setResults] = useState<FreePhoto[] | null>(null);
  // True after a search finished, so "No photos found" is not shown before the first search
  const [searched, setSearched] = useState(false);
  // The photo shown big in this box (it changes after an upload without waiting for the reload)
  const [shownId, setShownId] = useState<number | null>(photo.image_id);
  const [shownCredit, setShownCredit] = useState<PhotoInfo>(photo);

  useEffect(() => {
    closeRef.current?.focus();
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  /** Runs one photo action and shows what happened. */
  const run = async (action: () => Promise<void>, successKey: Key) => {
    setBusy(true);
    setMessage(null);
    try {
      await action();
      setMessage({ kind: "ok", text: t(successKey) });
      onChanged();
    } catch (error) {
      setMessage({ kind: "error", text: t(photoErrorKey(error)) });
    } finally {
      setBusy(false);
    }
  };

  const onFile = (event: ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    event.target.value = ""; // so the same file can be chosen again
    if (!file) return;
    // Quick checks here; the server checks again
    if (!ALLOWED.includes(file.type)) return setMessage({ kind: "error", text: t("photo.errBadType") });
    if (file.size > MAX_BYTES) return setMessage({ kind: "error", text: t("photo.errTooLarge") });
    void run(async () => {
      const result = await uploadPhoto(kind, id, file);
      setShownId(result.image_id);
      setShownCredit({ image_id: result.image_id, image_source: "upload", image_photographer: null, image_url: null });
    }, "photo.saved");
  };

  /** Looks for free photos on Pexels. */
  const runSearch = async (text: string) => {
    if (!text.trim() || searching) return;
    setSearching(true);
    setMessage(null);
    try {
      setResults(await searchFreePhotos(text.trim()));
      setSearched(true);
    } catch (error) {
      setResults(null);
      setMessage({ kind: "error", text: t(photoErrorKey(error)) });
    } finally {
      setSearching(false);
    }
  };

  const search = (event: FormEvent) => {
    event.preventDefault();
    void runSearch(query);
  };

  /** "Find free photo": opens the search and looks for the product name right away. */
  const openSearch = () => {
    setResults([]);
    setSearched(false);
    void runSearch(query);
  };

  const pick = (choice: FreePhoto) =>
    run(async () => {
      const result = await choosePexelsPhoto(kind, id, choice.id);
      setShownId(result.image_id);
      setShownCredit({ image_id: result.image_id, image_source: "pexels", image_photographer: choice.photographer, image_url: choice.url });
      setResults(null);
      setSearching(false);
    }, "photo.saved");

  /** "Generate with AI": the server draws a picture in the shop's one style (up to a minute). */
  const generate = () =>
    run(async () => {
      const result = await generateAiPhoto(kind, id);
      setShownId(result.image_id);
      setShownCredit({ image_id: result.image_id, image_source: "ai", image_photographer: null, image_url: null });
    }, "photo.saved");

  const remove = () =>
    run(async () => {
      await removePhoto(kind, id);
      setShownId(null);
      setShownCredit({ image_id: null, image_source: null, image_photographer: null, image_url: null });
    }, "photo.removed");

  const actionButton =
    "inline-flex min-h-11 items-center justify-center gap-2 rounded-lg border border-line-strong bg-surface px-4 font-semibold hover:border-leaf hover:bg-leaf-light disabled:opacity-50";

  return (
    <div className="anim-fade fixed inset-0 z-[60] flex items-end justify-center bg-black/40 p-0 sm:items-center sm:p-4" onClick={onClose}>
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="photo-dialog-title"
        onClick={(event) => event.stopPropagation()}
        className="anim-dialog max-h-[92dvh] w-full max-w-xl overflow-y-auto rounded-t-2xl bg-surface p-6 sm:rounded-2xl"
      >
        <div className="flex items-start justify-between gap-3">
          <h2 id="photo-dialog-title" className="text-lg font-bold">
            {t("photo.title", { name })}
          </h2>
          <button ref={closeRef} type="button" onClick={onClose} aria-label={t("common.close")} className="-mr-2 -mt-2 flex size-11 items-center justify-center rounded-lg hover:bg-canvas">
            <CloseIcon width={22} height={22} />
          </button>
        </div>

        {/* The current photo and its credit */}
        <div className="mt-3 flex items-center gap-4">
          <ProductImage imageId={shownId} src={photo.static_image_url} name={name} className="size-28 shrink-0 rounded-xl border border-line" letterSize="text-5xl" />
          <div className="min-w-0 text-sm text-muted">
            {shownCredit.image_source === "pexels" && shownCredit.image_photographer ? (
              <a href={shownCredit.image_url ?? "https://www.pexels.com"} target="_blank" rel="noopener noreferrer" className="text-action underline">
                {t("photo.credit", { name: shownCredit.image_photographer })}
              </a>
            ) : shownCredit.image_source === "upload" ? (
              <p>{t("photo.own")}</p>
            ) : shownCredit.image_source === "ai" ? (
              <p>{t("photo.aiOwn")}</p>
            ) : (
              <p>{t("photo.none")}</p>
            )}
            <p className="mt-1">{t("photo.help")}</p>
          </div>
        </div>

        <div className="mt-4 flex flex-wrap gap-2">
          {/* No "capture" attribute: a phone then offers both the camera and the gallery */}
          <input ref={fileRef} type="file" accept="image/jpeg,image/png,image/webp" onChange={onFile} className="sr-only" id="photo-file" tabIndex={-1} />
          <button type="button" onClick={() => fileRef.current?.click()} disabled={busy} className={actionButton}>
            <UploadIcon width={18} height={18} />
            {t("photo.upload")}
          </button>
          <button type="button" onClick={generate} disabled={busy} className={actionButton} title={t("photo.aiHelp")}>
            <SparklesIcon width={18} height={18} />
            {t("photo.ai")}
          </button>
          <button type="button" onClick={openSearch} disabled={busy} className={actionButton}>
            <ImageIcon width={18} height={18} />
            {t("photo.find")}
          </button>
          {shownId !== null && (
            <button type="button" onClick={remove} disabled={busy} className={`${actionButton} text-credit hover:border-credit hover:bg-credit-soft`}>
              <TrashIcon width={18} height={18} />
              {t("photo.remove")}
            </button>
          )}
        </div>

        {message && (
          <p role={message.kind === "error" ? "alert" : "status"} className={`mt-3 rounded-lg border px-3 py-2 font-medium ${message.kind === "error" ? "border-credit/40 bg-credit-soft text-credit" : "border-payment/40 bg-payment-soft text-payment"}`}>
            {message.text}
          </p>
        )}
        {busy && <p className="mt-2 text-muted">{t("photo.aiBusy")}</p>}
        <p className="mt-2 text-sm text-muted">{t("photo.aiHelp")}</p>

        {/* Find free photo */}
        {results !== null && (
          <div className="mt-4 border-t border-line pt-4">
            <form onSubmit={search} className="flex gap-2">
              <label htmlFor="photo-query" className="sr-only">
                {t("photo.searchLabel")}
              </label>
              <input id="photo-query" value={query} onChange={(event) => setQuery(event.target.value)} maxLength={80} className="min-h-12 min-w-0 flex-1 rounded-md border border-line-strong bg-surface px-3" autoFocus />
              <button type="submit" disabled={searching || !query.trim()} className="inline-flex min-h-11 items-center gap-2 rounded-lg bg-action px-4 font-semibold text-white hover:bg-action-dark disabled:opacity-50">
                <SearchIcon width={18} height={18} />
                {searching ? t("photo.searching") : t("photo.search")}
              </button>
            </form>
            <p className="mt-1 text-sm text-muted">{t("photo.pexelsNote")}</p>
            {results.length === 0 && searched && !searching && <p className="mt-3 text-muted">{t("photo.noResults")}</p>}
            {results.length > 0 && (
              <ul className="mt-3 grid grid-cols-3 gap-2">
                {results.map((choice) => (
                  <li key={choice.id}>
                    <button
                      type="button"
                      onClick={() => pick(choice)}
                      disabled={busy}
                      aria-label={t("photo.pick", { name: choice.photographer })}
                      className="block w-full overflow-hidden rounded-lg border border-line text-left hover:border-leaf disabled:opacity-50"
                    >
                      {/* eslint-disable-next-line @next/next/no-img-element -- a small preview straight from Pexels */}
                      <img src={choice.thumb} alt="" loading="lazy" className="aspect-square w-full object-cover" />
                      <span className="block truncate px-1.5 py-1 text-xs text-muted">{choice.photographer}</span>
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
