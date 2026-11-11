# test_multishop_db.py
# Job of this file: test the REAL SQL of the multi shop database on a real PostgreSQL database.
# The normal tests use fakes; these prove that the SQL itself keeps shops apart, that stock goes
# down once, and that python -m app.migrate_multishop moves the old one-shop data safely and
# can run twice.
#
# It is switched off by default (a normal "pytest" skips it). Run it on purpose with:
#     set HK_INTEGRATION=1        (PowerShell:  $env:HK_INTEGRATION = "1")
#     python -m pytest tests/integration -q
# It uses the DATABASE_URL from your .env, but works ONLY inside a temporary schema that it
# creates and drops again (named hk_test_<random>), so your real tables are never touched.

import os
import uuid
from contextlib import contextmanager

import psycopg
import pytest
from dotenv import dotenv_values
from psycopg.rows import dict_row

from app import database as db
from app import migrate_multishop, shops
from app.config import BASE_DIR
from tests.integration.old_schema import OLD_SCHEMA_STATEMENTS

pytestmark = pytest.mark.skipif(
    os.environ.get("HK_INTEGRATION") != "1", reason="real database tests: set HK_INTEGRATION=1 to run them"
)


def real_database_url() -> str:
    """The DATABASE_URL from .env (conftest replaced the one in the environment by a dummy)."""
    return dotenv_values(BASE_DIR / ".env", encoding="utf-8-sig")["DATABASE_URL"]


@pytest.fixture(scope="module")
def scratch_connection():
    """One connection whose search_path is a fresh temporary schema. The schema is dropped at the end."""
    schema = f"hk_test_{uuid.uuid4().hex[:10]}"
    conn = psycopg.connect(real_database_url(), row_factory=dict_row)
    conn.execute(f'CREATE SCHEMA "{schema}"')
    conn.execute(f'SET search_path TO "{schema}"')
    conn.execute("SET TIME ZONE 'Asia/Kolkata'")
    conn.commit()
    try:
        yield conn
    finally:
        conn.rollback()
        conn.execute(f'DROP SCHEMA "{schema}" CASCADE')
        conn.commit()
        conn.close()


def use_connection(monkeypatch: pytest.MonkeyPatch, conn) -> None:
    """Makes database.py use this one connection (it commits after each call, rolls back on an error)."""

    @contextmanager
    def borrowed():
        try:
            yield conn
            conn.commit()
        except BaseException:
            conn.rollback()
            raise

    monkeypatch.setattr(db, "get_connection", borrowed)


@pytest.fixture(scope="module")
def schema_ready(scratch_connection):
    """The multi shop tables, created the way a brand new database gets them."""
    original = db.get_connection

    @contextmanager
    def borrowed():
        try:
            yield scratch_connection
            scratch_connection.commit()
        except BaseException:
            scratch_connection.rollback()
            raise

    db.get_connection = borrowed
    try:
        db.init_db()
    finally:
        db.get_connection = original
    return scratch_connection


@pytest.fixture
def conn(schema_ready, monkeypatch: pytest.MonkeyPatch):
    """The scratch connection, plugged into database.py for one test."""
    use_connection(monkeypatch, schema_ready)
    return schema_ready


def new_shop(slug: str | None = None, **settings) -> dict:
    """Creates a shop with a random Shop ID (so tests never collide) and returns it."""
    slug = slug or f"t-{uuid.uuid4().hex[:8]}"
    return db.create_shop(
        slug, f"Shop {slug}", "Owner", "919876543210", shops.hash_secret("password-1"),
        [shops.hash_recovery_code(code) for code in shops.new_recovery_codes()], **settings,
    )


@pytest.fixture
def two_shops(conn):
    """Two shops, removed with all their rows after the test."""
    a, b = new_shop(), new_shop()
    yield a, b
    db.delete_shop(a["id"])
    db.delete_shop(b["id"])


