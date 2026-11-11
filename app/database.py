# database.py
# Job of this file: the shop's digital notebook, stored on Neon PostgreSQL.
# Creates the tables (the 3 udhaar tables, plus the 4 online shop tables:
# categories, products, orders, order_items and product_images) and has one small function
# for every read or write the app needs. No AI here, just Python and SQL.

from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from functools import lru_cache

import psycopg
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from app.config import DATABASE_URL


# ======================================================================
# Connection helper
# ======================================================================
def _use_indian_time(conn):
    """Runs once for every NEW connection: show all dates and times in Indian time."""
    conn.execute("SET TIME ZONE 'Asia/Kolkata'")
    conn.commit()  # leave the connection idle, ready for its first job


@lru_cache(maxsize=1)
def _get_pool():
    """
    A small set of ready connections to Neon that are reused. Opening a new
    connection to Neon is slow (it can take seconds on some networks), so every
    request would be slow if each one opened its own. check_connection replaces
    connections that Neon closed while they were idle.
    """
    return ConnectionPool(
        conninfo=DATABASE_URL,
        min_size=1,
        max_size=6,
        # dict_row makes every row come back as a dictionary: row["name"]
        kwargs={"row_factory": dict_row},
        configure=_use_indian_time,
        check=ConnectionPool.check_connection,
        open=True,
    )


def close_pool():
    """Closes the connections. Call it when the program stops."""
    if _get_pool.cache_info().currsize:
        _get_pool().close()
        _get_pool.cache_clear()


@contextmanager
def get_connection():
    """
    Borrows a connection from the pool. The `with` block:
    commits (saves) if everything worked,
    rolls back (cancels) if anything failed,
    and always gives the connection back to the pool.
    Use it like:  with get_connection() as conn: ...
    """
    with _get_pool().connection() as conn:
        yield conn


# ======================================================================
# Creating the tables
# ======================================================================
# Each statement runs separately. IF NOT EXISTS makes them safe to run every time.
TABLE_STATEMENTS = [
    """
    CREATE TABLE IF NOT EXISTS customers (
        id          INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
        name        TEXT NOT NULL,
        phone       TEXT,                                 -- optional, needed for WhatsApp
        created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
    )
    """,
    # Same name in any capitals counts as one customer: Sharma = sharma
    "CREATE UNIQUE INDEX IF NOT EXISTS customers_name_unique ON customers (LOWER(name))",
    """
    CREATE TABLE IF NOT EXISTS transactions (
        id          INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
        customer_id INTEGER NOT NULL REFERENCES customers(id),
        type        TEXT NOT NULL CHECK (type IN ('credit', 'payment')),
        amount      INTEGER NOT NULL CHECK (amount > 0),  -- whole rupees
        items       TEXT,                                 -- e.g. 'dal 2 kg, oil 1 litre'
        created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
    )
    """,
    # Makes "all transactions of one customer" fast
    "CREATE INDEX IF NOT EXISTS transactions_customer_idx ON transactions (customer_id)",
    """
    CREATE TABLE IF NOT EXISTS reminders (
        id          INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
        customer_id INTEGER NOT NULL REFERENCES customers(id),
        message     TEXT NOT NULL,
        status      TEXT NOT NULL DEFAULT 'drafted'
                    CHECK (status IN ('drafted', 'approved', 'rejected', 'sent', 'failed')),
        created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        sent_at     TIMESTAMPTZ
    )
    """,
    # Added later: an optional address for each customer. ADD COLUMN IF NOT EXISTS
    # is safe to run every time and never touches existing data.
    "ALTER TABLE customers ADD COLUMN IF NOT EXISTS address TEXT",
    # ----- The online shop (added later; the udhaar tables above are untouched) -----
    """
    CREATE TABLE IF NOT EXISTS categories (
        id          INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
        name        TEXT NOT NULL,
        emoji       TEXT NOT NULL DEFAULT '',             -- a small icon, e.g. a rice bowl
        sort_order  INTEGER NOT NULL DEFAULT 0,           -- smaller numbers are shown first
        created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
    )
    """,
    # Same category name in any capitals counts as one: Dal = dal
    "CREATE UNIQUE INDEX IF NOT EXISTS categories_name_unique ON categories (LOWER(name))",
    """
    CREATE TABLE IF NOT EXISTS products (
        id           INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
        category_id  INTEGER NOT NULL REFERENCES categories(id),
        name         TEXT NOT NULL,
        price        INTEGER NOT NULL CHECK (price > 0),   -- whole rupees, for ONE unit
        unit         TEXT NOT NULL,                        -- e.g. '1 kg', '500 g', '1 pack'
        is_available BOOLEAN NOT NULL DEFAULT TRUE,        -- false means out of stock
        sort_order   INTEGER NOT NULL DEFAULT 0,
        created_at   TIMESTAMPTZ NOT NULL DEFAULT NOW()
    )
    """,
    "CREATE INDEX IF NOT EXISTS products_category_idx ON products (category_id)",
    """
    CREATE TABLE IF NOT EXISTS orders (
        id                   INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
        customer_name        TEXT NOT NULL,
        customer_phone       TEXT NOT NULL,                -- stored as 91XXXXXXXXXX
        address              TEXT NOT NULL,
        landmark             TEXT,
        note                 TEXT,
        total                INTEGER NOT NULL CHECK (total > 0),   -- whole rupees
        status               TEXT NOT NULL DEFAULT 'new'
                             CHECK (status IN ('new', 'confirmed', 'delivered', 'cancelled')),
        created_at           TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        -- Set when the shopkeeper adds the order to the khata. Stops a second time.
        khata_added_at       TIMESTAMPTZ,
        khata_transaction_id INTEGER REFERENCES transactions(id)
    )
    """,
    "CREATE INDEX IF NOT EXISTS orders_created_idx ON orders (created_at DESC)",
    # Name, unit and price are COPIED here at order time, so changing the
    # price later never changes an old order. product_id is only a reference.
    """
    CREATE TABLE IF NOT EXISTS order_items (
        id            INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
        order_id      INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
        product_id    INTEGER,
        product_name  TEXT NOT NULL,
        unit          TEXT NOT NULL,
        price         INTEGER NOT NULL CHECK (price > 0),
        quantity      INTEGER NOT NULL CHECK (quantity > 0),
        line_total    INTEGER NOT NULL CHECK (line_total > 0)
    )
    """,
    "CREATE INDEX IF NOT EXISTS order_items_order_idx ON order_items (order_id)",
    # ----- Product and category photos (added later) -----
    # The photo itself is stored here as WebP bytes, so it survives a deploy
    # (the disk of the host is wiped on every restart, the database is not).
    """
    CREATE TABLE IF NOT EXISTS product_images (
        id            INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
        data          BYTEA NOT NULL,                       -- the WebP image
        content_type  TEXT NOT NULL DEFAULT 'image/webp',
        width         INTEGER NOT NULL,
        height        INTEGER NOT NULL,
        source        TEXT NOT NULL CHECK (source IN ('pexels', 'upload')),
        photographer  TEXT,                                 -- the credit for Pexels photos
        source_url    TEXT,                                 -- the Pexels page of the photo
        created_at    TIMESTAMPTZ NOT NULL DEFAULT NOW()
    )
    """,
    # Each product and category may point to one photo. If the photo row is
    # deleted, the link just becomes empty.
    "ALTER TABLE products ADD COLUMN IF NOT EXISTS image_id INTEGER REFERENCES product_images(id) ON DELETE SET NULL",
    "ALTER TABLE categories ADD COLUMN IF NOT EXISTS image_id INTEGER REFERENCES product_images(id) ON DELETE SET NULL",
    # ----- AI pictures and Hindi / Marathi names (added later, only new columns) -----
    # The prompt that made an AI picture, so the picture can be made again
    "ALTER TABLE product_images ADD COLUMN IF NOT EXISTS prompt TEXT",
    # A third kind of picture: 'ai'. The old rule (pexels or upload) is replaced by one that also allows 'ai'.
    "ALTER TABLE product_images DROP CONSTRAINT IF EXISTS product_images_source_check",
    "ALTER TABLE product_images ADD CONSTRAINT product_images_source_check CHECK (source IN ('pexels', 'upload', 'ai'))",
    # Optional names in other languages. Empty means: show the English name.
    "ALTER TABLE categories ADD COLUMN IF NOT EXISTS name_hi TEXT",
    "ALTER TABLE categories ADD COLUMN IF NOT EXISTS name_mr TEXT",
    "ALTER TABLE products ADD COLUMN IF NOT EXISTS name_hi TEXT",
    "ALTER TABLE products ADD COLUMN IF NOT EXISTS name_mr TEXT",
]


