// bill/page.tsx
// Job of this file: the bill page, opened as /admin/bill/?customer=12.
// The website is a static export, so a customer id cannot be part of the
// path (no [id] folders). It is read from the query instead.
// useSearchParams needs a Suspense wrapper in a static export.

import { Suspense } from "react";
import BillView from "@/components/BillView";
import { ListSkeleton } from "@/components/ui";

export default function BillPage() {
  return (
    <Suspense fallback={<ListSkeleton rows={4} />}>
      <BillView />
    </Suspense>
  );
}
