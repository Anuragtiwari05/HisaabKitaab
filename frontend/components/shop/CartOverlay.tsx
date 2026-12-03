"use client";

// shop/CartOverlay.tsx
// Job of this file: the cart as a panel on top of the page.
//   Phones  : a sheet that slides up from the bottom and fills most of the screen.
//   Computers: a drawer that slides in from the right.
// So the products get the full width of the screen, and the cart is one tap away.
// Esc, the close button or a tap outside closes it, and the page behind does not scroll.

import { useEffect, useRef } from "react";
import type { ReactNode } from "react";
import { useI18n } from "@/lib/i18n";
import { CloseIcon } from "../Icons";

export default function CartOverlay({ onClose, children }: { onClose: () => void; children: ReactNode }) {
  const { t } = useI18n();
  const closeRef = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    closeRef.current?.focus();
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    const previous = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => {
      window.removeEventListener("keydown", onKey);
      document.body.style.overflow = previous;
    };
  }, [onClose]);

  return (
    <div className="anim-fade fixed inset-0 z-50 flex items-end bg-black/40 lg:items-stretch lg:justify-end" onClick={onClose}>
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="cart-dialog-heading"
        onClick={(event) => event.stopPropagation()}
        className="cart-panel relative flex max-h-[88dvh] w-full flex-col overflow-hidden rounded-t-[1.75rem] bg-surface pb-[env(safe-area-inset-bottom)] lg:max-h-none lg:w-[26rem] lg:rounded-l-2xl lg:rounded-tr-none lg:pb-0"
      >
        <button
          ref={closeRef}
          type="button"
          onClick={onClose}
          aria-label={t("shop.closeCart")}
          className="absolute right-2 top-2 z-10 flex size-11 items-center justify-center rounded-lg hover:bg-canvas"
        >
          <CloseIcon width={22} height={22} />
        </button>
        {children}
      </div>
    </div>
  );
}
