# generate_images.py
# Job of this file: a script that draws a picture for every category and product
# with the Gemini image model (see image_ai.py) and saves it through the normal
# photo pipeline: resized to 600 x 600, converted to WebP, stored in the
# product_images table (source "ai", with the prompt) and linked with image_id.
#
# Run it from the project folder:
#   python -m app.generate_images                  every category and product without a picture
#   python -m app.generate_images --product 12     draw product 12 again (replaces its picture)
#   python -m app.generate_images --category 3     draw category 3 again
#   python -m app.generate_images --limit 5        stop after 5 pictures (a cheap first test)
#   python -m app.generate_images --no-check       skip the "does it contain text?" check
#
# It only fills what is missing, so it is safe to run again. It waits between
# requests, retries politely when Google says "too many requests", and draws a
# picture again (up to 2 more times) when the check finds text or a logo in it.
# COST: image models are paid. About 3.4 US cents per picture, so the 13 categories and
# 60 starter products are about 2.5 US dollars, plus a few redraws. The free Gemini
# plan allows no image requests at all: the script then stops with a clear message.

import argparse
import logging
import time

from app import database as db
from app.cli import add_shop_argument, shop_id_for
from app import image_ai
from app.config import IMAGE_MODEL
from app.image_ai import AiImageError
from app.images import ImageRejected, process_image

logger = logging.getLogger(__name__)

# Seconds to wait between two pictures, so the script stays below the rate limit
PAUSE_SECONDS = 3
# How many times to wait and try again after "too many requests" or a server problem
MAX_RETRIES = 4
# How many times a picture with text or a logo in it is drawn again
MAX_REDRAWS = 2


class StopScript(Exception):
    """The script cannot continue (no paid plan, bad key...). The message is shown to the user."""


def draw(prompt: str, check: bool, sleep=time.sleep) -> tuple[bytes, str] | None:
    """
    Draws one picture for the prompt, waiting and retrying on rate limits and server
    problems. With `check`, a picture that shows text or a logo is drawn again.
    Returns (picture bytes, mime type) or None if no picture could be made for THIS item.
    Raises StopScript when no item can work (no paid plan, wrong key, wrong model).
    """
    attempts = 0
    redraws = 0
    while True:
        try:
            picture = image_ai.generate_image(prompt)
        except AiImageError as error:
            if error.code == "no_quota":
                raise StopScript(
                    "Google refused: image models need a PAID Gemini plan, and this key is on the free plan "
                    "(limit: 0 requests per day). Turn on billing for the key's project in Google AI Studio, "
                    "then run this script again."
                )
            if error.code == "bad_key":
                raise StopScript("Google did not accept GEMINI_API_KEY.")
            if error.code == "bad_request":
                raise StopScript(f"Google did not accept the request. Is IMAGE_MODEL ({IMAGE_MODEL}) a current image model? {error.detail}")
            if error.code in ("rate_limited", "unavailable") and attempts < MAX_RETRIES:
                attempts += 1
                wait = min(error.retry_after or 15 * attempts, 90)
                print(f"    waiting {wait} s ({error.code}), try {attempts} of {MAX_RETRIES}")
                sleep(wait)
                continue
            return None  # no_image, or out of retries: skip this item
        mime = "image/jpeg" if picture[:3] == b"\xff\xd8\xff" else "image/png"
        if check and redraws < MAX_REDRAWS and not image_ai.looks_clean(picture, mime):
            redraws += 1
            print(f"    the picture shows text or a logo, drawing it again ({redraws} of {MAX_REDRAWS})")
            continue
        return picture, mime


def make_one(shop_id: int, kind: str, item: dict, check: bool) -> str:
    """
    Draws, resizes and saves the picture of one category or product.
    Returns a short result word: "added" or "failed".
    """
    subject = image_ai.subject_for(kind, item["name"])
    prompt = image_ai.build_prompt(subject)
    result = draw(prompt, check)
    if result is None:
        return "failed"
    try:
        processed = process_image(result[0])
    except ImageRejected:
        return "failed"
    db.attach_image(
        shop_id, kind, item["id"], processed.data, processed.content_type, processed.width, processed.height,
        "ai", prompt=prompt,
    )
    return "added"


def run(shop_id: int, kinds: list[str], item_id: int | None, force: bool, limit: int | None, check: bool) -> dict:
    """
    Goes through the categories and products and draws what is missing. Prints one
    line per item and returns the counts {"added", "failed"}.
    """
    counts = {"added": 0, "failed": 0}
    done = 0
    for kind in kinds:
        items = db.list_items_for_images(shop_id, kind, only_missing=not force, item_id=item_id)
        print(f"{len(items)} {kind}(s) to draw")
        for item in items:
            if limit is not None and done >= limit:
                print("Stopped at the limit.")
                return counts
            result = make_one(shop_id, kind, item, check)
            counts[result] += 1
            print(f"  {kind} {item['id']} {item['name']}: {result}")
            done += 1
            time.sleep(PAUSE_SECONDS)
    return counts


def main() -> None:
    """Reads the command line, runs the script and prints the final count."""
    parser = argparse.ArgumentParser(description="Draw missing category and product pictures with Gemini.")
    add_shop_argument(parser)
    parser.add_argument("--product", type=int, help="only this product id (replaces its picture)")
    parser.add_argument("--category", type=int, help="only this category id (replaces its picture)")
    parser.add_argument("--force", action="store_true", help="draw every picture again, even those that exist")
    parser.add_argument("--limit", type=int, help="stop after this many pictures")
    parser.add_argument("--no-check", action="store_true", help="do not check pictures for text and logos")
    args = parser.parse_args()

    db.init_db()
    shop_id = shop_id_for(args.shop)
    check = not args.no_check
    try:
        if args.product is not None:
            counts = run(shop_id, ["product"], args.product, True, args.limit, check)
        elif args.category is not None:
            counts = run(shop_id, ["category"], args.category, True, args.limit, check)
        else:
            counts = run(shop_id, ["category", "product"], None, args.force, args.limit, check)
    except StopScript as stop:
        print(f"\nSTOPPED: {stop}")
        db.close_pool()
        return
    print(f"\nDone with model {IMAGE_MODEL}: {counts['added']} pictures added, {counts['failed']} failed.")
    db.close_pool()


if __name__ == "__main__":
    logging.basicConfig(level=logging.WARNING)
    main()
