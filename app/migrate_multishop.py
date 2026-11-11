# migrate_multishop.py
# Job of this file: the ONE-TIME move from the one-shop database to the multi shop database.
#
#   python -m app.migrate_multishop             do it
#   python -m app.migrate_multishop --dry-run   do everything, then cancel (nothing is saved)
#
# What it does, all inside ONE transaction (if anything fails, nothing at all is changed):
#   1. Creates the shops and shop_recovery_codes tables.
#   2. Adds a shop_id column to every shop table (customers, transactions, reminders,
#      categories, products, orders, order_items, product_images).
#   3. Creates the shop "sharma-kirana" from the old settings in .env (SHOP_NAME,
#      SHOP_WHATSAPP_NUMBER, SHOP_ADDRESS, SHOP_PHONE, FREE_DELIVERY_ABOVE, OVERDUE_DAYS)
#      and ADMIN_PASSWORD (saved as an argon2 hash, never as text).
#   4. Gives ALL existing rows to that shop and prints how many rows moved per table.
#   5. Makes shop_id NOT NULL, swaps the old "unique name" indexes for per shop ones.
# It is safe to run again: a second run finds the shop and nothing left to move.
# It never deletes a row and never prints a password.

import argparse
import sys

import psycopg
from psycopg.rows import dict_row

from app import database as db
from app import shops
from app.config import DATABASE_URL, legacy_shop_settings
from app.shops import FIRST_SHOP_SLUG


# The old one-shop unique indexes. They are replaced by (shop_id, LOWER(name)) indexes.
OLD_INDEXES = ("customers_name_unique", "categories_name_unique")


class MigrationRefused(RuntimeError):
    """A setting is missing or wrong, so the migration stops before it changes anything."""


def _table_exists(conn, table: str) -> bool:
    """True if the table exists in the current schema."""
    row = conn.execute(
        "SELECT 1 FROM information_schema.tables WHERE table_schema = current_schema() AND table_name = %s",
        (table,),
    ).fetchone()
    return row is not None


def check_legacy_settings(settings: dict) -> dict:
    """
    Cleans the old .env settings with the same rules as a new shop (so a bad WhatsApp number
    stops the migration instead of creating a broken shop). Raises MigrationRefused.
    """
    if not settings.get("password"):
        raise MigrationRefused("ADMIN_PASSWORD is empty in .env. It becomes the password of the first shop.")
    try:
        profile = shops.check_profile(
            {
                "name": settings["name"],
                "owner_name": settings["name"],  # there was no owner name before; the owner can change it in Settings
                "whatsapp_number": settings["whatsapp_number"],
                "address": settings.get("address"),
                "phone": settings.get("phone"),
                "free_delivery_above": settings["free_delivery_above"],
                "overdue_days": settings["overdue_days"],
            }
        )
    except shops.ShopInvalid as error:
        raise MigrationRefused(f"The old .env setting for '{error.field}' is not usable: {error.message}") from error
    return profile


def migrate(conn, settings: dict, slug: str = FIRST_SHOP_SLUG) -> list[tuple[str, int]]:
    """
    Runs the migration on an open connection (the caller owns the transaction).
    Returns [(table, rows moved), ...] with one entry per shop table.
    """
    shop = conn.execute("SELECT id FROM shops WHERE slug = %s", (slug,)).fetchone() if _table_exists(conn, "shops") else None

    for statement in db.SHOP_ACCOUNT_STATEMENTS:
        conn.execute(statement)

    # The shop that receives the old rows
    if shop is None:
        profile = check_legacy_settings(settings)
        shop = conn.execute(
            "INSERT INTO shops (slug, name, owner_name, whatsapp_number, address, phone, "
            "free_delivery_above, overdue_days, password_hash) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s) RETURNING id",
            (
                slug, profile["name"], profile["owner_name"], profile["whatsapp_number"], profile["address"],
                profile["phone"], profile["free_delivery_above"], profile["overdue_days"],
                shops.hash_secret(settings["password"]),
            ),
        ).fetchone()
    shop_id = shop["id"]

    moved: list[tuple[str, int]] = []
    for table in db.SHOP_TABLES:
        if not _table_exists(conn, table):
            moved.append((table, 0))  # a table that does not exist yet is created below, already with shop_id
            continue
        conn.execute(f"ALTER TABLE {table} ADD COLUMN IF NOT EXISTS shop_id INTEGER REFERENCES shops(id)")
        result = conn.execute(f"UPDATE {table} SET shop_id = %s WHERE shop_id IS NULL", (shop_id,))
        moved.append((table, result.rowcount))
        conn.execute(f"ALTER TABLE {table} ALTER COLUMN shop_id SET NOT NULL")

    for index in OLD_INDEXES:
        conn.execute(f"DROP INDEX IF EXISTS {index}")

    # Creates anything that is still missing (new tables, the per shop indexes, the stock column)
    for statement in db.TABLE_STATEMENTS:
        conn.execute(statement)

    # A last check: no row may be left without a shop
    for table in db.SHOP_TABLES:
        left = conn.execute(f"SELECT COUNT(*)::int AS count FROM {table} WHERE shop_id IS NULL").fetchone()["count"]
        if left:
            raise MigrationRefused(f"{left} rows in {table} still have no shop. Nothing was changed.")
    return moved


def run(dry_run: bool = False) -> int:
    """The command line entry: connects, migrates, prints the summary. Returns the exit code."""
    settings = legacy_shop_settings()
    try:
        with psycopg.connect(DATABASE_URL, row_factory=dict_row) as conn:
            conn.execute("SET TIME ZONE 'Asia/Kolkata'")
            try:
                with conn.transaction():
                    moved = migrate(conn, settings)
                    if dry_run:
                        raise _DryRun()
            except _DryRun:
                pass
    except MigrationRefused as error:
        print(f"Stopped, nothing was changed: {error}")
        return 1

    if dry_run:
        print(f"DRY RUN (cancelled at the end, nothing was saved). Shop '{FIRST_SHOP_SLUG}' would get these rows:")
    else:
        print(f"Done. Shop '{FIRST_SHOP_SLUG}' now owns the old data. Rows moved per table:")
    for table, count in moved:
        print(f"  {table:<16} {count}")
    print(f"  {'total':<16} {sum(count for _, count in moved)}")
    return 0


class _DryRun(Exception):
    """Raised at the end of a dry run, to roll the transaction back."""


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Move the one-shop database to the multi shop layout (one time).")
    parser.add_argument("--dry-run", action="store_true", help="do everything, then cancel without saving")
    sys.exit(run(dry_run=parser.parse_args().dry_run))