def init_db():
    """Creates the tables and indexes if they don't exist yet."""
    with get_connection() as conn:
        for statement in TABLE_STATEMENTS:
            conn.execute(statement)


def reset_db():
    """
    DELETES ALL TABLES AND DATA. Only for testing.
    CASCADE also removes everything linked to the customers table.
    """
    with get_connection() as conn:
        conn.execute("DROP TABLE IF EXISTS reminders, transactions, customers CASCADE")


# ======================================================================
# Customers
# ======================================================================
def find_customer(name):
    """Returns the customer as a dict, or None if this name is new."""
    with get_connection() as conn:
        return conn.execute(
            "SELECT id, name, phone FROM customers WHERE LOWER(name) = LOWER(%s)",
            (name.strip(),),
        ).fetchone()


def add_customer(name, phone=None):
    """Adds a new customer and returns them as a dict."""
    with get_connection() as conn:
        return conn.execute(
            "INSERT INTO customers (name, phone) VALUES (%s, %s) "
            "RETURNING id, name, phone",
            (name.strip(), phone),
        ).fetchone()


def update_phone(customer_id, phone):
    """Saves or changes a customer's phone number."""
    with get_connection() as conn:
        conn.execute(
            "UPDATE customers SET phone = %s WHERE id = %s", (phone, customer_id)
        )


# ======================================================================
# Transactions (udhaar and payments)
# ======================================================================
def add_transaction(customer_id, txn_type, amount, items="", created_at=None):
    """
    Saves one credit (udhaar) or payment and returns its id.
    created_at is optional: we only pass it in tests, to create old entries.
    If it's None, the database uses NOW().
    """
    with get_connection() as conn:
        row = conn.execute(
            "INSERT INTO transactions (customer_id, type, amount, items, created_at) "
            "VALUES (%s, %s, %s, %s, COALESCE(%s::timestamptz, NOW())) RETURNING id",
            (customer_id, txn_type, int(amount), items, created_at),
        ).fetchone()
    return row["id"]


def get_history(customer_id, limit=10):
    """The customer's latest transactions, newest first."""
    with get_connection() as conn:
        return conn.execute(
            "SELECT type, amount, items, created_at FROM transactions "
            "WHERE customer_id = %s ORDER BY created_at DESC LIMIT %s",
            (customer_id, limit),
        ).fetchall()


