"use client";

// shop/OfferBanners.tsx
// Job of this file: the strip of offer banners under the header.
//   Wide screens (tablet and up): all banners side by side.
//   Phones: one banner at a time that rotates by itself every 4 seconds, with
//           dots to pick one. The rotation pauses while a finger or the mouse is
//           on it, and does not run at all for people who asked for less motion.
// The banners are flat theme colours with an icon, no photos. The texts come from the
// translation table, so they change with the language. The free delivery amount is
// NOT written here: it comes from FREE_DELIVERY_ABOVE (sent with the catalogue), and
// the delivery banner disappears when the offer is switched off (amount 0).

import { useEffect, useState } from "react";
import { useI18n, type Key } from "@/lib/i18n";
import { ChatIcon, SproutIcon, TruckIcon } from "../Icons";

interface Banner {
  /** Translation keys of the two lines. */
  title: Key;
  text: Key;
  /** Colours of the banner (all from the theme tokens, dark text on yellow, white on green). */
  style: string;
  Icon: typeof TruckIcon;
  /** True for the free delivery banner (it needs the amount). */
  delivery?: boolean;
}

const BANNERS: Banner[] = [
  { title: "shop.bannerDelivery", text: "shop.bannerDeliveryText", style: "bg-primary text-on-primary", Icon: TruckIcon, delivery: true },
  { title: "shop.bannerFresh", text: "shop.bannerFreshText", style: "bg-yellow-light text-ink border border-line", Icon: SproutIcon },
  { title: "shop.bannerWhatsapp", text: "shop.bannerWhatsappText", style: "bg-action text-white", Icon: ChatIcon },
];

const ROTATE_MS = 4000;

function BannerCard({ banner, freeDeliveryAbove }: { banner: Banner; freeDeliveryAbove: number }) {
  const { t } = useI18n();
  return (
    <div className={`flex h-full items-center gap-3 rounded-xl px-4 py-3 ${banner.style}`}>
      <banner.Icon width={32} height={32} className="shrink-0" />
      <div className="min-w-0">
        <p className="font-bold leading-snug">{t(banner.title, { amount: freeDeliveryAbove })}</p>
        <p className="text-sm">{t(banner.text)}</p>
      </div>
    </div>
  );
}

export default function OfferBanners({ freeDeliveryAbove }: { freeDeliveryAbove: number }) {
  const { t } = useI18n();
  const [index, setIndex] = useState(0);
  const [paused, setPaused] = useState(false);

  // No free delivery offer (amount 0) means no delivery banner
  const banners = BANNERS.filter((banner) => !banner.delivery || freeDeliveryAbove > 0);
  const current = index % banners.length;

  // Rotate on phones. People who prefer less motion get no automatic rotation.
  useEffect(() => {
    if (paused || window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    const timer = setInterval(() => setIndex((value) => (value + 1) % banners.length), ROTATE_MS);
    return () => clearInterval(timer);
  }, [paused, banners.length]);

  return (
    <section aria-label={t("shop.offers")} className="mx-auto max-w-7xl px-4 pt-4">
      {/* Phones: one at a time */}
      <div
        className="md:hidden"
        onPointerEnter={() => setPaused(true)}
        onPointerLeave={() => setPaused(false)}
        onFocus={() => setPaused(true)}
        onBlur={() => setPaused(false)}
      >
        <div className="overflow-hidden rounded-xl">
          <div className="banner-track" style={{ transform: `translateX(-${current * 100}%)` }}>
            {banners.map((banner, position) => (
              <div
                key={banner.title}
                className="w-full shrink-0"
                aria-hidden={position !== current}
                role="group"
                aria-label={t("shop.offerOf", { n: position + 1, total: banners.length })}
              >
                <BannerCard banner={banner} freeDeliveryAbove={freeDeliveryAbove} />
              </div>
            ))}
          </div>
        </div>
        <div className="mt-2 flex justify-center gap-1">
          {banners.map((banner, position) => (
            <button
              key={banner.title}
              type="button"
              onClick={() => setIndex(position)}
              aria-label={t("shop.showOffer", { n: position + 1 })}
              aria-current={position === current ? "true" : undefined}
              className="flex size-6 items-center justify-center"
            >
              <span className={`block h-2 rounded-full ${position === current ? "w-5 bg-primary-dark" : "w-2 bg-line-strong"}`} />
            </button>
          ))}
        </div>
      </div>

      {/* Tablets and computers: side by side */}
      <div className={`hidden gap-3 md:grid ${banners.length === 3 ? "md:grid-cols-3" : "md:grid-cols-2"}`}>
        {banners.map((banner) => (
          <BannerCard key={banner.title} banner={banner} freeDeliveryAbove={freeDeliveryAbove} />
        ))}
      </div>
    </section>
  );
}
