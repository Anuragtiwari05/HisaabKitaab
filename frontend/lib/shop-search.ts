// shop-search.ts
// Job of this file: the search box of the customer shop.
// A product matches when EVERY word typed is found in its name, its category
// name or its Hinglish keywords (the backend adds words like "chawal" to rice
// and "daal" to dal). Plural words match singular ones: "biscuit" finds
// "Glucose biscuits". The backend has the same rule in app/prices.py.

import type { ShopCategory, ShopProduct } from "./types";

/** Lowercase letters and digits only, split into words. */
function words(text: string): string[] {
  return text
    .toLowerCase()
    .replace(/[^a-z0-9\s]/g, " ")
    .split(/\s+/)
    .filter(Boolean);
}

/** Drops a plural "s" from longer words: biscuits becomes biscuit. */
function singular(word: string): string {
  return word.length > 3 && word.endsWith("s") && !word.endsWith("ss") ? word.slice(0, -1) : word;
}

/** True if the product fits what the customer typed. An empty search matches everything. */
export function productMatches(product: ShopProduct, category: ShopCategory, query: string): boolean {
  const wanted = words(query).map(singular);
  if (wanted.length === 0) return true;
  const haystack = words(`${product.name} ${category.name} ${product.keywords}`).map(singular).join(" ");
  return wanted.every((word) => haystack.includes(word));
}

/** The categories with only their matching products. Categories left empty are dropped. */
export function filterCategories(categories: ShopCategory[], query: string): ShopCategory[] {
  return categories
    .map((category) => ({ ...category, products: category.products.filter((product) => productMatches(product, category, query)) }))
    .filter((category) => category.products.length > 0);
}
