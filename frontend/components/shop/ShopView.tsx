"use client";

// shop/ShopView.tsx
// Job of this file: the whole customer shop (the home page "/"). It owns the
// three screens and the shared state:
//   shop      header, search, category navigation, products and the cart
//   checkout  the form and the order summary
//   thanks    the "Thank you" screen after the order was saved
// The cart itself lives in lib/cart.ts (saved in the browser). Prices always
// come from the shop (the server), never from the saved cart.

import Link from "next/link";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { getShopCatalogue } from "@/lib/api";
import { cart, useCart } from "@/lib/cart";
import { formatRupees } from "@/lib/format";
import { filterCategories } from "@/lib/shop-search";
import type { CheckoutDetails, PlacedOrder } from "@/lib/types";
import { useAsync } from "@/lib/useAsync";
import { CartIcon, CloseIcon, SearchIcon } from "../Icons";
import { Skeleton } from "../ui";
import CartPanel, { cartCount, cartTotal, type CartItem } from "./CartPanel";
import { CategoryChips, CategorySidebar } from "./CategoryNav";
import CheckoutView from "./CheckoutView";
import ProductList from "./ProductList";
import ThanksView from "./ThanksView";

type View = "shop" | "checkout" | "thanks";

const TAGLINE = "Fresh groceries from your neighbourhood kirana. Order on WhatsApp.";

