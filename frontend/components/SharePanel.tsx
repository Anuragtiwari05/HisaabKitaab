"use client";

// SharePanel.tsx
// Job of this file: everything on the Share page, once the shop is known.
//   - the customer link  <this website>/s/<shop id>/  with a Copy button
//   - a QR code of that link, made in the browser with the `qrcode` package (no server, no image service)
//   - Download QR as a clean 1024 pixel PNG (shop name above, link below)
//   - Print poster: an A4 sheet (shop name, "Scan to order from us", the QR, the link, the Shop ID)
//     that only appears when printing; everything else on the page is hidden by print:hidden
//   - Share on WhatsApp: opens WhatsApp with a ready message and the link
// Any of the four actions saves the key "hisaabkitaab-shared" in the browser, which the Products page
// uses to tick "Share your shop" in its checklist. Storage and clipboard can be blocked, so both are wrapped.

import QRCode from "qrcode";
import { useEffect, useRef, useState } from "react";
import { useI18n } from "@/lib/i18n";
import { CheckIcon, CopyIcon, DownloadIcon, PrinterIcon, WhatsAppIcon } from "./Icons";
import { Panel } from "./ui";

/** The browser key that the Products checklist reads. */
export const SHARED_KEY = "hisaabkitaab-shared";

function markShared(): void {
  try {
    window.localStorage.setItem(SHARED_KEY, "1");
  } catch {
    // The checklist tick is only a bonus
  }
}

// Near black on white scans best and prints well
const QR_OPTIONS = { errorCorrectionLevel: "Q", margin: 2, color: { dark: "#111111", light: "#ffffff" } } as const;

/** Writes text on a canvas, making the font smaller until it fits the width. */
function fitText(context: CanvasRenderingContext2D, text: string, x: number, y: number, maxWidth: number, startSize: number, weight: string): void {
  let size = startSize;
  context.font = `${weight} ${size}px Inter, "Noto Sans Devanagari", sans-serif`;
  while (context.measureText(text).width > maxWidth && size > 14) {
    size -= 2;
    context.font = `${weight} ${size}px Inter, "Noto Sans Devanagari", sans-serif`;
  }
  context.fillText(text, x, y);
}

