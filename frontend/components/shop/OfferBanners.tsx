"use client";

// shop/OfferBanners.tsx
// Job of this file: the strip of offer banners under the header.
//   Wide screens (tablet and up): all banners side by side.
//   Phones: one banner at a time, with controls to select another offer.
// The banners are flat theme colours with an icon, no photos. The texts come from the
// translation table, so they change with the language. The free delivery amount is
// NOT written here: it comes from FREE_DELIVERY_ABOVE (sent with the catalogue), and
// the delivery banner disappears when the offer is switched off (amount 0).

import { useState } from "react";
import { useI18n, type Key } from "@/lib/i18n";
import { ChatIcon, SproutIcon, TruckIcon } from "../Icons";
import { PageContainer } from "../layout";
import { Reveal, stagger, type RevealFrom } from "../motion";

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
  { title: "shop.bannerFresh", text: "shop.bannerFreshText", style: "bg-surface text-ink border border-line", Icon: SproutIcon },
  { title: "shop.bannerWhatsapp", text: "shop.bannerWhatsappText", style: "bg-sidebar text-cream", Icon: ChatIcon },
];

/** Blocks side by side alternate: left, (middle from the bottom), right. */
function sideFor(position: number, total: number): RevealFrom {
  if (position === 0) return "left";
  if (position === total - 1) return "right";
  return "bottom";
}

function BannerCard({ banner, freeDeliveryAbove }: { banner: Banner; freeDeliveryAbove: number }) {
  const { t } = useI18n();
  return (
    <div className={`flex h-full items-center gap-4 rounded-lg px-4 py-4 shadow-card lg:px-6 lg:py-6 ${banner.style}`}>
      <banner.Icon width={28} height={28} className="shrink-0" />
      <div className="min-w-0">
        <p className="editorial-label mb-1 leading-snug">{t(banner.title, { amount: freeDeliveryAbove })}</p>
        <p className="text-sm lg:text-base">{t(banner.text)}</p>
      </div>
    </div>
  );
}

export default function OfferBanners({ freeDeliveryAbove }: { freeDeliveryAbove: number }) {
  const { t } = useI18n();
  const [index, setIndex] = useState(0);

  // No free delivery offer (amount 0) means no delivery banner
  const banners = BANNERS.filter((banner) => !banner.delivery || freeDeliveryAbove > 0);
  const current = index % banners.length;

  return (
    <PageContainer as="section" size="full" flush className="pt-6" aria-label={t("shop.offers")}>
      {/* Phones: one at a time */}
      <div className="md:hidden">
        <div className="-m-1 overflow-hidden rounded-lg p-1">
          <div className="flex">
            {banners.map((banner, position) => (
              <div
                key={banner.title}
                className={position === current ? "anim-pop w-full" : "hidden"}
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
              className="flex size-11 items-center justify-center"
            >
              <span className={`block h-2 rounded-full ${position === current ? "w-5 bg-primary-dark" : "w-2 bg-line-strong"}`} />
            </button>
          ))}
        </div>
      </div>

      {/* Tablets and computers: side by side */}
      <div className={`hidden gap-3 md:grid ${banners.length === 3 ? "md:grid-cols-[1.25fr_1fr_1fr]" : "md:grid-cols-2"}`}>
        {banners.map((banner, position) => (
          // Side by side: the first slides in from the left, the last from the right, the middle rises
          <Reveal key={banner.title} from={sideFor(position, banners.length)} delay={stagger(position)}>
            <BannerCard banner={banner} freeDeliveryAbove={freeDeliveryAbove} />
          </Reveal>
        ))}
      </div>
    </PageContainer>
  );
}