export default function ShopView() {
  const { data, error, loading, reload } = useAsync(getShopCatalogue);
  const lines = useCart();
  const [query, setQuery] = useState("");
  const [view, setView] = useState<View>("shop");
  const [sheetOpen, setSheetOpen] = useState(false);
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

  // This page is always English, whatever language the shopkeeper chose in the admin pages
  useEffect(() => {
    document.documentElement.lang = "en";
  }, []);

  useEffect(() => {
    if (shopName) document.title = `${shopName} | Order online`;
  }, [shopName]);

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
      const names = gone.map((line) => line.name || "An item").join(", ");
      setNotice(`${names} ${gone.length === 1 ? "is" : "are"} no longer available, so ${gone.length === 1 ? "it was" : "they were"} removed from your cart.`);
    }
  }, [data, lines, productsById]);

  // ----- Search and categories -----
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
      const line = window.innerWidth >= 1024 ? 90 : 120;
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

  // ----- The cart sheet on phones: Esc closes it, and the page behind does not scroll -----
  useEffect(() => {
    if (!sheetOpen) return;
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") setSheetOpen(false);
    };
    window.addEventListener("keydown", onKey);
    const previous = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => {
      window.removeEventListener("keydown", onKey);
      document.body.style.overflow = previous;
    };
  }, [sheetOpen]);

  // ----- Moving between the three screens (the browser Back button goes back to the shop) -----
  useEffect(() => {
    const onPop = () => {
      if (viewRef.current !== "shop") setView("shop");
    };
    window.addEventListener("popstate", onPop);
    return () => window.removeEventListener("popstate", onPop);
  }, []);

  const openCheckout = () => {
    if (items.length === 0) return;
    setSheetOpen(false);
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

  const openCart = () => {
    if (window.innerWidth >= 1024) {
      document.getElementById("cart-heading")?.focus();
    } else {
      setSheetOpen(true);
    }
  };

  const inShop = view === "shop";

  return (
    <div className={`min-h-dvh ${inShop ? "pb-24 lg:pb-0" : ""}`}>
      {/* ---------- Header ---------- */}
      <header className="bg-brand text-white">
        <div className="mx-auto flex max-w-7xl items-center justify-between gap-3 px-4 py-4">
          <div className="min-w-0">
            {inShop ? (
              <h1 className="truncate text-2xl font-bold leading-tight">{shopName || "Our shop"}</h1>
            ) : (
              <p className="truncate text-2xl font-bold leading-tight">{shopName || "Our shop"}</p>
            )}
            <p className="text-white/90">{TAGLINE}</p>
          </div>
          <button
            type="button"
            onClick={openCart}
            aria-label={`Cart, ${itemCount} ${itemCount === 1 ? "item" : "items"}`}
            className="relative flex size-12 shrink-0 items-center justify-center rounded-md border border-white/40 hover:bg-white/10"
          >
            <CartIcon width={26} height={26} />
            {itemCount > 0 && (
              <span className="absolute -right-1.5 -top-1.5 min-w-6 rounded-full bg-credit px-1.5 text-center text-sm font-bold leading-6 text-white">
                {itemCount}
              </span>
            )}
          </button>
        </div>
        {inShop && data && data.categories.length > 0 && (
          <div className="mx-auto max-w-7xl px-4 pb-4">
            <label htmlFor="shop-search" className="sr-only">
              Search items
            </label>
            <div className="relative">
              <SearchIcon width={20} height={20} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-muted" />
              <input
                id="shop-search"
                type="search"
                value={query}
                onChange={(event) => setQuery(event.target.value)}
                placeholder="Search items, for example chawal or daal"
                autoComplete="off"
                className="min-h-12 w-full rounded-md bg-white pl-10 pr-3 text-ink"
              />
            </div>
          </div>
        )}
      </header>

      {/* ---------- Checkout and Thank you ---------- */}
      {view === "checkout" && (
        <CheckoutView items={items} refreshing={loading} onBack={leaveCheckout} onChangesFound={handleChanges} onPlaced={handlePlaced} />
      )}
      {view === "thanks" && placed && (
        <ThanksView order={placed.order} customerName={placed.name} onContinue={() => setView("shop")} />
      )}

      {/* ---------- Shop ---------- */}
      {inShop && (
        <>
          {data && categories.length > 0 && <CategoryChips categories={categories} activeId={currentId} onSelect={selectCategory} />}

          <div className="mx-auto grid max-w-7xl gap-6 px-4 py-5 lg:grid-cols-[250px_minmax(0,1fr)_340px]">
            {/* Left: categories (wide screens) */}
            <div className="hidden lg:block">
              {data && categories.length > 0 && <CategorySidebar categories={categories} activeId={currentId} onSelect={selectCategory} />}
            </div>

            {/* Middle: products */}
            <main className="min-w-0">
              {notice && (
                <div role="status" className="mb-4 flex items-start justify-between gap-3 rounded-md border border-warn/40 bg-warn-soft px-4 py-3 text-warn">
                  <p>{notice}</p>
                  <button
                    type="button"
                    onClick={() => setNotice(null)}
                    aria-label="Dismiss this message"
                    className="flex size-9 shrink-0 items-center justify-center rounded-md hover:bg-warn/10"
                  >
                    <CloseIcon width={18} height={18} />
                  </button>
                </div>
              )}

              {!data && !error && (
                <div role="status" aria-label="Loading the shop" className="space-y-3">
                  <Skeleton className="h-7 w-40" />
                  {Array.from({ length: 6 }, (_, index) => (
                    <Skeleton key={index} className="h-24" />
                  ))}
                </div>
              )}

              {error !== undefined && !data && (
                <div role="alert" className="rounded-md border border-credit/40 bg-credit-soft px-4 py-5 text-center text-credit">
                  <p className="font-semibold">We could not load the shop</p>
                  <p>Please check your internet connection and try again.</p>
                  <button
                    type="button"
                    onClick={reload}
                    className="mt-3 min-h-11 rounded-md border border-credit/50 bg-surface px-4 font-semibold text-credit hover:bg-credit-soft"
                  >
                    Try again
                  </button>
                </div>
              )}

              {data && data.categories.length === 0 && (
                <div className="rounded-md border border-line bg-surface px-6 py-10 text-center">
                  <p className="font-semibold">The shop is being set up</p>
                  <p className="text-muted">Please check back in a little while.</p>
                </div>
              )}

              {data && data.categories.length > 0 && categories.length === 0 && (
                <div className="rounded-md border border-line bg-surface px-6 py-10 text-center">
                  <p className="font-semibold">No items found for &ldquo;{query.trim()}&rdquo;</p>
                  <p className="text-muted">Try another word, for example rice, dal, oil or chips.</p>
                  <button
                    type="button"
                    onClick={() => setQuery("")}
                    className="mt-3 min-h-11 rounded-md border border-line-strong bg-surface px-4 font-semibold hover:border-brand hover:bg-brand-soft"
                  >
                    Clear search
                  </button>
                </div>
              )}

              {data && categories.length > 0 && <ProductList categories={categories} lines={lines} />}
            </main>

            {/* Right: cart (wide screens) */}
            <aside className="hidden lg:block" aria-label="Cart">
              <div className="sticky top-4 flex max-h-[calc(100dvh-2rem)] flex-col rounded-md border border-line bg-surface">
                <CartPanel items={items} onCheckout={openCheckout} headingId="cart-heading" />
              </div>
            </aside>
          </div>

          <footer className="mx-auto max-w-7xl px-4 pb-6 text-muted">
            <Link href="/admin/login/" className="inline-flex min-h-11 items-center underline hover:text-ink">
              Shopkeeper login
            </Link>
          </footer>

          {/* Phones: the bar at the bottom, and the cart sheet it opens */}
          {data && itemCount > 0 && !sheetOpen && (
            <div className="fixed inset-x-0 bottom-0 z-40 border-t border-line bg-surface p-3 pb-[max(0.75rem,env(safe-area-inset-bottom))] lg:hidden">
              <button
                type="button"
                onClick={() => setSheetOpen(true)}
                className="flex min-h-12 w-full items-center justify-between gap-3 rounded-md bg-brand px-4 text-lg font-semibold text-white hover:bg-brand-dark"
              >
                <span>
                  {itemCount} {itemCount === 1 ? "item" : "items"} · {formatRupees(total)}
                </span>
                <span>View cart</span>
              </button>
            </div>
          )}

          {sheetOpen && (
            <div className="fixed inset-0 z-50 flex items-end bg-black/40 lg:hidden" onClick={() => setSheetOpen(false)}>
              <div
                role="dialog"
                aria-modal="true"
                aria-labelledby="cart-sheet-heading"
                onClick={(event) => event.stopPropagation()}
                style={{ animation: "hk-slide-up 0.18s ease-out" }}
                className="relative flex max-h-[88dvh] w-full flex-col overflow-hidden rounded-t-xl bg-surface pb-[env(safe-area-inset-bottom)]"
              >
                <button
                  type="button"
                  autoFocus
                  onClick={() => setSheetOpen(false)}
                  aria-label="Close the cart"
                  className="absolute right-2 top-2 flex size-11 items-center justify-center rounded-md hover:bg-subtle"
                >
                  <CloseIcon width={22} height={22} />
                </button>
                <CartPanel items={items} onCheckout={openCheckout} headingId="cart-sheet-heading" />
              </div>
            </div>
          )}
        </>
      )}
    </div>
  );
}