export default function SharePanel({ slug, name }: { slug: string; name: string }) {
  const { t } = useI18n();
  const [qrUrl, setQrUrl] = useState<string | null>(null);
  const [qrFailed, setQrFailed] = useState(false);
  const [copyMessage, setCopyMessage] = useState<string | null>(null);
  const linkBox = useRef<HTMLInputElement>(null);

  // The address customers open. This page only exists in the browser, so window is there.
  const link = `${window.location.origin}/s/${slug}/`;

  useEffect(() => {
    let cancelled = false;
    // 1024 pixels wide: sharp on the poster and in the download
    QRCode.toDataURL(link, { ...QR_OPTIONS, width: 1024 })
      .then((url) => {
        if (!cancelled) setQrUrl(url);
      })
      .catch(() => {
        if (!cancelled) setQrFailed(true);
      });
    return () => {
      cancelled = true;
    };
  }, [link]);

  const copy = async () => {
    markShared();
    try {
      await navigator.clipboard.writeText(link);
      setCopyMessage(t("share.copied"));
    } catch {
      // Clipboard blocked: select the link so it can be copied by hand
      linkBox.current?.select();
      setCopyMessage(t("share.copyFailed"));
    }
  };

  const downloadQr = async () => {
    markShared();
    try {
      const size = 1024;
      const qrSize = 800;
      const canvas = document.createElement("canvas");
      canvas.width = size;
      canvas.height = 1180;
      const context = canvas.getContext("2d");
      if (!context) return;
      context.fillStyle = "#ffffff";
      context.fillRect(0, 0, canvas.width, canvas.height);
      context.fillStyle = "#111111";
      context.textAlign = "center";
      context.textBaseline = "alphabetic";
      fitText(context, name, size / 2, 120, size - 100, 72, "700");

      const qrCanvas = document.createElement("canvas");
      await QRCode.toCanvas(qrCanvas, link, { ...QR_OPTIONS, width: qrSize });
      context.drawImage(qrCanvas, (size - qrSize) / 2, 160, qrSize, qrSize);

      fitText(context, link, size / 2, 1040, size - 100, 40, "500");
      fitText(context, "HisaabKitaab", size / 2, 1110, size - 100, 32, "600");

      const url = canvas.toDataURL("image/png");
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = `qr-${slug}.png`;
      document.body.appendChild(anchor);
      anchor.click();
      anchor.remove();
    } catch {
      setQrFailed(true);
    }
  };

  const printPoster = () => {
    markShared();
    window.print();
  };

  const shareOnWhatsApp = () => {
    markShared();
    const text = t("share.message", { shop: name, link });
    window.open(`https://wa.me/?text=${encodeURIComponent(text)}`, "_blank", "noopener,noreferrer");
  };

  const button =
    "inline-flex min-h-11 items-center justify-center gap-2 rounded-md border border-line-strong bg-surface px-4 font-semibold hover:border-brand hover:bg-brand-soft disabled:cursor-not-allowed disabled:opacity-60";

  return (
    <>
      {/* ---------- The page on the screen ---------- */}
      <div className="grid gap-4 lg:grid-cols-[minmax(0,1fr)_20rem] print:hidden">
        <Panel>
          <label htmlFor="share-link" className="mb-1 block font-medium">
            {t("share.linkLabel")}
          </label>
          <input
            id="share-link"
            ref={linkBox}
            readOnly
            value={link}
            onFocus={(event) => event.target.select()}
            className="min-h-12 w-full rounded-md border border-line-strong bg-canvas px-3"
          />
          <div className="mt-3 flex flex-wrap gap-2">
            <button type="button" onClick={copy} className={button}>
              <CopyIcon width={18} height={18} />
              {t("share.copy")}
            </button>
            <button type="button" onClick={shareOnWhatsApp} className={button}>
              <WhatsAppIcon width={18} height={18} />
              {t("share.whatsapp")}
            </button>
          </div>
          <p role="status" className="mt-2 flex min-h-6 items-center gap-1 text-sm text-muted">
            {copyMessage === t("share.copied") && <CheckIcon width={16} height={16} className="text-payment" />}
            {copyMessage}
          </p>

          <div className="mt-2 flex flex-wrap gap-2 border-t border-line pt-4">
            <button type="button" onClick={downloadQr} disabled={!qrUrl} className={button}>
              <DownloadIcon width={18} height={18} />
              {t("share.download")}
            </button>
            <button type="button" onClick={printPoster} disabled={!qrUrl} className={button}>
              <PrinterIcon width={18} height={18} />
              {t("share.poster")}
            </button>
          </div>
        </Panel>

        <Panel className="self-start">
          <div className="mx-auto flex aspect-square w-full max-w-72 items-center justify-center rounded-md bg-white">
            {qrUrl && (
              // eslint-disable-next-line @next/next/no-img-element -- a data address made in the browser
              <img src={qrUrl} alt={t("share.qrAlt")} className="size-full" />
            )}
            {!qrUrl && qrFailed && <p role="alert" className="p-4 text-center text-credit">{t("share.qrFailed")}</p>}
          </div>
          <p className="mt-2 text-center font-semibold">{name}</p>
        </Panel>
      </div>

      {/* ---------- The A4 poster: only when printing ---------- */}
      {qrUrl && (
        <div className="hidden min-h-[250mm] flex-col items-center justify-center gap-6 text-center text-black print:flex">
          <h1 className="text-6xl font-extrabold leading-tight">{name}</h1>
          <p className="text-4xl font-semibold">{t("share.scanToOrder")}</p>
          {/* eslint-disable-next-line @next/next/no-img-element -- a data address made in the browser */}
          <img src={qrUrl} alt={t("share.qrAlt")} className="size-[130mm]" />
          <div>
            <p className="text-2xl">{t("share.posterOrOpen")}</p>
            <p className="break-all text-3xl font-bold">{link}</p>
          </div>
          <p className="text-2xl">{t("share.posterId", { id: slug })}</p>
          <p className="text-xl font-semibold">HisaabKitaab</p>
        </div>
      )}
    </>
  );
}