# ======================================================================
# 1. The structure
# ======================================================================
def test_every_shop_table_has_a_required_shop_id(conn) -> None:
    for table in db.SHOP_TABLES:
        column = conn.execute(
            "SELECT is_nullable FROM information_schema.columns "
            "WHERE table_schema = current_schema() AND table_name = %s AND column_name = 'shop_id'",
            (table,),
        ).fetchone()
        assert column is not None, table
        assert column["is_nullable"] == "NO", table


def test_every_shop_table_has_a_shop_id_index(conn) -> None:
    indexed = {
        row["tablename"]
        for row in conn.execute(
            "SELECT tablename FROM pg_indexes WHERE schemaname = current_schema() AND indexdef ILIKE '%(shop_id%'"
        ).fetchall()
    }
    assert set(db.SHOP_TABLES) <= indexed


def test_the_old_one_shop_unique_indexes_do_not_exist(conn) -> None:
    names = {row["indexname"] for row in conn.execute("SELECT indexname FROM pg_indexes WHERE schemaname = current_schema()").fetchall()}
    assert "customers_name_unique" not in names and "categories_name_unique" not in names
    assert {"customers_shop_name_unique", "categories_shop_name_unique"} <= names


def test_a_shop_id_must_exist_and_be_unique(conn) -> None:
    shop = new_shop("unique-check")
    try:
        with pytest.raises(psycopg.errors.UniqueViolation):
            new_shop("unique-check")
        with pytest.raises(psycopg.errors.ForeignKeyViolation):
            db.add_customer(987654321, "Nobody")
    finally:
        db.delete_shop(shop["id"])


# ======================================================================
# 2. Per shop names
# ======================================================================
def test_two_shops_may_use_the_same_customer_and_category_names(two_shops) -> None:
    a, b = two_shops
    db.add_customer(a["id"], "Sharma")
    db.add_customer(b["id"], "sharma")
    db.add_category(a["id"], "Dal")
    db.add_category(b["id"], "Dal")
    with pytest.raises(psycopg.errors.UniqueViolation):
        db.add_customer(a["id"], "SHARMA")  # the same name in the SAME shop is still one customer
    with pytest.raises(psycopg.errors.UniqueViolation):
        db.add_category(b["id"], "dal")


# ======================================================================
# 3. The khata: customers, transactions, reminders, bills
# ======================================================================
def test_customers_and_the_khata_are_separate(two_shops) -> None:
    a, b = two_shops
    alice = db.add_customer(a["id"], "Alice", "919111111111")
    bob = db.add_customer(b["id"], "Bob")
    db.add_transaction(a["id"], alice["id"], "credit", 500, "dal")
    db.add_transaction(a["id"], alice["id"], "payment", 200)

    assert db.find_customer(b["id"], "Alice") is None
    assert [c["name"] for c in db.get_all_customers(a["id"])] == ["Alice"]
    assert [c["name"] for c in db.get_all_customers(b["id"])] == ["Bob"]
    assert db.get_customer_summary(a["id"], "alice")["balance"] == 300
    assert db.get_customer_summary(b["id"], "alice") is None
    assert [c["name"] for c in db.get_top_dues(a["id"])] == ["Alice"]
    assert db.get_top_dues(b["id"]) == []
    assert db.get_customer_by_id(b["id"], alice["id"]) is None
    assert db.get_history(b["id"], alice["id"]) == []
    assert db.get_bill_data(b["id"], alice["id"]) is None
    assert db.get_bill_data(a["id"], alice["id"])["customer"]["name"] == "Alice"
    assert sum(row["credit"] for row in db.get_daily_totals(a["id"])) == 500
    assert db.get_daily_totals(b["id"]) == []
    assert bob["id"] != alice["id"]


