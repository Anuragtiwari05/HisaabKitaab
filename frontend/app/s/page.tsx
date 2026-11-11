// s/page.tsx
// Job of this file: the customer shop of ONE shop, at /s/<shop id>/. A static website cannot
// have a page per Shop ID, so the server (FastAPI) answers every /s/<anything> address with this
// one page, and ShopView reads the Shop ID from the address bar and asks the API for that shop.

import ShopView from "@/components/shop/ShopView";

export default function ShopPage() {
  return <ShopView />;
}
