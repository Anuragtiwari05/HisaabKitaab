# translate_catalogue.py
# Job of this file: a script that writes the Hindi and Marathi names of every
# category and product, using Gemini (the normal chat model, which also works on
# the free Gemini plan). It asks for the natural names people really say in a
# shop, for example "Toor dal" as "तूर दाल" and "Basmati rice" as "बासमती चावल".
#
# Run it from the project folder:
#   python -m app.translate_catalogue          only the names that are still missing
#   python -m app.translate_catalogue --force  write every name again (replaces edits!)
#
# Names the shopkeeper already typed on /admin/products are never replaced
# (unless --force). If a translation is missing, the shop simply shows the English name.

import argparse
import logging
import re

from pydantic import BaseModel

from app import database as db
from app.cli import add_shop_argument, shop_id_for
from app.llm import ask_structured

logger = logging.getLogger(__name__)

# How many names are sent to the model at once
BATCH_SIZE = 20

SYSTEM = """You translate names of items sold in an Indian kirana (grocery) shop.
For each English name give the NATURAL name that shopkeepers and customers really say:
- hindi: Hindi in Devanagari, for example "Toor dal" becomes "तूर दाल", "Basmati rice" becomes "बासमती चावल".
- marathi: Marathi in Devanagari, for example "Rice" becomes "तांदूळ", "Sugar" becomes "साखर".
Keep names short. Use the everyday word, not a textbook word. If everyone says the English word
(for example "Biscuits", "Toothpaste"), write the English word in Devanagari letters.
Do not add quantities, units, brackets, punctuation or explanations.
Return one entry for EVERY name, with the english field copied exactly as given."""

# A name must contain at least one Devanagari letter to be accepted
DEVANAGARI = re.compile("[ऀ-ॿ]")


class NameTranslation(BaseModel):
    """One name in three languages."""

    english: str
    hindi: str
    marathi: str


class Translations(BaseModel):
    """The model's answer: one entry per name."""

    items: list[NameTranslation]


def clean_name(text: str) -> str | None:
    """
    Tidies a translated name: one line, no dash characters, and it must hold
    Devanagari letters. Returns None when the name is not usable.
    """
    cleaned = " ".join(text.replace(chr(0x2014), " ").replace(chr(0x2013), " ").split())  # no dash characters
    return cleaned if cleaned and DEVANAGARI.search(cleaned) else None


def translate_batch(names: list[str]) -> dict[str, tuple[str | None, str | None]]:
    """
    Asks Gemini for the Hindi and Marathi names of up to BATCH_SIZE English names.
    Returns {english name: (hindi or None, marathi or None)}.
    """
    prompt = "Names:\n" + "\n".join(f"- {name}" for name in names)
    result = ask_structured(Translations, SYSTEM, prompt)
    found: dict[str, tuple[str | None, str | None]] = {}
    for entry in result.items if result else []:
        found[entry.english.strip()] = (clean_name(entry.hindi), clean_name(entry.marathi))
    return found


def run(shop_id: int, force: bool = False) -> dict:
    """Translates the categories and products that need it. Returns the counts {"saved", "missing"}."""
    counts = {"saved": 0, "missing": 0}
    for kind in ("category", "product"):
        items = db.list_items_to_translate(shop_id, kind, only_missing=not force)
        print(f"{len(items)} {kind}(s) to translate")
        # The same English name (for example two sizes of Wheat atta) is asked only once
        unique = sorted({item["name"] for item in items})
        answers: dict[str, tuple[str | None, str | None]] = {}
        for start in range(0, len(unique), BATCH_SIZE):
            answers.update(translate_batch(unique[start:start + BATCH_SIZE]))
        for item in items:
            hindi, marathi = answers.get(item["name"], (None, None))
            if hindi is None and marathi is None:
                counts["missing"] += 1
                print(f"  {kind} {item['id']} {item['name']}: no translation")
                continue
            db.set_translations(shop_id, kind, item["id"], hindi, marathi, overwrite=force)
            counts["saved"] += 1
            print(f"  {kind} {item['id']} {item['name']}: {hindi} | {marathi}")
    return counts


def main() -> None:
    """Reads the command line, runs the script and prints the final count."""
    parser = argparse.ArgumentParser(description="Write Hindi and Marathi names of the shop items with Gemini.")
    add_shop_argument(parser)
    parser.add_argument("--force", action="store_true", help="write every name again, replacing saved ones")
    args = parser.parse_args()
    db.init_db()
    counts = run(shop_id_for(args.shop), force=args.force)
    print(f"\nDone: {counts['saved']} items saved, {counts['missing']} without a translation.")
    db.close_pool()


if __name__ == "__main__":
    logging.basicConfig(level=logging.WARNING)
    main()