def test_a_shop_cannot_write_to_another_shops_customer(two_shops) -> None:
    a, b = two_shops
    alice = db.add_customer(a["id"], "Alice", "919111111111")
    with pytest.raises(ValueError):
        db.add_transaction(b["id"], alice["id"], "credit", 100)
    with pytest.raises(ValueError):
        db.add_reminder(b["id"], alice["id"], "pay up")
    db.update_phone(b["id"], alice["id"], "919222222222")
    db.update_address(b["id"], alice["id"], "stolen road")
    still = db.get_customer_by_id(a["id"], alice["id"])
    assert still["phone"] == "919111111111" and still["address"] is None
    assert db.get_history(a["id"], alice["id"]) == []  # nothing was written


def test_overdue_uses_the_shops_own_customers_and_days(two_shops) -> None:
    a, b = two_shops
    alice = db.add_customer(a["id"], "Alice")
    db.add_transaction(a["id"], alice["id"], "credit", 900, "old", created_at="2026-01-01T10:00:00+05:30")
    assert [c["name"] for c in db.get_overdue_customers(a["id"], 30)] == ["Alice"]
    assert db.get_overdue_customers(b["id"], 30) == []


def test_reminders_are_listed_and_changed_per_shop(two_shops) -> None:
    a, b = two_shops
    alice = db.add_customer(a["id"], "Alice")
    reminder_id = db.add_reminder(a["id"], alice["id"], "please pay")
    db.update_reminder_status(b["id"], reminder_id, "sent")  # another shop: no effect
    assert db.list_reminders(a["id"])[0]["status"] == "drafted"
    assert db.list_reminders(b["id"]) == []
    db.update_reminder_status(a["id"], reminder_id, "sent")
    assert db.list_reminders(a["id"])[0]["status"] == "sent"


# ======================================================================
# 4. Categories, products, pictures
# ======================================================================
def test_catalogues_are_separate(two_shops) -> None:
    a, b = two_shops
    dal = db.add_category(a["id"], "Dal")
    rice = db.add_category(b["id"], "Rice")
    toor = db.add_product(a["id"], dal["id"], "Toor dal", 140, "1 kg")
    basmati = db.add_product(b["id"], rice["id"], "Basmati rice", 85, "1 kg")

    assert [c["name"] for c in db.get_catalogue(a["id"])] == ["Dal"]
    assert [p["name"] for c in db.get_catalogue(b["id"]) for p in c["products"]] == ["Basmati rice"]
    assert [p["name"] for p in db.list_all_products(a["id"])] == ["Toor dal"]
    assert db.get_products_by_ids(b["id"], [toor["id"], basmati["id"]]).keys() == {basmati["id"]}
    assert db.get_product(b["id"], toor["id"]) is None
    assert [c["name"] for c in db.list_categories(b["id"])] == ["Rice"]


def test_a_shop_cannot_change_or_delete_another_shops_catalogue(two_shops) -> None:
    a, b = two_shops
    dal = db.add_category(a["id"], "Dal")
    toor = db.add_product(a["id"], dal["id"], "Toor dal", 140, "1 kg")
    mine = db.add_category(b["id"], "Mine")
    assert db.add_product(b["id"], dal["id"], "Sneaky", 1, "1 kg") is None  # not into a category of shop A
    assert db.update_product(b["id"], toor["id"], {"price": 1}) is None
    assert db.delete_product(b["id"], toor["id"]) is False
    assert db.move_product(b["id"], toor["id"], "down") is False
    assert db.update_category(b["id"], dal["id"], {"name": "Hacked"}) is None
    assert db.delete_category(b["id"], dal["id"]) == "not_found"
    assert db.move_category(b["id"], dal["id"], "up") is False
    assert db.get_product(a["id"], toor["id"])["price"] == 140
    # A product of shop B cannot be moved into a category of shop A either
    own = db.add_product(b["id"], mine["id"], "Own", 5, "1 kg")
    assert db.update_product(b["id"], own["id"], {"category_id": dal["id"]}) is None
    assert db.get_product(b["id"], own["id"])["category_id"] == mine["id"]