# ======================================================================
# Balances (calculated, never stored)
# ======================================================================
# One query that works out, for every customer:
#   balance      = all credits minus all payments
#   last_payment = date of their latest payment (or None)
#   first_credit = date of their first udhaar (or None)
# Other functions filter this result instead of repeating the maths.
CUSTOMER_TOTALS_SQL = """
    SELECT
        c.id,
        c.name,
        c.phone,
        c.address,
        COALESCE(SUM(CASE WHEN t.type = 'credit' THEN t.amount ELSE -t.amount END), 0) AS balance,
        MAX(CASE WHEN t.type = 'payment' THEN t.created_at END) AS last_payment,
        MIN(CASE WHEN t.type = 'credit'  THEN t.created_at END) AS first_credit
    FROM customers c
    LEFT JOIN transactions t ON t.customer_id = c.id
    GROUP BY c.id
"""
# Note: PostgreSQL needs a name (alias) for a subquery, so below we
# always write ( ... ) AS totals


def get_customer_summary(name):
    """Balance, phone and payment dates for one customer, or None if not found."""
    with get_connection() as conn:
        return conn.execute(
            f"SELECT * FROM ({CUSTOMER_TOTALS_SQL}) AS totals "
            "WHERE LOWER(name) = LOWER(%s)",
            (name.strip(),),
        ).fetchone()


def get_top_dues(limit=5):
    """Customers who owe money, biggest balance first."""
    with get_connection() as conn:
        return conn.execute(
            f"SELECT * FROM ({CUSTOMER_TOTALS_SQL}) AS totals "
            "WHERE balance > 0 ORDER BY balance DESC LIMIT %s",
            (limit,),
        ).fetchall()


def get_overdue_customers(days):
    """
    Customers who owe money AND haven't paid in `days` days.
    If they never paid at all, we count from their first udhaar.
    """
    with get_connection() as conn:
        return conn.execute(
            f"SELECT * FROM ({CUSTOMER_TOTALS_SQL}) AS totals "
            "WHERE balance > 0 "
            "AND COALESCE(last_payment, first_credit) <= NOW() - make_interval(days => %s::int) "
            "ORDER BY balance DESC",
            (days,),
        ).fetchall()


# ======================================================================
# Reminders
# ======================================================================
def add_reminder(customer_id, message):
    """Saves a drafted reminder and returns its id."""
    with get_connection() as conn:
        row = conn.execute(
            "INSERT INTO reminders (customer_id, message) VALUES (%s, %s) RETURNING id",
            (customer_id, message),
        ).fetchone()
    return row["id"]


def update_reminder_status(reminder_id, status):
    """Changes a reminder's status, and records the time when it is sent."""
    with get_connection() as conn:
        conn.execute(
            "UPDATE reminders "
            "SET status = %s, "
            "    sent_at = CASE WHEN %s = 'sent' THEN NOW() ELSE sent_at END "
            "WHERE id = %s",
            (status, status, reminder_id),
        )


# ======================================================================
# Extra read functions used by the API (they only read, nothing changes)
# ======================================================================
def get_customer_by_id(customer_id):
    """Returns the customer as a dict, or None if the id does not exist."""
    with get_connection() as conn:
        return conn.execute(
            "SELECT id, name, phone, address FROM customers WHERE id = %s", (customer_id,)
        ).fetchone()


def update_address(customer_id, address):
    """Saves or clears a customer's address. An empty text is stored as no address."""
    with get_connection() as conn:
        conn.execute(
            "UPDATE customers SET address = %s WHERE id = %s",
            ((address or "").strip() or None, customer_id),
        )


def get_daily_totals():
    """
    For every day that had entries: how much udhaar was given and how much
    payment was received, oldest day first. Days are Indian dates, because
    the connection uses the IST time zone. Used for the dashboard charts.
    """
    with get_connection() as conn:
        return conn.execute(
            "SELECT created_at::date AS day, "
            "       COALESCE(SUM(CASE WHEN type = 'credit'  THEN amount END), 0) AS credit, "
            "       COALESCE(SUM(CASE WHEN type = 'payment' THEN amount END), 0) AS payment "
            "FROM transactions GROUP BY day ORDER BY day"
        ).fetchall()


def _transactions_between(conn, customer_id, start, end):
    """The query behind get_transactions_between, using a connection that is already open."""
    return conn.execute(
        "SELECT type, amount, items, created_at FROM transactions "
        "WHERE customer_id = %s "
        "AND (%s::date IS NULL OR created_at::date >= %s::date) "
        "AND (%s::date IS NULL OR created_at::date <= %s::date) "
        "ORDER BY created_at, id",
        (customer_id, start, start, end, end),
    ).fetchall()


def _balance_before(conn, customer_id, day):
    """The query behind get_balance_before, using a connection that is already open."""
    row = conn.execute(
        "SELECT COALESCE(SUM(CASE WHEN type = 'credit' THEN amount ELSE -amount END), 0) AS balance "
        "FROM transactions WHERE customer_id = %s AND created_at::date < %s::date",
        (customer_id, day),
    ).fetchone()
    return int(row["balance"])


def get_transactions_between(customer_id, start=None, end=None):
    """
    One customer's transactions from the start date to the end date, both days
    included, oldest first. Dates are Indian dates (the connection uses IST).
    start or end can be None, which means no limit on that side.
    Used for bills.
    """
    with get_connection() as conn:
        return _transactions_between(conn, customer_id, start, end)


