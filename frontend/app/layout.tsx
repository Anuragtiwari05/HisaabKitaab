// layout.tsx
// Job of this file: the outer HTML of every page. It sets the page title
// and wraps each page in the AppShell (header and navigation).

import type { Metadata, Viewport } from "next";
import type { ReactNode } from "react";
import AppShell from "@/components/AppShell";
import "./globals.css";

export const metadata: Metadata = {
  title: "HisaabKitaab",
  description: "Udhaar ka hisaab, ab aasaan. A Hinglish ledger assistant for kirana shops.",
};

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  themeColor: "#0d6e4a",
};

export default function RootLayout({ children }: Readonly<{ children: ReactNode }>) {
  return (
    <html lang="en">
      <body>
        <AppShell>{children}</AppShell>
      </body>
    </html>
  );
}
