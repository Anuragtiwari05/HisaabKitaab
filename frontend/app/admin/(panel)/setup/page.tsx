// admin/(panel)/setup/page.tsx
// Job of this file: the 3 step setup guide for a new shop (/admin/setup/): categories, products, share.
// It sits inside the owner panel, so the login check of AdminShell comes first.

import SetupWizard from "@/components/setup/SetupWizard";

export default function SetupPage() {
  return <SetupWizard />;
}