def test_moving_in_one_shop_does_not_renumber_the_other(two_shops) -> None:
    a, b = two_shops
    for name in ("One", "Two", "Three"):
        db.add_category(a["id"], name)
        db.add_category(b["id"], name)
    before = [(c["name"], c["sort_order"]) for c in db.list_categories(b["id"])]
    first = db.list_categories(a["id"])[0]
    assert db.move_category(a["id"], first["id"], "down") is True
    assert [c["name"] for c in db.list_categories(a["id"])] == ["Two", "One", "Three"]
    assert [(c["name"], c["sort_order"]) for c in db.list_categories(b["id"])] == before


def test_pictures_belong_to_one_shop(two_shops) -> None:
    a, b = two_shops
    dal = db.add_category(a["id"], "Dal")
    toor = db.add_product(a["id"], dal["id"], "Toor dal", 140, "1 kg")
    assert db.attach_image(b["id"], "product", toor["id"], b"x", "image/webp", 1, 1, "upload") is None
    image_id = db.attach_image(a["id"], "product", toor["id"], b"webp-bytes", "image/webp", 1, 1, "upload")
    assert image_id and bytes(db.get_image(image_id)["data"]) == b"webp-bytes"
    assert db.remove_image(b["id"], "product", toor["id"]) is False
    assert db.get_catalogue(a["id"])[0]["products"][0]["image_id"] == image_id
    owner = conn_value("SELECT shop_id FROM product_images WHERE id = %s", (image_id,))
    assert owner == a["id"]
    assert db.remove_image(a["id"], "product", toor["id"]) is True


def conn_value(sql: str, params: tuple):
    """The first column of the first row of a query (a small helper for the checks above)."""
    with db.get_connection() as conn:
        row = conn.execute(sql, params).fetchone()
    return next(iter(row.values())) if row else None


def test_translations_and_the_picture_lists_are_per_shop(two_shops) -> None:
    a, b = two_shops
    dal = db.add_category(a["id"], "Dal")
    toor = db.add_product(a["id"], dal["id"], "Toor dal", 140, "1 kg")
    db.set_translations(b["id"], "product", toor["id"], "x", "y", overwrite=True)  # another shop: no effect
    assert db.list_items_to_translate(a["id"], "product")[0]["name_hi"] is None
    db.set_translations(a["id"], "product", toor["id"], "तूर दाल", "तूर डाळ")
    assert db.list_items_to_translate(a["id"], "product", only_missing=False)[0]["name_mr"] == "तूर डाळ"
    assert db.list_items_to_translate(b["id"], "product", only_missing=False) == []
    assert [i["name"] for i in db.list_items_for_images(a["id"], "product")] == ["Toor dal"]
    assert db.list_items_for_images(b["id"], "product") == []


def test_the_starter_catalogue_goes_to_one_shop_only_once(two_shops) -> None:
    a, b = two_shops
    assert db.seed_catalogue(a["id"]) == 60
    assert db.seed_catalogue(a["id"]) == 0
    assert db.get_catalogue(b["id"]) == []
    assert db.seed_catalogue(b["id"]) == 60
    assert len(db.list_all_products(a["id"])) == len(db.list_all_products(b["id"])) == 60


# ======================================================================
# 5. Orders and stock
# ======================================================================
def make_order(shop_id: int, lines: list[tuple[dict, int]], phone: str = "919876543210") -> dict:
    """Saves an order for these (product, quantity) pairs."""
    rows = [
        {"product_id": p["id"], "product_name": p["name"], "unit": p["unit"], "price": p["price"],
         "quantity": q, "line_total": p["price"] * q}
        for p, q in lines
    ]
    return db.create_order(shop_id, "Rahul", phone, "12 Shanti Nagar", None, None, sum(r["line_total"] for r in rows), rows)


