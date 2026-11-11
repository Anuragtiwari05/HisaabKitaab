# prices.py
# Job of this file: turn "2 kg dal" into a rupee amount, when the shopkeeper
# did not say the amount.
#   1. FIRST it looks in the shop's products (the prices the shopkeeper sets
#      on the Products page), matching Hinglish names and spelling mistakes.
#   2. ONLY if no product matches, it uses the small built-in price list below.
# No AI here, just plain Python. The matching functions take the product list
# as an argument, so they can be tested without a database.

import logging
import re
from difflib import get_close_matches
from typing import Iterable

logger = logging.getLogger(__name__)

# Typical price in rupees for ONE unit of each item: (price, unit)
# These are rough shop prices, not exact. The reply always tells the
# shopkeeper when an amount came from this list.
PRICES: dict[str, tuple[int, str]] = {
    "dal": (140, "kg"),          # toor / arhar dal, the everyday dal
    "moong dal": (120, "kg"),
    "chana dal": (100, "kg"),
    "masoor dal": (90, "kg"),
    "rice": (60, "kg"),
    "atta": (45, "kg"),
    "sugar": (45, "kg"),
    "salt": (25, "kg"),
    "oil": (160, "litre"),
    "ghee": (650, "kg"),
    "milk": (60, "litre"),
    "eggs": (8, "piece"),
    "tea": (400, "kg"),
    "soap": (40, "piece"),
    "biscuit": (10, "packet"),
    "bread": (40, "packet"),
    "maggi": (14, "packet"),
    "paneer": (380, "kg"),
    "potato": (30, "kg"),
    "onion": (40, "kg"),
    "tomato": (40, "kg"),
    "detergent": (110, "kg"),
    "toothpaste": (90, "piece"),
    "turmeric": (220, "kg"),
    "jeera": (450, "kg"),
}

# Other names (Hinglish and common spellings) pointing to the names above
ALIASES: dict[str, str] = {
    "toor dal": "dal", "tur dal": "dal", "arhar dal": "dal", "daal": "dal", "dall": "dal",
    "mung dal": "moong dal", "moong": "moong dal", "mong dal": "moong dal",
    "chane ki dal": "chana dal", "chanadal": "chana dal",
    "masur dal": "masoor dal", "masoor": "masoor dal",
    "chawal": "rice", "chaval": "rice", "basmati": "rice",
    "aata": "atta", "ata": "atta", "gehu atta": "atta", "wheat flour": "atta",
    "chini": "sugar", "cheeni": "sugar", "shakkar": "sugar",
    "namak": "salt",
    "tel": "oil", "teil": "oil", "sarson tel": "oil", "sarson ka tel": "oil",
    "refined": "oil", "refined oil": "oil", "mustard oil": "oil", "sunflower oil": "oil",
    "doodh": "milk", "dudh": "milk", "dood": "milk",
    "egg": "eggs", "anda": "eggs", "ande": "eggs", "anday": "eggs",
    "chai patti": "tea", "chaipatti": "tea", "chai": "tea", "tea powder": "tea",
    "sabun": "soap", "saboon": "soap",
    "biscuits": "biscuit", "biskut": "biscuit", "biscut": "biscuit",
    "double roti": "bread", "pav": "bread",
    "noodles": "maggi", "maggie": "maggi",
    "panir": "paneer",
    "aloo": "potato", "alu": "potato", "aaloo": "potato", "potatoes": "potato",
    "pyaz": "onion", "pyaaz": "onion", "pyaj": "onion", "onions": "onion",
    "tamatar": "tomato", "tamater": "tomato", "tomatoes": "tomato",
    "surf": "detergent", "washing powder": "detergent", "detergent powder": "detergent",
    "paste": "toothpaste", "colgate": "toothpaste", "tooth paste": "toothpaste",
    "haldi": "turmeric",
    "jira": "jeera", "zeera": "jeera", "cumin": "jeera",
}

# Extra Hinglish words that help find SHOP PRODUCTS (word -> English word).
# They are kept apart from ALIASES because they are not names in the built-in list.
EXTRA_WORDS: dict[str, str] = {
    "dhal": "dal", "dhaal": "dal",
    "sarson": "mustard", "sarso": "mustard",
    "gud": "jaggery", "gur": "jaggery",
    "dahi": "curd", "makhan": "butter",
    "mirch": "chilli", "mirchi": "chilli",
    "dhaniya": "coriander", "pani": "water", "paani": "water",
    # Marathi words written in English letters
    "tandul": "rice", "sakhar": "sugar", "mith": "salt", "kanda": "onion", "batata": "potato",
    "pith": "atta",
}