def get_balance_before(customer_id, day):
    """
    What the customer owed at the start of `day`: all udhaar minus all
    payments on earlier days. Never stored, always calculated.
    """
    with get_connection() as conn:
        return _balance_before(conn, customer_id, day)


def get_bill_data(customer_id, start=None, end=None):
    """
    Everything a bill needs, read over ONE connection (opening a connection to
    Neon is slow, so three separate calls would make the bill take three times longer):
    the customer, what they owed before `start`, and the transactions in the range.
    Returns None if the customer does not exist.
    """
    with get_connection() as conn:
        customer = conn.execute(
            "SELECT id, name, phone, address FROM customers WHERE id = %s", (customer_id,)
        ).fetchone()
        if customer is None:
            return None
        previous_balance = _balance_before(conn, customer_id, start) if start else 0
        transactions = _transactions_between(conn, customer_id, start, end)
    return {"customer": customer, "previous_balance": previous_balance, "transactions": transactions}


def get_all_customers():
    """Every customer with balance and payment dates, biggest balance first."""
    with get_connection() as conn:
        return conn.execute(
            f"SELECT * FROM ({CUSTOMER_TOTALS_SQL}) AS totals "
            "ORDER BY balance DESC, name ASC"
        ).fetchall()


def list_reminders(limit=50):
    """The latest reminders with the customer's name, newest first."""
    with get_connection() as conn:
        return conn.execute(
            "SELECT r.id, r.customer_id, c.name AS customer_name, r.message, "
            "       r.status, r.created_at, r.sent_at "
            "FROM reminders r JOIN customers c ON c.id = r.customer_id "
            "ORDER BY r.created_at DESC, r.id DESC LIMIT %s",
            (limit,),
        ).fetchall()


# ======================================================================
# Online shop: categories
# ======================================================================
def list_categories():
    """Every category in display order."""
    with get_connection() as conn:
        return conn.execute(
            "SELECT id, name, emoji, sort_order FROM categories ORDER BY sort_order, id"
        ).fetchall()


def add_category(name, emoji=""):
    """Adds a category at the end of the list and returns it."""
    with get_connection() as conn:
        return conn.execute(
            "INSERT INTO categories (name, emoji, sort_order) "
            "VALUES (%s, %s, (SELECT COALESCE(MAX(sort_order), 0) + 1 FROM categories)) "
            "RETURNING id, name, emoji, sort_order",
            (name.strip(), (emoji or "").strip()),
        ).fetchone()


def update_category(category_id, changes):
    """
    Changes some fields of a category. `changes` may hold name, emoji, name_hi and
    name_mr (an empty name_hi or name_mr is stored as no translation).
    Returns the category, or None if it does not exist.
    """
    allowed = ("name", "emoji", "name_hi", "name_mr")
    fields = {key: value for key, value in changes.items() if key in allowed}
    if not fields:
        with get_connection() as conn:
            return conn.execute(
                "SELECT id, name, name_hi, name_mr, emoji, sort_order FROM categories WHERE id = %s", (category_id,)
            ).fetchone()
    # The column names come from the fixed list above, the values use %s
    assignments = ", ".join(f"{column} = %s" for column in fields)
    with get_connection() as conn:
        return conn.execute(
            f"UPDATE categories SET {assignments} WHERE id = %s RETURNING id, name, name_hi, name_mr, emoji, sort_order",
            (*fields.values(), category_id),
        ).fetchone()


def delete_category(category_id):
    """
    Deletes a category that has no products.
    Returns "deleted", "has_products" (nothing is deleted) or "not_found".
    """
    with get_connection() as conn:
        if conn.execute("SELECT 1 FROM categories WHERE id = %s", (category_id,)).fetchone() is None:
            return "not_found"
        if conn.execute("SELECT 1 FROM products WHERE category_id = %s LIMIT 1", (category_id,)).fetchone():
            return "has_products"
        row = conn.execute("DELETE FROM categories WHERE id = %s RETURNING image_id", (category_id,)).fetchone()
        _drop_image_if_unused(conn, row["image_id"])
    return "deleted"


def _move_in_order(conn, table, scope_sql, scope_params, item_id, direction):
    """
    Swaps an item with its neighbour in the display order ("up" or "down"),
    then numbers the whole list 1, 2, 3... again. `table` and `scope_sql`
    are fixed text written in this file, never typed by a user.
    Returns False if the item is not in the list.
    """
    rows = conn.execute(
        f"SELECT id FROM {table} {scope_sql} ORDER BY sort_order, id", scope_params
    ).fetchall()
    ids = [row["id"] for row in rows]
    if item_id not in ids:
        return False
    position = ids.index(item_id)
    neighbour = position - 1 if direction == "up" else position + 1
    if 0 <= neighbour < len(ids):
        ids[position], ids[neighbour] = ids[neighbour], ids[position]
    for number, one_id in enumerate(ids, start=1):
        conn.execute(f"UPDATE {table} SET sort_order = %s WHERE id = %s", (number, one_id))
    return True


def move_category(category_id, direction):
    """Moves a category one place up or down. Returns False if it does not exist."""
    with get_connection() as conn:
        return _move_in_order(conn, "categories", "", (), category_id, direction)