def test_orders_are_separate(two_shops) -> None:
    a, b = two_shops
    dal = db.add_category(a["id"], "Dal")
    toor = db.add_product(a["id"], dal["id"], "Toor dal", 140, "1 kg")
    order = make_order(a["id"], [(toor, 2)])
    assert [o["id"] for o in db.list_orders(a["id"])] == [order["id"]]
    assert db.list_orders(b["id"]) == []
    assert db.get_order(b["id"], order["id"]) is None
    assert db.get_order(a["id"], order["id"])["items"][0]["product_name"] == "Toor dal"
    assert db.set_order_status(b["id"], order["id"], "cancelled") is False
    assert db.get_order(a["id"], order["id"])["status"] == "new"
    assert db.claim_order_for_khata(b["id"], order["id"]) is False
    assert db.claim_order_for_khata(a["id"], order["id"]) is True
    assert db.claim_order_for_khata(a["id"], order["id"]) is False  # only once
    assert db.count_orders_by_status(a["id"]) == {"new": 1} and db.count_orders_by_status(b["id"]) == {}
    assert db.count_recent_orders_by_phone(a["id"], "919876543210") == 1
    assert db.count_recent_orders_by_phone(b["id"], "919876543210") == 0
    assert len(db.get_recent_order_totals(a["id"])) == 1 and db.get_recent_order_totals(b["id"]) == []


def stock_of(shop_id: int, product_id: int):
    return db.get_product(shop_id, product_id)["stock_quantity"]


def test_stock_goes_down_once_when_the_order_is_confirmed_and_comes_back_on_cancel(two_shops) -> None:
    a, _b = two_shops
    cat = db.add_category(a["id"], "Dal")
    counted = db.add_product(a["id"], cat["id"], "Eggs", 8, "1 piece", stock_quantity=10)
    free = db.add_product(a["id"], cat["id"], "Salt", 25, "1 kg")  # not counted
    assert free["stock_quantity"] is None
    order = make_order(a["id"], [(counted, 3), (free, 2)])
    assert stock_of(a["id"], counted["id"]) == 10  # a new order changes nothing yet

    db.set_order_status(a["id"], order["id"], "confirmed")
    assert stock_of(a["id"], counted["id"]) == 7
    db.set_order_status(a["id"], order["id"], "confirmed")  # tapping again does not take it off twice
    db.set_order_status(a["id"], order["id"], "delivered")
    assert stock_of(a["id"], counted["id"]) == 7
    assert stock_of(a["id"], free["id"]) is None  # a product that is not counted stays that way

    db.set_order_status(a["id"], order["id"], "cancelled")
    assert stock_of(a["id"], counted["id"]) == 10
    db.set_order_status(a["id"], order["id"], "cancelled")
    assert stock_of(a["id"], counted["id"]) == 10
    db.set_order_status(a["id"], order["id"], "confirmed")
    assert stock_of(a["id"], counted["id"]) == 7


def test_a_product_with_no_stock_left_is_sold_out_and_comes_back_when_restocked(two_shops) -> None:
    a, _b = two_shops
    cat = db.add_category(a["id"], "Dairy")
    eggs = db.add_product(a["id"], cat["id"], "Eggs", 8, "1 piece", stock_quantity=2)
    order = make_order(a["id"], [(eggs, 2)])
    db.set_order_status(a["id"], order["id"], "confirmed")
    assert stock_of(a["id"], eggs["id"]) == 0
    assert db.get_product(a["id"], eggs["id"])["is_available"] is False  # customers see it as out of stock
    assert db.get_catalogue(a["id"])[0]["products"][0]["is_available"] is False
    assert db.get_catalogue(a["id"])[0]["products"][0]["switched_on"] is True  # the owner's own switch is untouched
    assert db.list_all_products(a["id"])[0]["is_available"] is False
    db.update_product(a["id"], eggs["id"], {"stock_quantity": 12})
    assert db.get_product(a["id"], eggs["id"])["is_available"] is True
    db.update_product(a["id"], eggs["id"], {"stock_quantity": None})  # stop counting
    assert stock_of(a["id"], eggs["id"]) is None


