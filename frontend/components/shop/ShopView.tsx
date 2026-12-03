"use client";

// shop/ShopView.tsx
// Job of this file: the whole customer shop of ONE shop (the page /s/<shop id>/). It owns the
// three screens and the shared state:
//   shop      yellow header (search, language, shop login, cart), offer banners,
//             "Shop by category" tiles, sticky category navigation, product cards, and the cart
//   checkout  the form and the order summary
//   thanks    the "Thank you" screen after the order was saved
// The cart itself lives in lib/cart.ts (saved in the browser). Prices always
// come from the shop (the server), never from the saved cart.
// The cart is a bottom sheet on phones (opened from the orange bar) and a
// drawer from the right on computers (opened from the cart button).
// All the texts are translated (English, Hindi, Marathi) with the same system as the admin pages.
// The Shop ID comes from the address bar (lib/shop-slug.ts). A Shop ID with no shop shows the
// "Shop not found" page; a shop that opens is remembered (lib/recent-shops.ts) for next time.

import Link from "next/link";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { ApiError, getShopCatalogue } from "@/lib/api";
import { cart, useCart } from "@/lib/cart";
import { formatRupees } from "@/lib/format";
import { useI18n } from "@/lib/i18n";
import type { Named } from "@/lib/names";
import { forgetShop, rememberShop } from "@/lib/recent-shops";
import { filterCategories } from "@/lib/shop-search";
import { useShopSlug } from "@/lib/shop-slug";
import type { CheckoutDetails, PlacedOrder } from "@/lib/types";
import { useAsync } from "@/lib/useAsync";
import { BasketIcon, CloseIcon, NoResultsIcon } from "../Icons";
import CartOverlay from "./CartOverlay";
import CartPanel, { cartCount, cartTotal, EmptyArt, type CartItem } from "./CartPanel";
import CategoryTiles from "./CategoryTiles";
import { CategoryChips, CategoryRail } from "./CategoryNav";
import CheckoutView from "./CheckoutView";
import { Reveal } from "../motion";
import OfferBanners from "./OfferBanners";
import { Button, PageContainer } from "../layout";
import ProductList, { ProductSkeletons } from "./ProductList";
import ShopHeader from "./ShopHeader";
import ShopNotFound from "./ShopNotFound";
import ThanksView from "./ThanksView";

type View = "shop" | "checkout" | "thanks";

// Never answers: used while the Shop ID is not known yet (the very first paint)
const WAIT_FOR_SLUG = new Promise<never>(() => {});