# ======================================================================
# Online shop: products
# ======================================================================
def get_catalogue():
    """
    The whole shop: a list of categories, each with its products
    (available or not) under the key "products". Categories without products
    are included too; the caller decides whether to show them.
    """
    with get_connection() as conn:
        # The photo credit (source, photographer, url) comes from product_images; the image bytes do not
        categories = conn.execute(
            "SELECT c.id, c.name, c.name_hi, c.name_mr, c.emoji, c.sort_order, c.image_id, "
            "       i.source AS image_source, i.photographer AS image_photographer, i.source_url AS image_url "
            "FROM categories c LEFT JOIN product_images i ON i.id = c.image_id "
            "ORDER BY c.sort_order, c.id"
        ).fetchall()
        products = conn.execute(
            "SELECT p.id, p.category_id, p.name, p.name_hi, p.name_mr, p.price, p.unit, p.is_available, p.sort_order, p.image_id, "
            "       i.source AS image_source, i.photographer AS image_photographer, i.source_url AS image_url "
            "FROM products p LEFT JOIN product_images i ON i.id = p.image_id "
            "ORDER BY p.sort_order, p.id"
        ).fetchall()
    by_category = {category["id"]: [] for category in categories}
    for product in products:
        by_category[product["category_id"]].append(product)
    return [{**category, "products": by_category[category["id"]]} for category in categories]


def list_all_products():
    """
    Every product (even out of stock ones) with its category name, in shop
    order: category order first, then product order. The AI price lookup
    uses this, and the first matching product wins.
    """
    with get_connection() as conn:
        return conn.execute(
            "SELECT p.id, p.category_id, c.name AS category_name, p.name, p.name_hi, p.name_mr, p.price, p.unit, p.is_available "
            "FROM products p JOIN categories c ON c.id = p.category_id "
            "ORDER BY c.sort_order, c.id, p.sort_order, p.id"
        ).fetchall()


def get_products_by_ids(product_ids):
    """The products with these ids, as a dict {id: product}. Unknown ids are simply missing."""
    ids = list({int(one_id) for one_id in product_ids})
    if not ids:
        return {}
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT id, category_id, name, price, unit, is_available FROM products WHERE id = ANY(%s)",
            (ids,),
        ).fetchall()
    return {row["id"]: row for row in rows}


def get_product(product_id):
    """One product as a dict, or None."""
    return get_products_by_ids([product_id]).get(product_id)


def add_product(category_id, name, price, unit):
    """Adds a product at the end of its category. Returns it, or None if the category does not exist."""
    with get_connection() as conn:
        if conn.execute("SELECT 1 FROM categories WHERE id = %s", (category_id,)).fetchone() is None:
            return None
        return conn.execute(
            "INSERT INTO products (category_id, name, price, unit, sort_order) "
            "VALUES (%s, %s, %s, %s, "
            "  (SELECT COALESCE(MAX(sort_order), 0) + 1 FROM products WHERE category_id = %s)) "
            "RETURNING id, category_id, name, name_hi, name_mr, price, unit, is_available",
            (category_id, name.strip(), int(price), unit.strip(), category_id),
        ).fetchone()


# The only columns the shopkeeper may change on a product
_PRODUCT_COLUMNS = ("name", "name_hi", "name_mr", "price", "unit", "is_available", "category_id")


def update_product(product_id, changes):
    """
    Changes some fields of a product. `changes` is a dict that may hold
    name, price, unit, is_available and category_id. Returns the product,
    or None if it does not exist.
    """
    fields = {key: value for key, value in changes.items() if key in _PRODUCT_COLUMNS}
    if not fields:
        return get_product(product_id)
    # The column names come from the fixed list above, the values use %s
    assignments = ", ".join(f"{column} = %s" for column in fields)
    with get_connection() as conn:
        return conn.execute(
            f"UPDATE products SET {assignments} WHERE id = %s "
            "RETURNING id, category_id, name, name_hi, name_mr, price, unit, is_available",
            (*fields.values(), product_id),
        ).fetchone()


def delete_product(product_id):
    """Deletes a product. Old orders keep their own copy of its name and price. Returns True if it existed."""
    with get_connection() as conn:
        row = conn.execute("DELETE FROM products WHERE id = %s RETURNING id, image_id", (product_id,)).fetchone()
        if row is not None:
            _drop_image_if_unused(conn, row["image_id"])  # its photo goes too, if nothing else uses it
    return row is not None


def move_product(product_id, direction):
    """Moves a product one place up or down inside its category. Returns False if not found."""
    with get_connection() as conn:
        row = conn.execute("SELECT category_id FROM products WHERE id = %s", (product_id,)).fetchone()
        if row is None:
            return False
        return _move_in_order(conn, "products", "WHERE category_id = %s", (row["category_id"],), product_id, direction)


# ======================================================================
# Online shop: photos
# ======================================================================
# The two kinds of things that can have a photo, and their table names.
# These names are fixed text in this file, never typed by a user.
_IMAGE_TABLES = {"product": "products", "category": "categories"}


def save_image(conn, data, content_type, width, height, source, photographer=None, source_url=None, prompt=None):
    """Saves one photo row on an open connection and returns its id. `prompt` is kept for AI pictures."""
    row = conn.execute(
        "INSERT INTO product_images (data, content_type, width, height, source, photographer, source_url, prompt) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s, %s) RETURNING id",
        (data, content_type, width, height, source, photographer, source_url, prompt),
    ).fetchone()
    return row["id"]


def _drop_image_if_unused(conn, image_id):
    """Deletes a photo row that no product and no category uses any more (keeps the table tidy)."""
    if image_id is None:
        return
    conn.execute(
        "DELETE FROM product_images WHERE id = %s "
        "AND NOT EXISTS (SELECT 1 FROM products WHERE image_id = %s) "
        "AND NOT EXISTS (SELECT 1 FROM categories WHERE image_id = %s)",
        (image_id, image_id, image_id),
    )


