# commons_images.py
# Job of this file: find a free picture for every product on Wikimedia Commons
# (https://commons.wikimedia.org), the free picture library of Wikipedia, and save it as
# a small WebP file in the website's images folder. No API key is needed.
#
# Why Commons: every picture there has a clearly written licence and an author. We only
# take pictures under licences that allow this use (CC0, public domain, CC BY, CC BY-SA)
# and we keep the author, the licence and the link, because CC BY and CC BY-SA require
# that credit. The credits are shown on the shop's "Photo credits" page.
#
# How a picture is chosen for a product:
#   1. Search Commons with clear search phrases (SEARCH_TERMS) and keep only the results
#      with an allowed licence, a big enough JPEG or PNG, and a title that is not a logo,
#      diagram, map, plant or field.
#   2. Download the 600 pixel version and ask a Gemini text model to look at it: is the
#      main thing in the picture really this product, with no visible text, brand or
#      people? The first picture that passes is used.
#   3. Resize (max 600 x 600), convert to WebP and write it to
#      frontend/public/images/products/<name>.webp (and into frontend/out when that exists).
#
# Run it with:  python -m app.fetch_commons_images      (see main() for the flags)
# Plain Python plus `requests`; the only AI step is the picture check.

import argparse
import base64
import html
import json
import logging
import re
import time
from pathlib import Path

import requests

from app import database as db
from app.cli import add_shop_argument, shop_id_for
from app.config import BASE_DIR
from app.image_ai import PRODUCT_SUBJECTS
from app.images import ImageRejected, process_image
from app.static_images import slugify

logger = logging.getLogger(__name__)

API_URL = "https://commons.wikimedia.org/w/api.php"
# Wikimedia asks every program to say who it is in the User-Agent
USER_AGENT = "HisaabKitaab/1.0 (kirana shop app; free picture search)"
TIMEOUT_SECONDS = 40

PUBLIC_DIR = BASE_DIR / "frontend" / "public" / "images"
BUILT_DIR = BASE_DIR / "frontend" / "out" / "images"
CREDITS_FILE = PUBLIC_DIR / "credits.json"

# Seconds between two requests (Wikimedia asks for polite, one at a time use)
PAUSE_SECONDS = 1.0
# Seconds between two picture checks (the free Gemini plan allows about 15 requests a minute)
CHECK_PAUSE_SECONDS = 4.5
# How many results to look at for one search phrase
RESULTS_PER_SEARCH = 12
# A picture must be at least this many pixels wide
MIN_WIDTH = 500

