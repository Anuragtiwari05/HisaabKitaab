// layout.tsx
// Job of this file: the outer HTML of every page (the customer shop and the
// shopkeeper pages). It loads the Inter font and the Noto Sans Devanagari font (with next/font, so it is saved
// with the site and needs no request to Google when a customer visits),
// sets the page title and the base page setup.
// The shopkeeper pages add their own frame (side bar, login check) in
// app/admin/(panel)/layout.tsx, and the shop draws its own header.

import type { Metadata, Viewport } from "next";
import { Inter, Noto_Sans_Devanagari } from "next/font/google";
import type { ReactNode } from "react";
import "./globals.css";

// "variable" makes the font available as the CSS variable --font-inter (see globals.css)
const inter = Inter({ subsets: ["latin"], display: "swap", variable: "--font-inter" });
// Hindi and Marathi are written in Devanagari, which Inter does not have, so this font is used for those letters
const devanagari = Noto_Sans_Devanagari({ subsets: ["devanagari"], display: "swap", variable: "--font-devanagari" });

export const metadata: Metadata = {
  title: "HisaabKitaab",
  description: "Order groceries from your neighbourhood kirana shop on WhatsApp. Udhaar ka hisaab, ab aasaan.",
};

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  themeColor: "#F8CB46",
};

export default function RootLayout({ children }: Readonly<{ children: ReactNode }>) {
  return (
    <html lang="en" className={`${inter.variable} ${devanagari.variable}`}>
      <body>{children}</body>
    </html>
  );
}