def attach_image(
    kind, item_id, data, content_type, width, height, source, photographer=None, source_url=None, prompt=None
):
    """
    Gives a product or category a new photo (kind is "product" or "category"),
    replacing the old one. Everything happens in ONE go. Returns the new image
    id, or None if the product or category does not exist.
    """
    table = _IMAGE_TABLES[kind]
    with get_connection() as conn:
        old = conn.execute(f"SELECT image_id FROM {table} WHERE id = %s FOR UPDATE", (item_id,)).fetchone()
        if old is None:
            return None
        image_id = save_image(conn, data, content_type, width, height, source, photographer, source_url, prompt)
        conn.execute(f"UPDATE {table} SET image_id = %s WHERE id = %s", (image_id, item_id))
        _drop_image_if_unused(conn, old["image_id"])
    return image_id


def remove_image(kind, item_id):
    """Removes the photo of a product or category. Returns False if the product or category does not exist."""
    table = _IMAGE_TABLES[kind]
    with get_connection() as conn:
        old = conn.execute(f"SELECT image_id FROM {table} WHERE id = %s FOR UPDATE", (item_id,)).fetchone()
        if old is None:
            return False
        conn.execute(f"UPDATE {table} SET image_id = NULL WHERE id = %s", (item_id,))
        _drop_image_if_unused(conn, old["image_id"])
    return True


def get_image(image_id):
    """One photo (data, content_type, created_at) for the public image route, or None."""
    with get_connection() as conn:
        return conn.execute(
            "SELECT data, content_type, created_at FROM product_images WHERE id = %s", (image_id,)
        ).fetchone()


def list_items_for_images(kind, only_missing=True, item_id=None):
    """
    The products or categories the photo fetch script should work on:
    id, name and (for products) the category name. `only_missing` keeps only the
    ones without a photo; `item_id` picks one item (even if it already has a photo).
    """
    with get_connection() as conn:
        if kind == "product":
            return conn.execute(
                "SELECT p.id, p.name, c.name AS category_name FROM products p "
                "JOIN categories c ON c.id = p.category_id "
                "WHERE (%s::int IS NULL OR p.id = %s) AND (%s::int IS NOT NULL OR NOT %s OR p.image_id IS NULL) "
                "ORDER BY c.sort_order, p.sort_order, p.id",
                (item_id, item_id, item_id, only_missing),
            ).fetchall()
        return conn.execute(
            "SELECT c.id, c.name, NULL AS category_name FROM categories c "
            "WHERE (%s::int IS NULL OR c.id = %s) AND (%s::int IS NOT NULL OR NOT %s OR c.image_id IS NULL) "
            "ORDER BY c.sort_order, c.id",
            (item_id, item_id, item_id, only_missing),
        ).fetchall()


# ======================================================================
# Online shop: names in Hindi and Marathi
# ======================================================================
def list_items_to_translate(kind, only_missing=True):
    """
    Products or categories for the translation script: id, name, name_hi and name_mr.
    `only_missing` keeps only those that lack a Hindi or a Marathi name.
    """
    table = _IMAGE_TABLES[kind]
    with get_connection() as conn:
        return conn.execute(
            f"SELECT id, name, name_hi, name_mr FROM {table} "
            "WHERE NOT %s OR name_hi IS NULL OR name_mr IS NULL ORDER BY id",
            (only_missing,),
        ).fetchall()


def set_translations(kind, item_id, name_hi, name_mr, overwrite=False):
    """
    Saves the Hindi and Marathi names of a product or category. A name that is
    already saved is kept, unless `overwrite` is True (the shopkeeper's own edits are never lost).
    """
    table = _IMAGE_TABLES[kind]
    with get_connection() as conn:
        if overwrite:
            conn.execute(f"UPDATE {table} SET name_hi = %s, name_mr = %s WHERE id = %s", (name_hi, name_mr, item_id))
        else:
            conn.execute(
                f"UPDATE {table} SET name_hi = COALESCE(name_hi, %s), name_mr = COALESCE(name_mr, %s) WHERE id = %s",
                (name_hi, name_mr, item_id),
            )