# Units we understand: unit word -> (base unit, how many base units it is)
# Example: 500 g is 0.5 kg, a dozen is 12 pieces.
UNIT_TO_BASE: dict[str, tuple[str, float]] = {
    "kg": ("kg", 1), "kilo": ("kg", 1), "kgs": ("kg", 1), "kilogram": ("kg", 1),
    "g": ("kg", 0.001), "gm": ("kg", 0.001), "gram": ("kg", 0.001), "grams": ("kg", 0.001),
    "pav": ("kg", 0.25), "paav": ("kg", 0.25),
    "l": ("litre", 1), "ltr": ("litre", 1), "litre": ("litre", 1), "liter": ("litre", 1),
    "litres": ("litre", 1), "liters": ("litre", 1),
    "ml": ("litre", 0.001),
    "piece": ("piece", 1), "pieces": ("piece", 1), "pcs": ("piece", 1), "pc": ("piece", 1),
    "nag": ("piece", 1),
    "dozen": ("piece", 12), "darjan": ("piece", 12),
    "packet": ("packet", 1), "packets": ("packet", 1), "pkt": ("packet", 1),
    "pack": ("packet", 1),
}


def _normalize(text: str) -> str:
    """Lowercases text and keeps only letters and single spaces."""
    letters_only = re.sub(r"[^a-z\s]", " ", text.lower())
    return " ".join(letters_only.split())


# ======================================================================
# The built-in price list (the fallback)
# ======================================================================
def lookup_item(name: str) -> str | None:
    """
    Finds the price list name for what the shopkeeper wrote.
    Handles Hinglish names ("chawal") and small spelling mistakes ("sabbun").
    Returns None when we do not know the item (we never guess).
    """
    text = _normalize(name)
    if not text:
        return None
    # 1. Exact match with a price list name or an alias
    if text in PRICES:
        return text
    if text in ALIASES:
        return ALIASES[text]
    # 2. Close spelling match, only for words of 4+ letters so short words stay safe
    if len(text) >= 4:
        known_names = list(PRICES) + list(ALIASES)
        close = get_close_matches(text, known_names, n=1, cutoff=0.8)
        if close:
            match = close[0]
            return match if match in PRICES else ALIASES[match]
    return None


def _lookup_unit(unit: str) -> tuple[str, float] | None:
    """Finds a unit like 'kg' or 'packt' (small spelling mistakes are fine)."""
    text = _normalize(unit)
    if text in UNIT_TO_BASE:
        return UNIT_TO_BASE[text]
    if len(text) >= 4:
        close = get_close_matches(text, list(UNIT_TO_BASE), n=1, cutoff=0.8)
        if close:
            return UNIT_TO_BASE[close[0]]
    return None


def _static_item_cost(name: str, quantity: float | None, unit: str | None) -> int | None:
    """
    Cost from the built-in price list only, e.g. ("dal", 2, "kg") -> 280.
    Returns None if the item, quantity or unit is unknown or does not fit.
    A missing unit means the item's usual unit (dal means kg).
    """
    item = lookup_item(name)
    if item is None or quantity is None or quantity <= 0:
        return None
    price, price_unit = PRICES[item]
    if unit is None or not unit.strip():
        base_unit, factor = price_unit, 1.0
    else:
        unit_info = _lookup_unit(unit)
        if unit_info is None:
            return None
        base_unit, factor = unit_info
    # "2 kg eggs" makes no sense, so the units must match
    if base_unit != price_unit:
        return None
    return round(price * quantity * factor)


# ======================================================================
# Shop products (the prices set on the Products page)
# ======================================================================
def load_shop_products(shop_id: int) -> list[dict]:
    """
    Reads the products of ONE shop from the database, in shop order.
    If the database cannot be reached it returns an empty list, so the
    built-in price list still works.
    """
    from app import database as db  # imported here so the matching code needs no database

    try:
        return list(db.list_all_products(shop_id))
    except Exception:  # noqa: BLE001 - a price lookup must never break the chat
        logger.warning("Could not read shop products, using the built-in price list", exc_info=True)
        return []


