// layout.tsx
// Job of this file: the outer HTML of every page (the customer shop and the
// shopkeeper pages). It loads the Inter font and the Noto Sans Devanagari font (with next/font, so it is saved
// with the site and needs no request to Google when a customer visits),
// sets the page title and the base page setup.
// The shopkeeper pages add their own frame (side bar, login check) in
// app/admin/(panel)/layout.tsx, and the shop draws its own header.

import type { Metadata, Viewport } from "next";
import { Archivo, IBM_Plex_Mono, Instrument_Serif, Inter, Noto_Sans_Devanagari } from "next/font/google";
import type { ReactNode } from "react";
import MotionReady from "@/components/MotionReady";
import "./globals.css";

// "variable" makes the font available as the CSS variable --font-inter (see globals.css)
const inter = Inter({ subsets: ["latin"], display: "swap", variable: "--font-inter" });
// Hindi and Marathi are written in Devanagari, which Inter does not have, so this font is used for those letters
const devanagari = Noto_Sans_Devanagari({ subsets: ["devanagari"], display: "swap", variable: "--font-devanagari" });

const grotesk = Archivo({ subsets: ["latin"], display: "swap", variable: "--font-grotesk" });
const italic = Instrument_Serif({ subsets: ["latin"], weight: "400", style: "italic", display: "swap", variable: "--font-italic" });
const ledger = IBM_Plex_Mono({ subsets: ["latin"], weight: ["400", "600"], display: "swap", variable: "--font-ledger" });

export const metadata: Metadata = {
  title: "HisaabKitaab",
  description: "Order groceries from your neighbourhood kirana shop on WhatsApp. Udhaar ka hisaab, ab aasaan.",
};

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  themeColor: "#FFD21F",
};

// Runs before the page is drawn. It adds the class "js" to <html>, which lets globals.css hide the
// elements that will fade in on scroll (see components/motion.tsx). If the page has not started
// within 3 seconds (a slow phone, a failed script) it adds "hk-failsafe", which shows everything.
// With JavaScript off the class is never added, so nothing is ever hidden.
const MOTION_SCRIPT =
  "(function(){var d=document.documentElement;d.classList.add('js');" +
  "setTimeout(function(){if(!d.classList.contains('hk-ready'))d.classList.add('hk-failsafe')},3000)})()";

export default function RootLayout({ children }: Readonly<{ children: ReactNode }>) {
  return (
    // suppressHydrationWarning: the script above changes the class of <html> before React starts
    <html lang="en" className={`${inter.variable} ${devanagari.variable} ${grotesk.variable} ${italic.variable} ${ledger.variable}`} suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: MOTION_SCRIPT }} />
      </head>
      <body>
        <MotionReady />
        {children}
      </body>
    </html>
  );
}
