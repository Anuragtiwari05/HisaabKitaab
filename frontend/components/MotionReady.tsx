"use client";

// MotionReady.tsx
// Job of this file: tells the page's safety net that the app has started. layout.tsx adds the class
// "hk-failsafe" to <html> (which shows every scroll-reveal element at once) when the app has not
// started within 3 seconds. This marker is rendered by the root layout, so it runs on every page, also
// on pages that have no <Reveal> in them. Without it, such a page would switch the animations off for
// the whole visit (the owner panel changes pages without reloading).

import { useEffect } from "react";

export default function MotionReady() {
  useEffect(() => {
    document.documentElement.classList.add("hk-ready");
  }, []);
  return null;
}
