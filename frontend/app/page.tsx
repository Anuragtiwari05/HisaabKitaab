// page.tsx
// Job of this file: the home page "/". HisaabKitaab hosts many shops, so this page lets a
// customer open a shop by its Shop ID (or jump to the shop used last) and lets a shop owner
// log in or create a shop. Each shop's own page is /s/<shop id>/ (see app/s/page.tsx).

import EntryView from "@/components/entry/EntryView";

export default function HomePage() {
  return <EntryView />;
}
