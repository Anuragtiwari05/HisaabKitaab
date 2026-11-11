"use client";

// admin/login/page.tsx
// Job of this file: the old shopkeeper login address. There is one login for every shop now
// (/owner/login/), so this page only forwards old bookmarks and links there.

import { useRouter } from "next/navigation";
import { useEffect } from "react";

export default function OldLoginPage() {
  const router = useRouter();
  useEffect(() => {
    router.replace("/owner/login/");
  }, [router]);
  return null;
}
