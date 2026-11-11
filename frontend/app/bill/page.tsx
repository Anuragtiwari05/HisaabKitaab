// bill/page.tsx
// Job of this file: the PUBLIC bill page (/bill/?t=TOKEN), opened from the "View full
// bill" link in a WhatsApp message. It shows one read only bill. The shopkeeper's own
// bill page is a different page: /admin/bill/.
// The website is a static export, so the token is read from the query (no [id] folders).
// useSearchParams needs a Suspense wrapper in a static export.

import { Suspense } from "react";
import PublicBill from "@/components/PublicBill";
import { ListSkeleton } from "@/components/ui";

export default function PublicBillPage() {
  return (
    <Suspense fallback={<ListSkeleton rows={4} />}>
      <PublicBill />
    </Suspense>
  );
}
