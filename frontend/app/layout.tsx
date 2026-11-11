// layout.tsx
// Job of this file: the outer HTML of every page (the customer shop and the
// shopkeeper pages). It only sets the page title and the base page setup.
// The shopkeeper pages add their own frame (side bar, login check) in
// app/admin/(panel)/layout.tsx, and the shop draws its own header.

import type { Metadata, Viewport } from "next";
import type { ReactNode } from "react";
import "./globals.css";

export const metadata: Metadata = {
  title: "HisaabKitaab",
  description: "Order groceries from your neighbourhood kirana shop on WhatsApp. Udhaar ka hisaab, ab aasaan.",
};

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  themeColor: "#0d6e4a",
};

export default function RootLayout({ children }: Readonly<{ children: ReactNode }>) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