# What to search for on Commons for each product: the first phrase that gives a good picture wins.
SEARCH_TERMS = {
    "Toor dal": ["toor dal", "split pigeon peas dal", "arhar dal"],
    "Moong dal": ["moong dal", "split mung beans dal", "mung dal yellow"],
    "Chana dal": ["chana dal", "split chickpeas bengal gram dal"],
    "Masoor dal": ["masoor dal red lentils", "red lentils"],
    "Basmati rice": ["basmati rice", "raw basmati rice grains"],
    "Sona Masoori rice": ["sona masoori rice", "raw white rice grains", "uncooked rice"],
    "Kolam rice": ["kolam rice", "uncooked rice grains bowl", "raw rice"],
    "Classic salted chips": ["potato chips bowl", "salted potato chips"],
    "Masala chips": ["masala potato chips", "spicy potato chips bowl"],
    "Cream and onion chips": ["sour cream and onion chips", "potato chips bowl"],
    "Tomato chips": ["tomato flavour potato chips", "potato chips"],
    "Peri peri chips": ["peri peri chips", "spicy potato chips"],
    "Chilli lemon chips": ["lime potato chips", "chilli lemon chips", "potato chips"],
    "Cheese chips": ["cheese flavoured potato chips", "cheese puffs snack"],
    "Corn puffs": ["corn puffs snack", "cheese puffs", "kurkure"],
    "Aloo bhujia": ["aloo bhujia", "bhujia sev namkeen", "sev namkeen"],
    "Wheat atta": ["wheat flour atta", "whole wheat flour", "atta flour bowl"],
    "Besan": ["besan gram flour", "chickpea flour"],
    "Maida": ["all purpose flour", "refined wheat flour maida", "white flour bowl"],
    "Suji": ["semolina rava", "sooji semolina"],
    "Sunflower oil": ["sunflower oil bottle", "sunflower oil"],
    "Mustard oil": ["mustard oil", "mustard oil bottle"],
    "Ghee": ["ghee clarified butter", "desi ghee jar"],
    "Sugar": ["white granulated sugar", "sugar bowl"],
    "Salt": ["table salt", "salt crystals bowl"],
    "Jaggery": ["jaggery", "gur jaggery block"],
    "Turmeric powder": ["turmeric powder", "haldi powder"],
    "Red chilli powder": ["red chilli powder", "chili powder bowl"],
    "Coriander powder": ["coriander powder", "ground coriander"],
    "Jeera": ["cumin seeds", "jeera cumin"],
    "Garam masala": ["garam masala", "indian spice mix"],
    "Mustard seeds": ["mustard seeds", "black mustard seeds bowl"],
    "Tea leaves": ["dry tea leaves", "black tea leaves"],
    "Instant noodles": ["instant noodles", "instant noodles bowl"],
    "Glucose biscuits": ["glucose biscuits", "plain biscuits plate"],
    "Marie biscuits": ["marie biscuits", "tea biscuits plate"],
    "Cream biscuits": ["cream sandwich biscuits", "sandwich cookies"],
    "Salted crackers": ["salted crackers", "cream crackers"],
    "Butter cookies": ["butter cookies", "danish butter cookies"],
    "Milk": ["glass of milk", "milk glass"],
    "Curd": ["curd dahi bowl", "plain yogurt bowl"],
    "Paneer": ["paneer cubes", "paneer cottage cheese"],
    "Butter": ["butter block", "butter dish"],
    "Eggs": ["eggs basket", "brown eggs"],
    "Bread": ["sliced white bread", "loaf of bread"],
    "Cola drink": ["glass of cola ice", "cola drink glass"],
    "Orange drink": ["orange juice glass", "orange soda glass"],
    "Lemon soda": ["lemon soda glass", "lemonade glass ice"],
    "Packaged water": ["bottled water", "glass of water"],
    "Potato": ["potatoes", "potato vegetable"],
    "Onion": ["onions", "red onion"],
    "Tomato": ["tomatoes", "fresh tomatoes"],
    "Bathing soap": ["bar of soap", "soap bar"],
    "Detergent powder": ["laundry detergent powder", "washing powder"],
    "Dish wash bar": ["dish soap bar", "dishwashing sponge soap"],
    "Toothpaste": ["toothpaste", "toothpaste toothbrush"],
    "Floor cleaner": ["floor cleaning bottle", "cleaning products bottle"],
    "Hand wash": ["liquid hand soap dispenser", "hand soap dispenser"],
}

# A result whose title has one of these words is skipped (not a photo of the product itself)
BAD_TITLE_WORDS = (
    "logo", "diagram", "map", "flag", "icon", "symbol", "chart", "drawing", "painting", "cartoon", "illustration",
    "poster", "advert", "plant", "flower", "field", "farm", "harvest", "farmer", "tree", "market", "shop", "store",
    "restaurant", "street", "stall", "vendor", "seller", "woman", "man ", "girl", "boy", "people", "child", "portrait",
    "package", "packet", "label", "kebab", "dhaba", "recipe",
)

_ALLOWED_LICENSE = re.compile(r"^(CC0|Public domain|PD\b|CC BY(-SA)? [0-9.]+$)", re.IGNORECASE)


def license_is_allowed(short_name: str | None) -> bool:
    """
    True for the licences that allow using a picture on a website with credit:
    CC0, public domain, CC BY and CC BY-SA. NonCommercial (NC) and NoDerivatives (ND)
    pictures, and any other licence, are refused.
    """
    name = (short_name or "").strip()
    if not name or "NC" in name.upper().split() or "-NC" in name.upper() or "-ND" in name.upper():
        return False
    return bool(_ALLOWED_LICENSE.match(name))


def plain_text(value: str | None) -> str:
    """Removes HTML tags and entities from a Commons text field (the author is written as HTML)."""
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", value or "")).split())


