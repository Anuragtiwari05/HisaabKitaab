// page.tsx
// Job of this file: the home page "/". It is the customer shop: anyone can
// browse the items, fill a cart and send an order to the shop on WhatsApp.
// The shopkeeper pages live under /admin/.

import ShopView from "@/components/shop/ShopView";

export default function HomePage() {
  return <ShopView />;
}