def _singular(word: str) -> str:
    """Drops a plural 's' from longer words: biscuits -> biscuit, chips -> chip."""
    return word[:-1] if len(word) > 3 and word.endswith("s") and not word.endswith("ss") else word


def _word_key(word: str) -> str:
    """
    One key per meaning, so Hinglish and English words meet:
    chawal, daal and tel become rice, dal and oil. Other words stay as they are.
    """
    for table in (ALIASES, EXTRA_WORDS):
        if word in table:
            return table[word]
    if word in PRICES:
        return word
    single = _singular(word)
    for table in (ALIASES, EXTRA_WORDS):
        if single in table:
            return table[single]
    return single


def _product_words(product: dict) -> list[str]:
    """The words of a product's name, lowercase, e.g. 'Toor dal' -> ['toor', 'dal']."""
    return _normalize(product["name"]).split()


def product_keys(product: dict) -> set[str]:
    """The meaning keys of the words in a product's name."""
    return {_word_key(word) for word in _product_words(product)}


# Hinglish words that name ONE variety, not the whole kind. "basmati" means rice for the price list,
# but a search for "basmati" must find only Basmati rice, not every rice product.
VARIETY_WORDS = {"basmati"}


def product_keywords(product: dict) -> str:
    """
    Extra search words for a product: every Hinglish spelling that means one
    of its name words. 'Toor dal' gets 'daal dall dhal dhaal', 'Basmati rice'
    gets 'chawal chaval'. The website puts these next to the name when it
    filters, so a customer typing 'chawal' finds rice.
    """
    keys = product_keys(product)
    own = set(_product_words(product))
    extra = [
        word
        for word in sorted(set(ALIASES) | set(EXTRA_WORDS))
        if " " not in word and word not in own and word not in VARIETY_WORDS and _word_key(word) in keys
    ]
    return " ".join(extra)


def _search_words(text: str) -> list[str]:
    """
    The words of a search text, lowercase, in ANY script. Only ASCII punctuation is
    removed, so Hindi and Marathi letters (including their vowel signs) stay whole.
    """
    return re.sub(r"[!-/:-@\[-`{-~]", " ", (text or "").lower()).split()


def search_haystack(product: dict) -> str:
    """
    All the text a customer's search is matched against for one product: its English
    name, its Hindi and Marathi names, its category names, and its Hinglish keywords.
    """
    parts = [
        product.get("name"), product.get("name_hi"), product.get("name_mr"),
        product.get("category_name"), product.get("category_name_hi"), product.get("category_name_mr"),
        product_keywords(product),
    ]
    return " ".join(_singular(word) for part in parts for word in _search_words(part or ""))


def search_products(query: str, products: list[dict]) -> list[dict]:
    """
    The products that match what a customer typed, in shop order. Every word
    typed must be found in the product's name (English, Hindi or Marathi), category
    or Hinglish keywords. 'chawal', 'rice' and 'चावल' all find the rice products, and
    'daal' finds the dal products. The website applies the same rule (shop-search.ts).
    """
    words = [_singular(word) for word in _search_words(query)]
    if not words:
        return list(products)
    return [product for product in products if all(word in search_haystack(product) for word in words)]


def pick_name(item: dict, language: str) -> str:
    """
    The name to show for a product or category in a language ("en", "hi" or "mr").
    If that translation is missing or empty, the English name is shown.
    """
    translated = (item.get(f"name_{language}") or "").strip() if language in ("hi", "mr") else ""
    return translated or item["name"]


def _parse_pack(unit_text: str) -> tuple[float, str]:
    """
    Reads a product unit like '500 g' or '6 pieces' as (amount, base unit):
    '500 g' -> (0.5, 'kg'), '600 ml' -> (0.6, 'litre'), '6 pieces' -> (6, 'piece'),
    '1 pack' -> (1, 'packet'). An unknown unit word counts as its own unit.
    """
    match = re.fullmatch(r"\s*(\d+(?:\.\d+)?)?\s*([A-Za-z]+)\s*", unit_text or "")
    if not match:
        return 1.0, _normalize(unit_text or "")
    amount = float(match.group(1)) if match.group(1) else 1.0
    word = match.group(2).lower()
    unit_info = _lookup_unit(word)
    if unit_info is None:
        return amount, word
    base_unit, factor = unit_info
    return amount * factor, base_unit


