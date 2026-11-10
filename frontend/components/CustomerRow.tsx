// CustomerRow.tsx
// Job of this file: one row showing a person, a small line of detail and an
// amount. Used by the Khata list and by the Dashboard lists, so they all look
// the same. If onClick is given the whole row is a button.

import type { ReactNode } from "react";
import { formatRupees } from "@/lib/format";
import { Amount, Avatar } from "./ui";

export default function CustomerRow({
  name,
  detail,
  balance,
  onClick,
}: {
  name: string;
  /** Small gray text under the name. */
  detail: ReactNode;
  balance: number;
  onClick?: () => void;
}) {
  const content = (
    <>
      <Avatar name={name} />
      <span className="min-w-0 flex-1">
        <span className="block truncate text-lg font-semibold">{name}</span>
        <span className="block break-words text-sm text-muted">{detail}</span>
      </span>
      <span className="text-right">
        <Amount value={balance} className="block text-lg" />
        <span className="block text-sm text-muted">{balance > 0 ? "baaki" : balance === 0 ? "clear" : "advance"}</span>
      </span>
    </>
  );

  const base = "flex w-full items-center gap-3 rounded-2xl border border-line bg-surface px-4 py-3 text-left";

  if (!onClick) return <div className={base}>{content}</div>;
  return (
    <button
      type="button"
      onClick={onClick}
      aria-label={`${name}, ${formatRupees(Math.abs(balance))} ${balance > 0 ? "baaki" : "clear"}. Open details`}
      className={`${base} min-h-[72px] hover:border-brand`}
    >
      {content}
    </button>
  );
}