def test_confirming_cannot_make_the_stock_negative(two_shops) -> None:
    a, _b = two_shops
    cat = db.add_category(a["id"], "Dairy")
    eggs = db.add_product(a["id"], cat["id"], "Eggs", 8, "1 piece", stock_quantity=1)
    order = make_order(a["id"], [(eggs, 5)])  # more than is left (the shop stock changed after the customer ordered)
    db.set_order_status(a["id"], order["id"], "confirmed")
    assert stock_of(a["id"], eggs["id"]) == 0


def test_stock_of_another_shop_is_not_touched(two_shops) -> None:
    a, b = two_shops
    cat_a, cat_b = db.add_category(a["id"], "Dairy"), db.add_category(b["id"], "Dairy")
    eggs_a = db.add_product(a["id"], cat_a["id"], "Eggs", 8, "1 piece", stock_quantity=10)
    eggs_b = db.add_product(b["id"], cat_b["id"], "Eggs", 8, "1 piece", stock_quantity=10)
    order = make_order(a["id"], [(eggs_a, 4)])
    db.set_order_status(a["id"], order["id"], "confirmed")
    assert stock_of(a["id"], eggs_a["id"]) == 6 and stock_of(b["id"], eggs_b["id"]) == 10


def test_a_negative_stock_is_refused_by_the_database(two_shops) -> None:
    a, _b = two_shops
    cat = db.add_category(a["id"], "Dairy")
    with pytest.raises(psycopg.errors.CheckViolation):
        db.add_product(a["id"], cat["id"], "Eggs", 8, "1 piece", stock_quantity=-1)


# ======================================================================
# 6. Accounts: recovery codes and deleting a shop
# ======================================================================
def test_a_recovery_code_row_can_be_used_once_and_only_by_its_shop(two_shops) -> None:
    a, b = two_shops
    codes = db.list_unused_recovery_codes(a["id"])
    assert len(codes) == 8
    assert db.use_recovery_code(b["id"], codes[0]["id"]) is False  # another shop
    assert db.use_recovery_code(a["id"], codes[0]["id"]) is True
    assert db.use_recovery_code(a["id"], codes[0]["id"]) is False  # not twice
    assert db.count_unused_recovery_codes(a["id"]) == 7
    db.replace_recovery_codes(a["id"], [shops.hash_recovery_code("AAAAA-BBBBB")])
    assert db.count_unused_recovery_codes(a["id"]) == 1 and db.count_unused_recovery_codes(b["id"]) == 8


def test_shop_settings_are_per_shop(two_shops) -> None:
    a, b = two_shops
    db.update_shop(a["id"], {"name": "Renamed", "free_delivery_above": 0, "overdue_days": 10, "slug": "ignored", "password_hash": "x"})
    shop_a, shop_b = db.get_shop(a["id"]), db.get_shop(b["id"])
    assert (shop_a["name"], shop_a["free_delivery_above"], shop_a["overdue_days"]) == ("Renamed", 0, 10)
    assert shop_a["slug"] == a["slug"] and db.get_password_hash(a["id"]).startswith("$argon2")
    assert shop_b["name"] == b["name"] and shop_b["free_delivery_above"] == 99
    assert "password_hash" not in shop_a and db.get_shop_for_login(a["slug"])["password_hash"]
    with pytest.raises(psycopg.errors.CheckViolation):
        db.update_shop(a["id"], {"overdue_days": 0})


