# static_images.py
# Job of this file: pictures that live as FILES in the website's images folder,
# next to the pages, instead of in the database.
#   frontend/public/images/categories/<name>.webp   a category picture
#   frontend/public/images/products/<name>.webp     a product picture
# <name> is the English name in lower case with dashes, for example
# "Chips and namkeen" becomes chips-and-namkeen.webp. The files are part of the
# repository, so they are deployed together with the site and never lost.
# A picture that the shopkeeper uploads or draws on the Products page (stored in the
# database) always wins over the file. No file and no database picture means the
# letter tile.
# Plain Python, no database.

import re
from pathlib import Path

from app.config import BASE_DIR

# The built website (what is really served). "public/images" is copied into it by the build.
IMAGES_DIR = BASE_DIR / "frontend" / "out" / "images"

_FOLDERS = {"category": "categories", "product": "products"}


def slugify(name: str) -> str:
    """'Chips and namkeen' becomes 'chips-and-namkeen' (lower case letters and digits, joined by dashes)."""
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def static_image_url(kind: str, name: str, folder: Path | None = None) -> str | None:
    """
    The web address of the picture file of a category or product, for example
    /images/categories/rice.webp, or None when there is no such file.
    `kind` is "category" or "product". `folder` is only given by tests.
    """
    slug = slugify(name)
    if not slug:
        return None
    root = folder if folder is not None else IMAGES_DIR
    if (root / _FOLDERS[kind] / f"{slug}.webp").is_file():
        return f"/images/{_FOLDERS[kind]}/{slug}.webp"
    return None