def search_candidates(query: str) -> list[dict]:
    """
    Searches Commons and returns the usable results, best match first. Each one is
    {title, thumb_url (600 pixels wide), width, height, license, license_url, author, page_url}.
    """
    params = {
        "action": "query", "format": "json", "generator": "search", "gsrnamespace": 6,
        "gsrlimit": RESULTS_PER_SEARCH, "gsrsearch": f"{query} filetype:bitmap",
        "prop": "imageinfo", "iiprop": "url|extmetadata|size|mime", "iiurlwidth": 600,
    }
    response = requests.get(API_URL, params=params, headers={"User-Agent": USER_AGENT}, timeout=TIMEOUT_SECONDS)
    response.raise_for_status()
    pages = (response.json().get("query") or {}).get("pages") or {}
    found = []
    for page in sorted(pages.values(), key=lambda item: item.get("index", 0)):
        info = (page.get("imageinfo") or [{}])[0]
        meta = info.get("extmetadata") or {}
        title = page.get("title", "")
        licence = (meta.get("LicenseShortName") or {}).get("value")
        if info.get("mime") not in ("image/jpeg", "image/png") or (info.get("width") or 0) < MIN_WIDTH:
            continue
        if not license_is_allowed(licence) or any(word in title.lower() for word in BAD_TITLE_WORDS):
            continue
        found.append(
            {
                "title": title,
                "thumb_url": info.get("thumburl") or info.get("url"),
                "width": info.get("width"),
                "height": info.get("height"),
                "license": licence,
                "license_url": (meta.get("LicenseUrl") or {}).get("value", ""),
                "author": plain_text((meta.get("Artist") or {}).get("value")) or "Unknown author",
                "page_url": info.get("descriptionurl", ""),
            }
        )
    return found


def download(url: str) -> bytes:
    """Downloads one picture (the 600 pixel version, so it is small)."""
    response = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=TIMEOUT_SECONDS)
    response.raise_for_status()
    return response.content


CHECK_PROMPT = (
    "Look at this photo. It is meant to show: {subject}. "
    "Answer YES only if (1) the MAIN subject of the photo clearly is that item, (2) there is no readable text, "
    "brand name or logo, (3) no person's face or body, and (4) it is a real photo, not a drawing. "
    "Otherwise answer NO. Answer with exactly one word: YES or NO."
)


def picture_fits(picture: bytes, subject: str, sleep=None) -> bool | None:
    """
    Asks a Gemini text model (works on the free plan) whether the picture really shows the
    product. Returns True or False, or None if the check could not be done (then the picture is
    kept but marked unchecked). Waits and tries again when Gemini says "too many requests".
    """
    from langchain_core.messages import HumanMessage

    from app.llm import get_llm, is_rate_limit_error, message_text

    sleep = sleep or time.sleep  # looked up now (not when the file is loaded), so tests can replace it

    encoded = base64.b64encode(picture).decode("ascii")
    message = HumanMessage(
        content=[
            {"type": "text", "text": CHECK_PROMPT.format(subject=subject)},
            {"type": "image_url", "image_url": f"data:image/jpeg;base64,{encoded}"},
        ]
    )
    for attempt in range(4):
        try:
            answer = message_text(get_llm().invoke([message])).strip().upper()
            return answer.startswith("YES")
        except Exception as error:  # noqa: BLE001 - a failed check must not stop the whole run
            if is_rate_limit_error(error) and attempt < 3:
                sleep(35)
                continue
            logger.warning("Picture check failed: %s", type(error).__name__)
            return None
    return None


def choose_picture(name: str, check: bool = True, sleep=None) -> tuple[dict, bytes, bool] | None:
    """
    Finds the picture for one product. Returns (credit info, picture bytes, was_checked) or None.
    Goes through the search phrases and their results until a picture passes the check.
    """
    sleep = sleep or time.sleep  # looked up now, so tests can replace it
    subject = PRODUCT_SUBJECTS.get(name, name)
    tried: set[str] = set()
    for query in SEARCH_TERMS.get(name, [name]):
        sleep(PAUSE_SECONDS)
        try:
            candidates = search_candidates(query)
        except requests.RequestException:
            continue
        for candidate in candidates[:6]:
            if candidate["title"] in tried:
                continue
            tried.add(candidate["title"])
            sleep(PAUSE_SECONDS)
            try:
                picture = download(candidate["thumb_url"])
            except requests.RequestException:
                continue
            if not check:
                return candidate, picture, False
            verdict = picture_fits(picture, subject)
            sleep(CHECK_PAUSE_SECONDS)
            if verdict is True:
                return candidate, picture, True
            if verdict is None:
                return candidate, picture, False
    return None