def _query_keys(text: str, vocabulary: set[str]) -> list[str]:
    """The meaning keys of the typed words. A misspelt word is first fixed to the nearest known word."""
    keys = []
    for word in text.split():
        if word not in vocabulary and len(word) >= 4:
            close = get_close_matches(word, list(vocabulary), n=1, cutoff=0.8)
            word = close[0] if close else word
        keys.append(_word_key(word))
    return keys


def _rank(pair: tuple[int, dict], typed: set[str], quantity: float | None, unit: str | None) -> tuple:
    """Sort key used by match_products: smaller is better."""
    index, product = pair
    words = _product_words(product)
    exact_words = len(typed & {_singular(word) for word in words})
    pack_amount, base_unit = _parse_pack(product["unit"])
    if unit and unit.strip() and quantity:
        info = _lookup_unit(unit)
        fits_pack = info is not None and info[0] == base_unit and abs(quantity * info[1] - pack_amount) < 1e-9
    else:
        fits_pack = pack_amount == 1
    return (-exact_words, 0 if fits_pack else 1, len(words), index)


def match_products(name: str, products: list[dict], quantity: float | None = None, unit: str | None = None) -> list[dict]:
    """
    The shop products that fit what the shopkeeper wrote, best first.
    Every typed word must match a word of the product name (Hinglish and
    spelling mistakes are handled). Best first means:
      1. more words written exactly as in the product name,
      2. a product pack that fits the quantity asked (1 kg for '1 kg ghee'),
      3. shorter, more general names,
      4. shop order. So just 'dal' gives the first dal on the Products page.
    """
    text = _normalize(name)
    if not text or not products:
        return []

    vocabulary = {word for product in products for word in _product_words(product)}
    vocabulary |= set(ALIASES) | set(EXTRA_WORDS) | set(PRICES)

    # Try the words as typed first ("mustard oil"), then the built-in alias ("sarson ka tel")
    phrases = [text] + ([ALIASES[text]] if text in ALIASES else [])
    for phrase in phrases:
        wanted = set(_query_keys(phrase, vocabulary))
        typed = {_singular(word) for word in phrase.split()}
        matches = [(index, product) for index, product in enumerate(products) if wanted <= product_keys(product)]
        if matches:
            return [product for _, product in sorted(matches, key=lambda pair: _rank(pair, typed, quantity, unit))]
    return []


def _product_cost(product: dict, quantity: float, unit: str | None) -> int | None:
    """
    Rupee cost of `quantity` x `unit` of one shop product, or None if the unit
    does not fit (for example kg of eggs).
    The product price is for ONE pack, e.g. Rs. 340 for '500 g'.
    Without a unit, the number counts kg, litres, pieces or packets when the
    pack is 1 of those ('dal 2' is 2 kg, 'eggs 12' is 12 pieces); for other
    packs ('paneer 200 g') it counts packs.
    """
    pack_amount, base_unit = _parse_pack(product["unit"])
    if unit is None or not unit.strip():
        if pack_amount == 1 or base_unit in ("piece", "packet"):
            return round(product["price"] * quantity / pack_amount)
        return round(product["price"] * quantity)
    unit_info = _lookup_unit(unit)
    if unit_info is None or unit_info[0] != base_unit:
        return None
    return round(product["price"] * quantity * unit_info[1] / pack_amount)


def compute_item_cost(
    name: str, quantity: float | None, unit: str | None, products: list[dict] | None = None
) -> int | None:
    """
    Rupee cost of one item line, e.g. ("dal", 2, "kg") -> 280.
    With `products` (the shop's product list) the shop's own price is used.
    Only when NO product matches the name, the built-in price list is used.
    Returns None if the item, quantity or unit is unknown or does not fit.
    """
    if quantity is None or quantity <= 0:
        return None
    candidates = match_products(name, products or [], quantity, unit)
    if candidates:
        # A product matched, so the shop price decides, even if that means "unknown"
        for product in candidates:
            cost = _product_cost(product, quantity, unit)
            if cost is not None:
                return cost
        return None
    return _static_item_cost(name, quantity, unit)


def compute_total(
    lines: Iterable[tuple[str, float | None, str | None]], products: list[dict] | None = None
) -> int | None:
    """
    Adds up many item lines. All or nothing: if even one item
    cannot be priced, the whole total is None.
    `products` is the shop's product list (see compute_item_cost).
    """
    total = 0
    count = 0
    for name, quantity, unit in lines:
        cost = compute_item_cost(name, quantity, unit, products)
        if cost is None:
            return None
        total += cost
        count += 1
    return total if count else None
