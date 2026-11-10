# prices.py
# Job of this file: a small price list of common kirana items, and
# a lookup that can turn "2 kg dal" into a rupee amount.
# Used only when the shopkeeper did not say the amount.
# No AI and no database here, just plain Python.

import re
from difflib import get_close_matches
from typing import Iterable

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


def compute_item_cost(name: str, quantity: float | None, unit: str | None) -> int | None:
    """
    Rupee cost of one item line, e.g. ("dal", 2, "kg") -> 280.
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


def compute_total(lines: Iterable[tuple[str, float | None, str | None]]) -> int | None:
    """
    Adds up many item lines. All or nothing: if even one item
    cannot be priced, the whole total is None.
    """
    total = 0
    count = 0
    for name, quantity, unit in lines:
        cost = compute_item_cost(name, quantity, unit)
        if cost is None:
            return None
        total += cost
        count += 1
    return total if count else None