def save_picture(name: str, picture: bytes) -> str:
    """Resizes the picture to WebP and writes it into the images folder (and the built site). Returns its file name."""
    processed = process_image(picture)
    file_name = f"{slugify(name)}.webp"
    for root in (PUBLIC_DIR, BUILT_DIR):
        if root is BUILT_DIR and not root.parent.exists():
            continue  # the website has not been built here
        folder = root / "products"
        folder.mkdir(parents=True, exist_ok=True)
        (folder / file_name).write_bytes(processed.data)
    return file_name


def read_credits() -> dict:
    """The saved credits file (empty lists if there is none yet)."""
    if CREDITS_FILE.is_file():
        return json.loads(CREDITS_FILE.read_text(encoding="utf-8"))
    return {"commons": []}


def add_credit(file_name: str, name: str, candidate: dict, checked: bool) -> None:
    """Records the author, licence and link of a picture. The credits page shows this list."""
    credits = read_credits()
    web_path = f"/images/products/{file_name}"
    # A picture found again replaces its old credit (it is never listed twice)
    credits["commons"] = [entry for entry in credits.get("commons", []) if entry["file"] != web_path]
    credits["commons"].append(
        {
            "file": web_path,
            "product": name,
            "title": candidate["title"].removeprefix("File:"),
            "author": candidate["author"],
            "license": candidate["license"],
            "license_url": candidate["license_url"],
            "source_url": candidate["page_url"],
            "checked": checked,
        }
    )
    credits["commons"].sort(key=lambda entry: entry["product"])
    CREDITS_FILE.parent.mkdir(parents=True, exist_ok=True)
    CREDITS_FILE.write_text(json.dumps(credits, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def product_names(only: str | None, shop_id: int | None = None) -> list[str]:
    """
    The English names of the products to work on (one name, or all products of the shop in
    shop order, each name once). The pictures are files shared by every shop, found by product
    name, so any shop's list is a good list to work through.
    """
    if only:
        return [only]
    names = []
    for item in db.list_items_for_images(shop_id, "product", only_missing=False):
        if item["name"] not in names:
            names.append(item["name"])
    return names


def run(only: str | None, force: bool, limit: int | None, check: bool, shop_id: int | None = None) -> dict:
    """Finds and saves pictures. Prints one line per product and returns the counts."""
    counts = {"added": 0, "skipped": 0, "failed": 0}
    done = 0
    for name in product_names(only, shop_id):
        file_name = f"{slugify(name)}.webp"
        if not force and (PUBLIC_DIR / "products" / file_name).is_file():
            counts["skipped"] += 1
            continue
        if limit is not None and done >= limit:
            print("Stopped at the limit.")
            break
        result = choose_picture(name, check)
        done += 1
        if result is None:
            counts["failed"] += 1
            print(f"  {name}: no good free picture found")
            continue
        candidate, picture, checked = result
        try:
            save_picture(name, picture)
        except ImageRejected:
            counts["failed"] += 1
            print(f"  {name}: the picture could not be used")
            continue
        add_credit(file_name, name, candidate, checked)
        counts["added"] += 1
        print(f"  {name}: {candidate['title'].removeprefix('File:')[:60]} | {candidate['license']} | {candidate['author'][:30]}{'' if checked else ' (not checked)'}")
    return counts


def main() -> None:
    """Reads the command line and runs the search."""
    parser = argparse.ArgumentParser(description="Find free Wikimedia Commons pictures for the shop products.")
    add_shop_argument(parser)
    parser.add_argument("--product", help='only this product name, for example "Toor dal" (replaces its picture)')
    parser.add_argument("--force", action="store_true", help="find every picture again, even those that exist")
    parser.add_argument("--limit", type=int, help="stop after this many products")
    parser.add_argument("--no-check", action="store_true", help="skip the Gemini check of each picture")
    args = parser.parse_args()
    shop_id = None if args.product else shop_id_for(args.shop)
    counts = run(args.product, args.force or bool(args.product), args.limit, not args.no_check, shop_id)
    print(f"\nDone: {counts['added']} pictures added, {counts['skipped']} already there, {counts['failed']} without a picture.")
    db.close_pool()


if __name__ == "__main__":
    logging.basicConfig(level=logging.WARNING)
    main()