def test_deleting_a_shop_removes_only_that_shop(conn) -> None:
    a, b = new_shop(), new_shop()
    for shop in (a, b):
        cat = db.add_category(shop["id"], "Dal")
        product = db.add_product(shop["id"], cat["id"], "Toor dal", 140, "1 kg")
        db.attach_image(shop["id"], "product", product["id"], b"x", "image/webp", 1, 1, "upload")
        customer = db.add_customer(shop["id"], "Alice")
        txn = db.add_transaction(shop["id"], customer["id"], "credit", 100)
        db.add_reminder(shop["id"], customer["id"], "pay")
        order = make_order(shop["id"], [(product, 1)])
        assert db.claim_order_for_khata(shop["id"], order["id"])
        db.finish_khata_claim(shop["id"], order["id"], txn)
    assert db.delete_shop(a["id"]) is True
    assert db.delete_shop(a["id"]) is False
    assert db.get_shop(a["id"]) is None and db.get_all_customers(a["id"]) == [] and db.list_orders(a["id"]) == []
    assert len(db.get_all_customers(b["id"])) == 1 and len(db.list_orders(b["id"])) == 1
    assert len(db.list_all_products(b["id"])) == 1 and db.count_unused_recovery_codes(b["id"]) == 8
    db.delete_shop(b["id"])


# ======================================================================
# 7. The migration from the one-shop database
# ======================================================================
LEGACY = {
    "name": "Sharma Kirana Store", "whatsapp_number": "919876543210", "address": "Main Road", "phone": "022 12345678",
    "free_delivery_above": 120, "overdue_days": 21, "password": "the-old-admin-password",
}


@pytest.fixture
def old_database(monkeypatch: pytest.MonkeyPatch):
    """A second temporary schema that holds the OLD one-shop tables with some rows in them."""
    schema = f"hk_old_{uuid.uuid4().hex[:10]}"
    old = psycopg.connect(real_database_url(), row_factory=dict_row)
    old.execute(f'CREATE SCHEMA "{schema}"')
    old.execute(f'SET search_path TO "{schema}"')
    old.execute("SET TIME ZONE 'Asia/Kolkata'")
    for statement in OLD_SCHEMA_STATEMENTS:
        old.execute(statement)
    sharma = old.execute("INSERT INTO customers (name, phone) VALUES ('Sharma', '919111111111') RETURNING id").fetchone()["id"]
    old.execute("INSERT INTO customers (name) VALUES ('Gupta')")
    txn = old.execute("INSERT INTO transactions (customer_id, type, amount) VALUES (%s, 'credit', 500) RETURNING id", (sharma,)).fetchone()["id"]
    old.execute("INSERT INTO transactions (customer_id, type, amount) VALUES (%s, 'payment', 100)", (sharma,))
    old.execute("INSERT INTO reminders (customer_id, message) VALUES (%s, 'pay')", (sharma,))
    image = old.execute(
        "INSERT INTO product_images (data, width, height, source) VALUES ('\\x00'::bytea, 1, 1, 'upload') RETURNING id"
    ).fetchone()["id"]
    cat = old.execute("INSERT INTO categories (name, image_id) VALUES ('Dal', %s) RETURNING id", (image,)).fetchone()["id"]
    product = old.execute("INSERT INTO products (category_id, name, price, unit) VALUES (%s, 'Toor dal', 140, '1 kg') RETURNING id", (cat,)).fetchone()["id"]
    order = old.execute(
        "INSERT INTO orders (customer_name, customer_phone, address, total, khata_transaction_id) VALUES ('Sharma', '919111111111', 'Main Road', 140, %s) RETURNING id",
        (txn,),
    ).fetchone()["id"]
    old.execute(
        "INSERT INTO order_items (order_id, product_id, product_name, unit, price, quantity, line_total) VALUES (%s, %s, 'Toor dal', '1 kg', 140, 1, 140)",
        (order, product),
    )
    old.commit()
    use_connection(monkeypatch, old)
    try:
        yield old
    finally:
        old.rollback()
        old.execute(f'DROP SCHEMA "{schema}" CASCADE')
        old.commit()
        old.close()


EXPECTED_MOVED = {
    "customers": 2, "transactions": 2, "reminders": 1, "categories": 1, "products": 1,
    "orders": 1, "order_items": 1, "product_images": 1,
}


