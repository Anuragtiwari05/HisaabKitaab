"use client";

// setup/ShareStep.tsx
// Job of this file: step 3 of the setup guide. It shows the shop link with a Copy button and a QR code
// (made in the browser with the `qrcode` package), and one big "Go to dashboard" button.
// More ways to share (PNG, poster, WhatsApp) are on the Share page of the owner panel.

import Link from "next/link";
import QRCode from "qrcode";
import { useEffect, useState } from "react";
import { useI18n } from "@/lib/i18n";
import { CheckIcon, CopyIcon } from "../Icons";
import { plainButton, primaryButton } from "../products/shared";

export default function ShareStep({ slug, onBack }: { slug: string; onBack: () => void }) {
  const { t } = useI18n();
  const [qrUrl, setQrUrl] = useState<string | null>(null);
  const [qrFailed, setQrFailed] = useState(false);
  const [message, setMessage] = useState<string | null>(null);

  // The address customers open (this page only exists in the browser, so window is there)
  const link = `${window.location.origin}/s/${slug}/`;

  useEffect(() => {
    let cancelled = false;
    QRCode.toDataURL(link, { errorCorrectionLevel: "Q", margin: 2, width: 512, color: { dark: "#111111", light: "#ffffff" } })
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
    try {
      await navigator.clipboard.writeText(link);
      setMessage(t("share.copied"));
    } catch {
      setMessage(t("share.copyFailed"));
    }
  };

  return (
    <div>
      <h2 className="text-xl font-bold">{t("setup.share.title")}</h2>
      <p className="mt-1 text-muted">{t("setup.share.text")}</p>

      <div className="mx-auto mt-4 flex aspect-square w-full max-w-60 items-center justify-center rounded-md border border-line bg-white">
        {qrUrl && (
          // eslint-disable-next-line @next/next/no-img-element -- a data address made in the browser
          <img src={qrUrl} alt={t("share.qrAlt")} className="size-full" />
        )}
        {!qrUrl && qrFailed && <p role="alert" className="p-4 text-center text-credit">{t("share.qrFailed")}</p>}
      </div>

      <label htmlFor="setup-link" className="mb-1 mt-4 block font-medium">
        {t("share.linkLabel")}
      </label>
      <div className="flex gap-2">
        <input
          id="setup-link"
          readOnly
          value={link}
          onFocus={(event) => event.target.select()}
          className="min-h-12 min-w-0 flex-1 rounded-md border border-line-strong bg-canvas px-3"
        />
        <button type="button" onClick={copy} className={`${plainButton} min-h-12 shrink-0`}>
          <CopyIcon width={18} height={18} />
          {t("share.copy")}
        </button>
      </div>
      <p role="status" className="mt-1 flex min-h-6 items-center gap-1 text-sm text-muted">
        {message === t("share.copied") && <CheckIcon width={16} height={16} className="text-payment" />}
        {message}
      </p>

      <Link href="/admin/dashboard/" className={`${primaryButton} mt-4 min-h-12 w-full text-lg`}>
        {t("setup.dashboard")}
      </Link>
      <button type="button" onClick={onBack} className="mt-2 inline-flex min-h-11 items-center font-medium text-muted hover:text-ink hover:underline">
        {t("setup.back")}
      </button>
    </div>
  );
}
