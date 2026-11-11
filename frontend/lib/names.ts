// names.ts
// Job of this file: pick the name of a product or category in the language the
// customer chose. If the Hindi or Marathi name is missing (or empty), the
// English name is shown. The backend has the same rule (pick_name in app/prices.py).

import type { Lang } from "./i18n";

/** Anything with an English name and optional Hindi and Marathi names. */
export interface Named {
  name: string;
  name_hi?: string | null;
  name_mr?: string | null;
}

/** The name to show in a language. Missing or empty translations fall back to English. */
export function localName(item: Named, lang: Lang): string {
  const translated = lang === "hi" ? item.name_hi : lang === "mr" ? item.name_mr : null;
  return translated && translated.trim() !== "" ? translated.trim() : item.name;
}
