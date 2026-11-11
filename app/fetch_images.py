# fetch_images.py
# Job of this file: a script that fills in missing product and category photos
# with free photos from Pexels.
#
# Run it from the project folder:
#   python -m app.fetch_images                    every product and category without a photo
#   python -m app.fetch_images --product 12       only product 12 (even if it has a photo)
#   python -m app.fetch_images --category 3       only category 3
#   python -m app.fetch_images --force            also replace photos that exist
#   python -m app.fetch_images --limit 10         stop after 10 items (handy for a first test)
#
# It is safe to run again and again: it only fills what is missing (unless you
# pass --force or one item). Photos from the shopkeeper's own upload are never
# replaced by the plain run. Needs PEXELS_API_KEY in .env.
# Pexels allows 200 requests per hour, so the script pauses between items and
# stops politely when Pexels says "too many requests". Run it again later.

import argparse
import logging
import time

from app import database as db
from app.cli import add_shop_argument, shop_id_for
from app import pexels
from app.images import ImageRejected, process_image

logger = logging.getLogger(__name__)

# What to search for each starter item. A clear English phrase for the item itself
# (the raw ingredient or a plain item), never a brand. Items not listed here
# are searched by their own name.
PRODUCT_TERMS = {
    "Toor dal": "toor dal pigeon peas lentils bowl",
    "Moong dal": "moong dal split green gram bowl",
    "Chana dal": "chana dal split chickpeas bowl",
    "Masoor dal": "masoor dal red lentils bowl",
    "Basmati rice": "basmati rice grains bowl",
    "Sona Masoori rice": "raw white rice grains",
    "Kolam rice": "uncooked rice grains scoop",
    "Classic salted chips": "potato chips bowl",
    "Masala chips": "spicy potato chips bowl",
    "Cream and onion chips": "potato chips snack bowl",
    "Tomato chips": "chips snack bowl",
    "Peri peri chips": "spicy chips snack",
    "Chilli lemon chips": "lemon chips snack",
    "Cheese chips": "cheese snack chips",
    "Corn puffs": "corn puffs snack",
    "Aloo bhujia": "indian namkeen snack bowl",
    "Wheat atta": "wheat flour bowl",
    "Besan": "gram flour besan bowl",
    "Maida": "white flour bowl",
    "Suji": "semolina rava bowl",
    "Sunflower oil": "sunflower oil bottle",
    "Mustard oil": "mustard oil glass",
    "Ghee": "ghee clarified butter jar",
    "Sugar": "white sugar bowl",
    "Salt": "salt crystals bowl",
    "Jaggery": "jaggery gud block",
    "Turmeric powder": "turmeric powder bowl",
    "Red chilli powder": "red chilli powder bowl",
    "Coriander powder": "coriander powder spoon",
    "Jeera": "cumin seeds bowl",
    "Garam masala": "garam masala spices bowl",
    "Mustard seeds": "mustard seeds bowl",
    "Tea leaves": "tea leaves dry bowl",
    "Instant noodles": "instant noodles bowl",
    "Glucose biscuits": "plain biscuits plate",
    "Marie biscuits": "tea biscuits plate",
    "Cream biscuits": "cream sandwich biscuits",
    "Salted crackers": "salted crackers plate",
    "Butter cookies": "butter cookies plate",
    "Milk": "milk glass bottle",
    "Curd": "curd yogurt bowl",
    "Paneer": "paneer cottage cheese cubes",
    "Butter": "butter block dish",
    "Eggs": "eggs carton",
    "Bread": "bread loaf sliced",
    "Cola drink": "cold drink glass ice",
    "Orange drink": "orange juice glass",
    "Lemon soda": "lemon soda glass",
    "Packaged water": "drinking water bottle",
    "Potato": "potato vegetable",
    "Onion": "onion vegetable",
    "Tomato": "tomato vegetable",
    "Bathing soap": "soap bar",
    "Detergent powder": "washing powder detergent",
    "Dish wash bar": "dish soap sponge",
    "Toothpaste": "toothpaste tube toothbrush",
    "Floor cleaner": "floor cleaner bottle",
    "Hand wash": "hand wash soap dispenser",
}