export default function ShopView() {
  const { t, lang } = useI18n();
  const slug = useShopSlug();
  const loadCatalogue = useCallback(() => (slug ? getShopCatalogue(slug) : WAIT_FOR_SLUG), [slug]);
  const { data, error, loading, reload } = useAsync(loadCatalogue);
  const lines = useCart();
  const [query, setQuery] = useState("");
  const [view, setView] = useState<View>("shop");
  const [cartOpen, setCartOpen] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [placed, setPlaced] = useState<{ order: PlacedOrder; name: string } | null>(null);
  const [activeId, setActiveId] = useState<number | null>(null);
  // While the page scrolls by itself (after a category click), ignore scroll updates
  const lockUntil = useRef(0);
  const viewRef = useRef<View>("shop");

  const shopName = data?.shop.name ?? "";

  useEffect(() => {
    viewRef.current = view;
  }, [view]);

  // Tell the browser (and screen readers) which language the page is in
  useEffect(() => {
    document.documentElement.lang = lang;
  }, [lang]);

  useEffect(() => {
    if (shopName) document.title = `${shopName} | Order online`;
  }, [shopName]);

  // A shop that opened is remembered for next time; a Shop ID that does not exist is forgotten
  const missing = error instanceof ApiError && error.code === "notFound";
  useEffect(() => {
    if (data) rememberShop({ slug: data.shop.slug, name: data.shop.name });
  }, [data]);
  useEffect(() => {
    if (missing && slug) forgetShop(slug);
  }, [missing, slug]);

  // ----- Products, cart items and totals -----
  const productsById = useMemo(
    () => new Map((data?.categories ?? []).flatMap((category) => category.products.map((product) => [product.id, product] as const))),
    [data],
  );
  const items: CartItem[] = useMemo(
    () =>
      lines.flatMap((line) => {
        const product = productsById.get(line.id);
        return product && product.is_available ? [{ product, qty: line.qty }] : [];
      }),
    [lines, productsById],
  );
  const itemCount = data ? cartCount(items) : lines.reduce((sum, line) => sum + line.qty, 0);
  const total = cartTotal(items);
  // The one free delivery amount (from FREE_DELIVERY_ABOVE on the server). 0 means no offer.
  const freeDeliveryAbove = data?.free_delivery_above ?? 0;
  // Product names by id, so the Thank you screen can show them in the chosen language
  const namesById = useMemo(() => new Map<number, Named>([...productsById].map(([id, product]) => [id, product])), [productsById]);

  // An item that is no longer sold (or is out of stock) leaves the cart, and the customer is told
  useEffect(() => {
    if (!data) return;
    const gone = lines.filter((line) => {
      const product = productsById.get(line.id);
      return !product || !product.is_available;
    });
    if (gone.length === 0) return;
    cart.removeMany(gone.map((line) => line.id));
    if (viewRef.current !== "checkout") {
      const names = gone.map((line) => line.name || t("shop.anItem")).join(", ");
      setNotice(t("shop.removedNotice", { names }));
    }
  }, [data, lines, productsById, t]);

  // ----- Search and categories -----
  const searching = query.trim() !== "";
  const categories = useMemo(() => filterCategories(data?.categories ?? [], query), [data, query]);
  const currentId = categories.some((category) => category.id === activeId) ? activeId : (categories[0]?.id ?? null);

  const selectCategory = useCallback((id: number) => {
    const section = document.getElementById(`cat-${id}`);
    if (!section) return;
    setActiveId(id);
    lockUntil.current = Date.now() + 900;
    const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    section.scrollIntoView({ behavior: reduceMotion ? "auto" : "smooth", block: "start" });
  }, []);

  // Highlight the category that is on screen while the page scrolls
  const categoryKey = categories.map((category) => category.id).join(",");
  useEffect(() => {
    if (view !== "shop" || !categoryKey) return;
    const ids = categoryKey.split(",").map(Number);
    let frame = 0;
    const update = () => {
      frame = 0;
      if (Date.now() < lockUntil.current) return;
      // A section counts as "current" once its top has passed this line from the top of the screen
      // (on phones the search bar and the category row are stuck at the top, about 125px)
      const line = window.innerWidth >= 1024 ? 90 : 160;
      let current = ids[0];
      for (const id of ids) {
        const section = document.getElementById(`cat-${id}`);
        if (section && section.getBoundingClientRect().top - line <= 0) current = id;
      }
      const atBottom = window.innerHeight + window.scrollY >= document.documentElement.scrollHeight - 4;
      if (atBottom) current = ids[ids.length - 1];
      setActiveId(current);
    };
    const onScroll = () => {
      if (!frame) frame = requestAnimationFrame(update);
    };
    window.addEventListener("scroll", onScroll, { passive: true });
    window.addEventListener("resize", onScroll);
    update();
    return () => {
      window.removeEventListener("scroll", onScroll);
      window.removeEventListener("resize", onScroll);
      if (frame) cancelAnimationFrame(frame);
    };
  }, [categoryKey, view]);

  // ----- Moving between the three screens (the browser Back button goes back to the shop) -----
  useEffect(() => {
    const onPop = () => {
      if (viewRef.current !== "shop") setView("shop");
    };
    window.addEventListener("popstate", onPop);
    return () => window.removeEventListener("popstate", onPop);
  }, []);

  const closeCart = useCallback(() => setCartOpen(false), []);

  const openCheckout = () => {
    if (items.length === 0) return;
    setCartOpen(false);
    window.history.pushState({ hkView: "checkout" }, "");
    setView("checkout");
  };

  const leaveCheckout = () => {
    if (window.history.state?.hkView === "checkout") window.history.back();
    else setView("shop");
  };

  // The server said the cart changed: reload the prices (the effect above then removes items that are gone)
  const handleChanges = () => reload();

  const handlePlaced = (order: PlacedOrder, details: CheckoutDetails) => {
    cart.clear();
    setPlaced({ order, name: details.name });
    setView("thanks");
    // Open WhatsApp. If the browser blocks this, the Thank you screen has a button.
    window.open(order.whatsapp_url, "_blank", "noopener,noreferrer");
  };

  const inShop = view === "shop";
  const browsing = inShop && data && data.categories.length > 0;

  if (missing) return <ShopNotFound slug={slug} />;

  return (
    <div className={`min-h-dvh ${inShop ? "pb-24 lg:pb-0" : ""}`}>
      <ShopHeader
        slug={slug}
        shopName={shopName}
        itemCount={itemCount}
        showSearch={Boolean(browsing)}
        query={query}
        onQuery={setQuery}
        onCart={() => setCartOpen(true)}
        isHome={inShop}
        hasHero={Boolean(browsing && !searching)}
      />

      {/* ---------- Checkout and Thank you ---------- */}
      {view === "checkout" && (
        <CheckoutView slug={slug} items={items} freeDeliveryAbove={freeDeliveryAbove} refreshing={loading} onBack={leaveCheckout} onChangesFound={handleChanges} onPlaced={handlePlaced} />
      )}
      {view === "thanks" && placed && (
        <ThanksView order={placed.order} customerName={placed.name} namesById={namesById} onContinue={() => setView("shop")} />
      )}

      {/* ---------- Shop ---------- */}
      {inShop && (
        <>
          {/* Banners and category tiles are for browsing; a search shows only the results */}
          {browsing && !searching && (
            <div className="border-b border-line bg-cream pb-6">
              <PageContainer size="full" flush className="pt-5">
                <Reveal className="relative isolate grid overflow-hidden rounded-xl bg-sidebar text-cream md:grid-cols-[1fr_32%]">
                  <div className="min-w-0 px-6 py-8 sm:px-10 sm:py-12">
                    <h1 className="break-words text-display font-black leading-[1.02]">{shopName || t("shop.defaultName")}</h1>
                    <p className="editorial-note mt-4"><span className="editorial-tag box-decoration-clone">{t("shop.tagline")}</span></p>
                  </div>
                  <div className="relative h-28 overflow-hidden bg-primary md:h-auto">
                    {/* eslint-disable-next-line @next/next/no-img-element -- static export */}
                    <img src="/images/categories/vegetables.webp" alt="" fetchPriority="high" className="absolute inset-0 size-full object-cover" />
                  </div>
                </Reveal>
              </PageContainer>
              <OfferBanners freeDeliveryAbove={freeDeliveryAbove} />
              <CategoryTiles categories={categories} onSelect={selectCategory} />
            </div>
          )}

          {/* The category row sticks under the search bar on phones */}
          {browsing && categories.length > 0 && (
            <CategoryChips categories={categories} activeId={currentId} onSelect={selectCategory} />
          )}

          <PageContainer size="full" className="grid items-start gap-6 lg:grid-cols-[14rem_minmax(0,1fr)] xl:grid-cols-[14rem_minmax(0,1fr)_22rem]">
            {/* Left: slim category rail (wide screens) */}
            <div className="hidden lg:block">
              {browsing && categories.length > 0 && <CategoryRail categories={categories} activeId={currentId} onSelect={selectCategory} />}
            </div>

            {/* Right: products */}
            <main className="min-w-0">
              {notice && (
                <div role="status" className="mb-4 flex items-start justify-between gap-3 rounded-xl border border-warn/40 bg-warn-soft px-4 py-3 text-warn">
                  <p>{notice}</p>
                  <button
                    type="button"
                    onClick={() => setNotice(null)}
                    aria-label={t("shop.dismiss")}
                    className="flex size-11 shrink-0 items-center justify-center rounded-lg hover:bg-warn/10"
                  >
                    <CloseIcon width={18} height={18} />
                  </button>
                </div>
              )}

              {!data && !error && <ProductSkeletons />}

              {error !== undefined && !data && (
                <div role="alert" className="rounded-xl border border-credit/40 bg-credit-soft px-4 py-6 text-center text-credit">
                  <p className="font-semibold">{t("shop.loadFailed")}</p>
                  <p>{t("shop.loadFailedText")}</p>
                  <button
                    type="button"
                    onClick={reload}
                    className="mt-3 min-h-11 rounded-lg border border-credit/50 bg-surface px-4 font-semibold text-credit hover:bg-credit-soft"
                  >
                    {t("shop.tryAgain")}
                  </button>
                </div>
              )}

              {data && data.categories.length === 0 && (
                <div className="rounded-lg border border-line bg-surface px-6 py-8 text-center shadow-card">
                  <EmptyArt Icon={BasketIcon} />
                  <p className="mt-4 text-lg font-semibold">{t("shop.setupTitle")}</p>
                  <p className="text-muted">{t("shop.setupText")}</p>
                </div>
              )}

              {data && data.categories.length > 0 && categories.length === 0 && (
                <div className="rounded-lg border border-line bg-surface px-6 py-8 text-center shadow-card">
                  <EmptyArt Icon={NoResultsIcon} />
                  <p className="mt-4 text-lg font-semibold">{t("shop.noResults", { query: query.trim() })}</p>
                  <p className="text-muted">{t("shop.noResultsText")}</p>
                  <button
                    type="button"
                    onClick={() => setQuery("")}
                    className="mt-4 min-h-11 rounded-lg border border-line-strong bg-surface px-4 font-semibold hover:border-leaf hover:bg-leaf-light"
                  >
                    {t("shop.clearSearch")}
                  </button>
                </div>
              )}

              {data && categories.length > 0 && <ProductList categories={categories} lines={lines} />}
            </main>

            {/* Right (from 1280px): the cart stays in view next to the products, like a quick-commerce app */}
            <aside aria-label={t("shop.yourCart")} className="hidden xl:block">
              <div className="sticky top-4 flex max-h-[calc(100dvh-2rem)] flex-col overflow-hidden rounded-lg border border-line bg-surface shadow-card">
                <CartPanel items={items} freeDeliveryAbove={freeDeliveryAbove} onCheckout={openCheckout} headingId="cart-side-heading" />
              </div>
            </aside>
          </PageContainer>

          {/* The footer: the photo credits page (the pictures are credited there) and, when needed, the Pexels credit.
              The shopkeeper login is in the navbar. */}
          <PageContainer as="footer" size="full" flush className="flex flex-wrap items-center gap-x-6 pb-6 text-sm text-muted">
            <Link href="/credits/" className="inline-flex min-h-11 items-center underline hover:text-ink">
              {t("shop.photoCredits")}
            </Link>
            {data?.pexels_credit && (
              <a href="https://www.pexels.com" target="_blank" rel="noopener noreferrer" className="inline-flex min-h-11 items-center underline hover:text-ink">
                {t("shop.photosBy")}
              </a>
            )}
          </PageContainer>

          {/* Phones: the orange bar at the bottom opens the cart sheet */}
          {data && itemCount > 0 && !cartOpen && (
            <div className="anim-sheet fixed inset-x-0 bottom-0 z-40 bg-surface p-3 pb-[max(0.75rem,env(safe-area-inset-bottom))] shadow-sheet lg:hidden">
              <Button
                onClick={() => setCartOpen(true)}
                className="min-h-12 w-full !justify-between text-start"
              >
                <span>
                  {itemCount === 1 ? t("shop.itemOne") : t("shop.itemsCount", { count: itemCount })} · {formatRupees(total)}
                </span>
                <span>{t("shop.viewCart")}</span>
              </Button>
            </div>
          )}
        </>
      )}

      {/* The cart: a sheet on phones, a drawer on computers */}
      {cartOpen && (
        <CartOverlay onClose={closeCart}>
          <CartPanel items={items} freeDeliveryAbove={freeDeliveryAbove} onCheckout={openCheckout} headingId="cart-dialog-heading" />
        </CartOverlay>
      )}
    </div>
  );
}