# ======================================================================
# Online shop: starter catalogue
# ======================================================================
# (category, emoji, [(product, price in rupees, unit), ...])
# Generic names only: no brands and no pictures.
STARTER_CATALOGUE = [
    ("Dal", "🫘", [
        ("Toor dal", 140, "1 kg"), ("Moong dal", 120, "1 kg"),
        ("Chana dal", 100, "1 kg"), ("Masoor dal", 90, "1 kg"),
    ]),
    ("Rice", "🍚", [
        ("Basmati rice", 85, "1 kg"), ("Sona Masoori rice", 80, "1 kg"), ("Kolam rice", 70, "1 kg"),
    ]),
    ("Chips and namkeen", "🍟", [
        ("Classic salted chips", 10, "1 pack"), ("Masala chips", 10, "1 pack"),
        ("Cream and onion chips", 10, "1 pack"), ("Tomato chips", 10, "1 pack"),
        ("Peri peri chips", 10, "1 pack"), ("Chilli lemon chips", 10, "1 pack"),
        ("Cheese chips", 10, "1 pack"), ("Corn puffs", 10, "1 pack"), ("Aloo bhujia", 10, "1 pack"),
    ]),
    ("Atta and flour", "🌾", [
        ("Wheat atta", 45, "1 kg"), ("Wheat atta", 225, "5 kg"), ("Besan", 55, "500 g"),
        ("Maida", 25, "500 g"), ("Suji", 30, "500 g"),
    ]),
    ("Oil and ghee", "🫙", [
        ("Sunflower oil", 160, "1 litre"), ("Mustard oil", 170, "1 litre"),
        ("Ghee", 340, "500 g"), ("Ghee", 650, "1 kg"),
    ]),
    ("Sugar and salt", "🧂", [
        ("Sugar", 45, "1 kg"), ("Salt", 25, "1 kg"), ("Jaggery", 30, "500 g"),
    ]),
    ("Spices", "🌶️", [
        ("Turmeric powder", 25, "100 g"), ("Red chilli powder", 40, "100 g"),
        ("Coriander powder", 25, "100 g"), ("Jeera", 45, "100 g"),
        ("Garam masala", 35, "50 g"), ("Mustard seeds", 20, "100 g"),
    ]),
    ("Tea and noodles", "🍜", [
        ("Tea leaves", 100, "250 g"), ("Instant noodles", 14, "1 pack"),
    ]),
    ("Biscuits", "🍪", [
        ("Glucose biscuits", 10, "1 pack"), ("Marie biscuits", 20, "1 pack"),
        ("Cream biscuits", 20, "1 pack"), ("Salted crackers", 20, "1 pack"),
        ("Butter cookies", 30, "1 pack"),
    ]),
    ("Dairy", "🥛", [
        ("Milk", 60, "1 litre"), ("Curd", 35, "400 g"), ("Paneer", 80, "200 g"),
        ("Butter", 60, "100 g"), ("Eggs", 48, "6 pieces"), ("Bread", 40, "1 pack"),
    ]),
    ("Cold drinks", "🥤", [
        ("Cola drink", 40, "600 ml"), ("Orange drink", 40, "600 ml"),
        ("Lemon soda", 20, "300 ml"), ("Packaged water", 20, "1 litre"),
    ]),
    ("Vegetables", "🧅", [
        ("Potato", 30, "1 kg"), ("Onion", 40, "1 kg"), ("Tomato", 40, "1 kg"),
    ]),
    ("Soaps and cleaning", "🧼", [
        ("Bathing soap", 40, "1 piece"), ("Detergent powder", 110, "1 kg"),
        ("Dish wash bar", 20, "1 piece"), ("Toothpaste", 90, "100 g"),
        ("Floor cleaner", 90, "500 ml"), ("Hand wash", 70, "200 ml"),
    ]),
]


def seed_catalogue():
    """
    Adds the starter catalogue, but ONLY if the products table is empty, so it
    never overwrites or duplicates what the shopkeeper has set up.
    Returns how many products were added (0 when nothing was needed).
    """
    with get_connection() as conn:
        if conn.execute("SELECT 1 FROM products LIMIT 1").fetchone():
            return 0
        added = 0
        for category_number, (category_name, emoji, items) in enumerate(STARTER_CATALOGUE, start=1):
            # The shopkeeper may already have made an empty category with this name
            row = conn.execute(
                "SELECT id FROM categories WHERE LOWER(name) = LOWER(%s)", (category_name,)
            ).fetchone()
            if row is None:
                row = conn.execute(
                    "INSERT INTO categories (name, emoji, sort_order) VALUES (%s, %s, %s) RETURNING id",
                    (category_name, emoji, category_number),
                ).fetchone()
            conn.cursor().executemany(
                "INSERT INTO products (category_id, name, price, unit, sort_order) VALUES (%s, %s, %s, %s, %s)",
                [(row["id"], name, price, unit, number) for number, (name, price, unit) in enumerate(items, start=1)],
            )
            added += len(items)
    return added


# ======================================================================
# Online shop: orders
# ======================================================================
def create_order(customer_name, customer_phone, address, landmark, note, total, lines):
    """
    Saves an order and all its lines in ONE go (all or nothing).
    `lines` is a list of dicts with product_id, product_name, unit, price,
    quantity and line_total. Returns the new order (id, status, created_at).
    """
    with get_connection() as conn:
        order = conn.execute(
            "INSERT INTO orders (customer_name, customer_phone, address, landmark, note, total) "
            "VALUES (%s, %s, %s, %s, %s, %s) RETURNING id, status, created_at",
            (customer_name, customer_phone, address, landmark or None, note or None, int(total)),
        ).fetchone()
        conn.cursor().executemany(
            "INSERT INTO order_items (order_id, product_id, product_name, unit, price, quantity, line_total) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s)",
            [
                (order["id"], line["product_id"], line["product_name"], line["unit"],
                 line["price"], line["quantity"], line["line_total"])
                for line in lines
            ],
        )
    return order


# The order columns every order screen needs
_ORDER_COLUMNS = (
    "o.id, o.customer_name, o.customer_phone, o.address, o.landmark, o.note, o.total, "
    "o.status, o.created_at, o.khata_added_at, o.khata_transaction_id"
)


def list_orders(status=None, limit=200):
    """
    Orders newest first, each with item_count (total quantity of all items).
    `status` is optional; without it every status is returned.
    """
    with get_connection() as conn:
        return conn.execute(
            f"SELECT {_ORDER_COLUMNS}, "
            "  COALESCE((SELECT SUM(quantity) FROM order_items i WHERE i.order_id = o.id), 0)::int AS item_count "
            "FROM orders o WHERE (%s::text IS NULL OR o.status = %s) "
            "ORDER BY o.created_at DESC, o.id DESC LIMIT %s",
            (status, status, limit),
        ).fetchall()


