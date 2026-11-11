// shop-search.ts
// Job of this file: the search box of the customer shop, in every language.
// A product matches when EVERY word typed is found in its English, Hindi or Marathi
// name, its category names, or its Hinglish keywords (the backend adds words like
// "chawal" to rice and "daal" to dal). So "rice", "chawal" and "चावल" all find the
// rice items, whichever language the shop is showing. Plural words match singular
// ones: "biscuit" finds "Glucose biscuits". The backend has the same rule
// (search_products in app/prices.py).

import type { ShopCategory, ShopProduct } from "./types";

/**
 * Lowercase words of any script. Only ASCII punctuation is removed, so Hindi and
 * Marathi letters (with their vowel signs) stay whole.
 */
function words(text: string | null | undefined): string[] {
  return (text ?? "")
    .toLowerCase()
    .replace(/[!-/:-@[-`{-~]/g, " ")
    .split(/\s+/)
    .filter(Boolean);
}

/** Drops a plural "s" from longer English words: biscuits becomes biscuit. */
function singular(word: string): string {
  return word.length > 3 && word.endsWith("s") && !word.endsWith("ss") ? word.slice(0, -1) : word;
}

/** All the text one product is searched in (all three languages, its category and its keywords). */
function haystackOf(product: ShopProduct, category: ShopCategory): string {
  return [product.name, product.name_hi, product.name_mr, category.name, category.name_hi, category.name_mr, product.keywords]
    .flatMap(words)
    .map(singular)
    .join(" ");
}

/** True if the product fits what the customer typed. An empty search matches everything. */
export function productMatches(product: ShopProduct, category: ShopCategory, query: string): boolean {
  const wanted = words(query).map(singular);
  if (wanted.length === 0) return true;
  const haystack = haystackOf(product, category);
  return wanted.every((word) => haystack.includes(word));
}

/** The categories with only their matching products. Categories left empty are dropped. */
export function filterCategories(categories: ShopCategory[], query: string): ShopCategory[] {
  return categories
    .map((category) => ({ ...category, products: category.products.filter((product) => productMatches(product, category, query)) }))
    .filter((category) => category.products.length > 0);
}
