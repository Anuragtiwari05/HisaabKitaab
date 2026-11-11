"use client";

// owner/RecoveryCodes.tsx
// Job of this file: shows the one-time recovery codes after sign up and after "Make new codes"
// in Settings. The codes are shown ONCE (the server keeps only hashes), so this block gives
// the owner two ways to keep them: Copy all and Download as a .txt file. The file holds the
// shop name, the Shop ID and the codes, never the password.

import { useState } from "react";
import { useI18n } from "@/lib/i18n";
import { CheckIcon, CopyIcon, DownloadIcon } from "../Icons";

export default function RecoveryCodes({ codes, shopName, shopId }: { codes: string[]; shopName: string; shopId: string }) {
  const { t } = useI18n();
  const [message, setMessage] = useState<string | null>(null);

  const text = codes.join("\n");

  const copyAll = async () => {
    try {
      await navigator.clipboard.writeText(text);
      setMessage(t("recovery.copied"));
    } catch {
      // Clipboard blocked: select the codes so the owner can copy them by hand
      const box = document.getElementById("recovery-code-list");
      if (box) {
        const range = document.createRange();
        range.selectNodeContents(box);
        const selection = window.getSelection();
        selection?.removeAllRanges();
        selection?.addRange(range);
      }
      setMessage(t("recovery.copyFailed"));
    }
  };

  const download = () => {
    const file = [
      t("recovery.fileTitle"),
      t("recovery.fileShop", { shop: shopName }),
      t("recovery.fileId", { id: shopId }),
      "",
      ...codes,
      "",
      t("recovery.fileNote"),
      "",
    ].join("\n");
    const url = URL.createObjectURL(new Blob([file], { type: "text/plain;charset=utf-8" }));
    const link = document.createElement("a");
    link.href = url;
    link.download = `hisaabkitaab-recovery-${shopId}.txt`;
    document.body.appendChild(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(url);
  };

  const button =
    "inline-flex min-h-11 items-center justify-center gap-2 rounded-md border border-line-strong bg-surface px-4 font-semibold hover:border-brand hover:bg-brand-soft";

  return (
    <div>
      <p className="rounded-md border border-warn/40 bg-warn-soft px-3 py-2 text-warn">{t("recovery.warning")}</p>

      <ul
        id="recovery-code-list"
        aria-label={t("recovery.listLabel")}
        className="my-4 grid grid-cols-1 gap-2 min-[400px]:grid-cols-2"
      >
        {codes.map((code) => (
          <li key={code} className="rounded-md border border-line-strong bg-canvas px-3 py-2 text-center font-mono text-lg font-semibold tracking-wider">
            {code}
          </li>
        ))}
      </ul>

      <div className="flex flex-wrap gap-2">
        <button type="button" onClick={copyAll} className={button}>
          <CopyIcon width={18} height={18} />
          {t("recovery.copy")}
        </button>
        <button type="button" onClick={download} className={button}>
          <DownloadIcon width={18} height={18} />
          {t("recovery.download")}
        </button>
      </div>
      <p role="status" className="mt-2 flex min-h-6 items-center gap-1 text-sm text-muted">
        {message && message === t("recovery.copied") && <CheckIcon width={16} height={16} className="text-payment" />}
        {message}
      </p>
    </div>
  );
}
