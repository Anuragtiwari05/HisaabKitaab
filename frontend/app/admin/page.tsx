"use client";

// admin/page.tsx
// Job of this file: /admin/ has no page of its own, so it sends the
// shopkeeper to the chat. (If they are not logged in, the chat page then
// sends them on to the login page.)

import { useRouter } from "next/navigation";
import { useEffect } from "react";

export default function AdminIndexPage() {
  const router = useRouter();
  useEffect(() => {
    router.replace("/admin/chat/");
  }, [router]);
  return null;
}