def get_order(order_id):
    """One order with its lines under the key "items", or None if it does not exist."""
    with get_connection() as conn:
        order = conn.execute(f"SELECT {_ORDER_COLUMNS} FROM orders o WHERE o.id = %s", (order_id,)).fetchone()
        if order is None:
            return None
        items = conn.execute(
            "SELECT product_id, product_name, unit, price, quantity, line_total "
            "FROM order_items WHERE order_id = %s ORDER BY id",
            (order_id,),
        ).fetchall()
    return {**order, "items": items}


def set_order_status(order_id, status):
    """Changes an order's status (the database only accepts the four allowed words). Returns True if found."""
    with get_connection() as conn:
        row = conn.execute("UPDATE orders SET status = %s WHERE id = %s RETURNING id", (status, order_id)).fetchone()
    return row is not None


def count_orders_by_status():
    """How many orders are in each status, e.g. {"new": 3, "delivered": 10}."""
    with get_connection() as conn:
        rows = conn.execute("SELECT status, COUNT(*)::int AS count FROM orders GROUP BY status").fetchall()
    return {row["status"]: row["count"] for row in rows}


def get_recent_order_totals(days=120):
    """
    The time and total of every order from the last `days` days, cancelled orders
    left out. stats.orders_per_day turns them into one row per Indian day for
    the dashboard orders graph.
    """
    with get_connection() as conn:
        return conn.execute(
            "SELECT created_at, total FROM orders "
            "WHERE status <> 'cancelled' AND created_at > NOW() - make_interval(days => %s::int) "
            "ORDER BY created_at",
            (days,),
        ).fetchall()


def count_recent_orders_by_phone(phone, hours=1):
    """How many orders this phone number placed in the last `hours` hours (for rate limiting)."""
    with get_connection() as conn:
        row = conn.execute(
            "SELECT COUNT(*)::int AS count FROM orders "
            "WHERE customer_phone = %s AND created_at > NOW() - make_interval(hours => %s::int)",
            (phone, hours),
        ).fetchone()
    return row["count"]


def claim_order_for_khata(order_id):
    """
    Marks an order as "being added to the khata", but only if that has not
    happened yet and the order is not cancelled. The check and the mark are
    ONE statement, so two quick taps can never both succeed.
    Returns True if this call got it.
    """
    with get_connection() as conn:
        row = conn.execute(
            "UPDATE orders SET khata_added_at = NOW() "
            "WHERE id = %s AND khata_added_at IS NULL AND status <> 'cancelled' RETURNING id",
            (order_id,),
        ).fetchone()
    return row is not None


def finish_khata_claim(order_id, transaction_id):
    """Remembers which khata entry belongs to the order."""
    with get_connection() as conn:
        conn.execute("UPDATE orders SET khata_transaction_id = %s WHERE id = %s", (transaction_id, order_id))


def release_khata_claim(order_id):
    """Undoes claim_order_for_khata when saving the khata entry failed, so the shopkeeper can retry."""
    with get_connection() as conn:
        conn.execute("UPDATE orders SET khata_added_at = NULL, khata_transaction_id = NULL WHERE id = %s", (order_id,))


# ======================================================================
# Self test: runs only with  python -m app.database
# WARNING: it clears all tables first. Never run it once you have real data.
# ======================================================================
if __name__ == "__main__":

    def show_date(value):
        """Prints a date nicely, or 'never' if empty."""
        return value.strftime("%d %b %Y, %I:%M %p") if value else "never"

    reset_db()
    init_db()
    print("TEST MODE: tables cleared and created on Neon.\n")

    sharma = add_customer("Sharma", "9876543210")
    gupta = add_customer("Gupta")
    print("Added:", sharma, gupta)

    # Sharma: old udhaar from 45 days ago, never paid -> should be overdue
    old_date = datetime.now(timezone.utc) - timedelta(days=45)
    add_transaction(sharma["id"], "credit", 1240, "dal 2 kg, oil 1 litre", created_at=old_date)

    # Gupta: udhaar today, then paid part of it today -> not overdue
    add_transaction(gupta["id"], "credit", 800, "rice 5 kg")
    add_transaction(gupta["id"], "payment", 500)

    for name in ["SHARMA", "gupta"]:   # different capitals on purpose
        s = get_customer_summary(name)
        print(f"\n{s['name']}: owes Rs. {s['balance']}, phone {s['phone']}, "
              f"last payment {show_date(s['last_payment'])}, "
              f"first udhaar {show_date(s['first_credit'])}")

    print("\nTop dues:", [(c["name"], c["balance"]) for c in get_top_dues()])
    print("Overdue (30+ days):", [(c["name"], c["balance"]) for c in get_overdue_customers(30)])

    print("\nGupta history:")
    for t in get_history(gupta["id"]):
        print(f"  {t['type']:<8} Rs. {t['amount']:<5} {t['items'] or '-':<12} {show_date(t['created_at'])}")

    # The unique name index should block "sharma" as a second customer
    try:
        add_customer("sharma")
    except psycopg.errors.UniqueViolation:
        print("\nDuplicate customer 'sharma' rejected (same as 'Sharma').")

    # The CHECK rule should block a negative amount
    try:
        add_transaction(gupta["id"], "credit", -100)
    except psycopg.errors.CheckViolation:
        print("Negative amount rejected by the database.")