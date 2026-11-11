// admin/(panel)/layout.tsx
// Job of this file: puts every shopkeeper page (chat, khata, dashboard,
// reminders, bills, products, orders) inside the AdminShell. The shell checks
// the login first, so a page is never drawn for a visitor who is not logged in.
// The login page is NOT in this group, so it has no side bar.

import type { ReactNode } from "react";
import AdminShell from "@/components/AdminShell";

export default function PanelLayout({ children }: Readonly<{ children: ReactNode }>) {
  return <AdminShell>{children}</AdminShell>;
}