def test_the_app_refuses_to_start_on_the_old_tables(old_database) -> None:
    assert db.tables_without_shop_id(old_database) == sorted(db.SHOP_TABLES)
    with pytest.raises(db.SchemaNotMigrated) as refused:
        db.init_db()
    assert "python -m app.migrate_multishop" in str(refused.value)
    old_database.rollback()
    # Nothing was changed by the refusal: no shop_id column appeared
    assert db.tables_without_shop_id(old_database) == sorted(db.SHOP_TABLES)


def test_the_migration_moves_every_row_to_the_first_shop_and_can_run_twice(old_database) -> None:
    moved = dict(migrate_multishop.migrate(old_database, LEGACY))
    old_database.commit()
    assert moved == EXPECTED_MOVED

    shop = db.get_shop_by_slug("sharma-kirana")
    assert (shop["name"], shop["whatsapp_number"], shop["address"], shop["free_delivery_above"], shop["overdue_days"]) == (
        "Sharma Kirana Store", "919876543210", "Main Road", 120, 21,
    )
    assert shops.secret_matches("the-old-admin-password", db.get_password_hash(shop["id"]))
    assert "the-old-admin-password" not in str(db.get_password_hash(shop["id"]))
    assert db.count_unused_recovery_codes(shop["id"]) == 0  # no codes are printed or invented

    for table in db.SHOP_TABLES:
        wrong = old_database.execute(f"SELECT COUNT(*)::int AS n FROM {table} WHERE shop_id IS DISTINCT FROM %s", (shop["id"],)).fetchone()["n"]
        assert wrong == 0, table
        nullable = old_database.execute(
            "SELECT is_nullable FROM information_schema.columns WHERE table_schema = current_schema() "
            "AND table_name = %s AND column_name = 'shop_id'", (table,)
        ).fetchone()["is_nullable"]
        assert nullable == "NO", table

    # The data is intact and reachable through the new functions
    assert db.get_customer_summary(shop["id"], "Sharma")["balance"] == 400
    assert db.get_order(shop["id"], 1)["items"][0]["product_name"] == "Toor dal"
    assert db.get_catalogue(shop["id"])[0]["products"][0]["name"] == "Toor dal"
    assert db.get_catalogue(shop["id"])[0]["image_id"] is not None

    # The app starts now, and the old unique indexes are gone
    db.init_db()
    names = {r["indexname"] for r in old_database.execute("SELECT indexname FROM pg_indexes WHERE schemaname = current_schema()").fetchall()}
    assert "customers_name_unique" not in names and "customers_shop_name_unique" in names
    assert db.tables_without_shop_id(old_database) == []

    # Running it AGAIN changes nothing: no second shop, nothing left to move
    second = dict(migrate_multishop.migrate(old_database, LEGACY))
    old_database.commit()
    assert all(count == 0 for count in second.values()), second
    assert old_database.execute("SELECT COUNT(*)::int AS n FROM shops").fetchone()["n"] == 1
    assert old_database.execute("SELECT COUNT(*)::int AS n FROM customers").fetchone()["n"] == 2

    # A second shop can now have a customer with the same name
    other = new_shop()
    assert db.add_customer(other["id"], "Sharma")["name"] == "Sharma"
    assert [c["name"] for c in db.get_all_customers(other["id"])] == ["Sharma"]
    assert len(db.get_all_customers(shop["id"])) == 2


def test_a_failed_migration_changes_nothing(old_database) -> None:
    bad = {**LEGACY, "whatsapp_number": "123"}
    with pytest.raises(migrate_multishop.MigrationRefused):
        migrate_multishop.migrate(old_database, bad)
    old_database.rollback()
    assert db.tables_without_shop_id(old_database) == sorted(db.SHOP_TABLES)
    shops_table = old_database.execute(
        "SELECT to_regclass('shops') AS found"
    ).fetchone()["found"]
    assert shops_table is None  # even the new tables were rolled back
