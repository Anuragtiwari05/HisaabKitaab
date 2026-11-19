"use client";

// products/StockStepper.tsx
// Job of this file: the [-] number [+] box for a stock count, used in the setup guide and on the
// Products page. The number can also be typed. It never goes below 0.
//   value null    = the shop does not count this product ("Not counted"). The "Don't track stock"
//                   switch is ticked then, and the number box is greyed out.
//   Un-ticking the switch starts counting at 0 on the screen only: nothing is sent to the server
//   (so the product is not marked sold out by accident) until the number is changed.
// It is a controlled box: the parent keeps the value and gets onChange(number | null).

import { Minus, Plus } from "lucide-react";
import { useState } from "react";
import { useI18n } from "@/lib/i18n";

const MAX_STOCK = 1_000_000;

const stepButton =
  "flex shrink-0 items-center justify-center rounded-md border border-line-strong bg-surface hover:border-brand hover:bg-brand-soft disabled:cursor-not-allowed disabled:opacity-40 disabled:hover:border-line-strong disabled:hover:bg-surface";

export default function StockStepper({
  value,
  onChange,
  label,
  big = false,
}: {
  /** The stock count, or null when the product is not counted. */
  value: number | null;
  onChange: (value: number | null) => void;
  /** Read out by screen readers, for example "Stock quantity: Chips". */
  label: string;
  /** Larger buttons (the setup guide). */
  big?: boolean;
}) {
  const { t } = useI18n();
  // True after "Don't track stock" was un-ticked and before a number was chosen
  const [armed, setArmed] = useState(false);
  // What is typed in the box while it has focus (null: show the real value)
  const [draft, setDraft] = useState<string | null>(null);

  const tracking = value !== null || armed;
  const count = value ?? 0;

  const set = (next: number) => {
    setDraft(null);
    onChange(Math.min(MAX_STOCK, Math.max(0, next)));
  };

  const toggleTracking = (track: boolean) => {
    setDraft(null);
    if (track) {
      setArmed(true);
    } else {
      setArmed(false);
      if (value !== null) onChange(null);
    }
  };

  const onType = (text: string) => {
    if (!/^\d*$/.test(text)) return; // digits only, so it can never go below 0
    setDraft(text);
    if (text !== "") onChange(Math.min(MAX_STOCK, Number(text)));
  };

  const size = big ? "size-14" : "size-12";
  const boxSize = big ? "min-h-14 w-24 text-2xl" : "min-h-12 w-20 text-lg";

  return (
    <div>
      <div role="group" aria-label={label} className="flex items-center gap-2">
        <button type="button" disabled={!tracking || count <= 0} onClick={() => set(count - 1)} aria-label={t("stock.less")} className={`${stepButton} ${size}`}>
          <Minus size={big ? 24 : 18} aria-hidden="true" />
        </button>
        <input
          type="text"
          inputMode="numeric"
          disabled={!tracking}
          value={tracking ? (draft ?? String(count)) : ""}
          placeholder={tracking ? undefined : "–"}
          onChange={(event) => onType(event.target.value)}
          onBlur={() => setDraft(null)}
          aria-label={label}
          className={`${boxSize} rounded-md border border-line-strong bg-surface px-1 text-center font-bold tabular-nums disabled:bg-subtle disabled:text-muted`}
        />
        <button type="button" onClick={() => set(count + 1)} aria-label={t("stock.more")} className={`${stepButton} ${size}`}>
          <Plus size={big ? 24 : 18} aria-hidden="true" />
        </button>
      </div>
      <label className="mt-1 inline-flex min-h-8 cursor-pointer items-center gap-2 text-sm text-muted">
        <input type="checkbox" checked={!tracking} onChange={(event) => toggleTracking(!event.target.checked)} className="size-4 accent-brand" />
        {t("stock.dontTrack")}
      </label>
    </div>
  );
}
