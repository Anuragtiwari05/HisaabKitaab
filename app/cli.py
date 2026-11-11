# cli.py
# Job of this file: the one small helper that the command line scripts share
# (fetch_images, generate_images, translate_catalogue, commons_images, main.py).
# Every script works on ONE shop, chosen with  --shop <Shop ID>  (default: sharma-kirana).

import argparse

from app import database as db
from app.shops import FIRST_SHOP_SLUG, clean_slug


def add_shop_argument(parser: argparse.ArgumentParser) -> None:
    """Adds the --shop option to a script."""
    parser.add_argument("--shop", default=FIRST_SHOP_SLUG, help=f"the Shop ID to work on (default: {FIRST_SHOP_SLUG})")


def shop_id_for(slug: str) -> int:
    """The id of the shop with this Shop ID. Stops the script with a clear message when there is none."""
    shop = db.get_shop_by_slug(clean_slug(slug))
    if shop is None:
        raise SystemExit(f"There is no shop with the Shop ID '{slug}'.")
    return shop["id"]