CATEGORY_TERMS = {
    "Dal": "lentils pulses variety",
    "Rice": "rice grains sack",
    "Chips and namkeen": "snacks chips namkeen",
    "Atta and flour": "wheat flour sack",
    "Oil and ghee": "cooking oil bottles",
    "Sugar and salt": "sugar salt bowls",
    "Spices": "indian spices bowls",
    "Tea and noodles": "tea leaves noodles",
    "Biscuits": "biscuits cookies",
    "Dairy": "milk dairy products",
    "Cold drinks": "cold drinks glasses",
    "Vegetables": "fresh vegetables market",
    "Soaps and cleaning": "soap cleaning products",
}

# A photo whose description has one of these words is probably about a brand,
# a sign or an advert, not the item itself, so it is skipped
SKIP_WORDS = ("logo", "brand", "sign", "billboard", "advert", "poster", "label", "banner", "storefront")

# Pause between items, so the script stays far below Pexels' 200 requests per hour
PAUSE_SECONDS = 1.5


def search_term(kind: str, name: str) -> str:
    """The Pexels search phrase for a product or category (its own name if it is not in our lists)."""
    table = PRODUCT_TERMS if kind == "product" else CATEGORY_TERMS
    return table.get(name, name)


def choose_photo(photos: list[dict]) -> dict | None:
    """
    Picks the best photo from search results: the first one that is not about a
    brand or a sign (by its description). If every photo is skipped, none is chosen.
    """
    for photo in photos:
        text = (photo.get("alt") or "").lower()
        if not any(word in text for word in SKIP_WORDS):
            return photo
    return None


def find_photo(term: str) -> dict | None:
    """Searches Pexels for square photos first, then any shape, and returns the chosen photo."""
    for orientation in ("square", None):
        photo = choose_photo(pexels.search_photos(term, per_page=15, orientation=orientation))
        if photo:
            return photo
    return None


def fill_one(shop_id: int, kind: str, item: dict) -> str:
    """
    Finds, downloads, resizes and saves a photo for one product or category.
    Returns a short result word: "added", "no photo found" or "skipped".
    """
    term = search_term(kind, item["name"])
    photo = find_photo(term)
    if photo is None:
        return "no photo found"
    try:
        processed = process_image(pexels.download_photo(photo))
    except ImageRejected:
        return "skipped"
    db.attach_image(
        shop_id, kind, item["id"], processed.data, processed.content_type, processed.width, processed.height,
        "pexels", photo["photographer"], photo["url"],
    )
    return "added"


def run(shop_id: int, kinds: list[str], item_id: int | None, force: bool, limit: int | None) -> None:
    """Goes through the products and categories and fills in the photos. Prints one line per item."""
    done = 0
    for kind in kinds:
        # Without --force, only items with no photo; with one chosen id, always that item
        items = db.list_items_for_images(shop_id, kind, only_missing=not force, item_id=item_id)
        print(f"{len(items)} {kind}(s) to do")
        for item in items:
            if limit is not None and done >= limit:
                print("Stopped at the limit.")
                return
            try:
                result = fill_one(shop_id, kind, item)
            except pexels.PexelsError as error:
                if error.code == "rate_limited":
                    print("Pexels says too many requests. Wait a while and run the script again, it continues where it stopped.")
                    return
                print(f"  {kind} {item['id']} {item['name']}: Pexels problem ({error.code})")
                if error.code == "bad_key":
                    return
                continue
            print(f"  {kind} {item['id']} {item['name']}: {result}")
            done += 1
            time.sleep(PAUSE_SECONDS)


def main() -> None:
    """Reads the command line and runs the script."""
    parser = argparse.ArgumentParser(description="Fill in missing product and category photos from Pexels.")
    add_shop_argument(parser)
    parser.add_argument("--product", type=int, help="only this product id (replaces its photo)")
    parser.add_argument("--category", type=int, help="only this category id (replaces its photo)")
    parser.add_argument("--force", action="store_true", help="also replace photos that already exist")
    parser.add_argument("--limit", type=int, help="stop after this many items")
    args = parser.parse_args()

    if not pexels.is_configured():
        print("PEXELS_API_KEY is empty. Get a free key at https://www.pexels.com/api/ , put it in .env and run this again.")
        return
    db.init_db()
    shop_id = shop_id_for(args.shop)

    if args.product is not None:
        run(shop_id, ["product"], args.product, True, args.limit)
    elif args.category is not None:
        run(shop_id, ["category"], args.category, True, args.limit)
    else:
        run(shop_id, ["product", "category"], None, args.force, args.limit)
    db.close_pool()


if __name__ == "__main__":
    logging.basicConfig(level=logging.WARNING)
    main()
