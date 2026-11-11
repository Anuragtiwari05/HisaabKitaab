# database.py
# Job of this file: the digital notebook of every shop, stored on Neon PostgreSQL.
# HisaabKitaab hosts MANY shops in one database. The "shops" table lists them, and every
# other table has a shop_id column, so one shop can never see another shop's rows.
# EVERY function below takes shop_id as its first argument and filters by it.
# No AI here, just Python and SQL.

from contextlib import contextmanager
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
# The tables that belong to ONE shop each (they all have a shop_id column)
SHOP_TABLES = (
    "customers", "transactions", "reminders", "categories", "products",
    "orders", "order_items", "product_images",
)

# The two tables about the shops themselves. They are created first.
SHOP_ACCOUNT_STATEMENTS = [
    """
    CREATE TABLE IF NOT EXISTS shops (
        id                   INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
        slug                 TEXT NOT NULL UNIQUE,          -- the Shop ID in the link: /s/<slug>
        name                 TEXT NOT NULL,
        owner_name           TEXT NOT NULL,
        whatsapp_number      TEXT NOT NULL,                 -- 91XXXXXXXXXX, receives the orders
        address              TEXT,                          -- printed on bills (optional)
        phone                TEXT,                          -- printed on bills (optional)
        free_delivery_above  INTEGER NOT NULL DEFAULT 99 CHECK (free_delivery_above >= 0),
        overdue_days         INTEGER NOT NULL DEFAULT 30 CHECK (overdue_days >= 1),
        password_hash        TEXT NOT NULL,                 -- argon2, never the password itself
        created_at           TIMESTAMPTZ NOT NULL DEFAULT NOW()
    )
    """,
    # One-time recovery codes for "Forgot password". Only a hash of each code is kept.
    """
    CREATE TABLE IF NOT EXISTS shop_recovery_codes (
        id          INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
        shop_id     INTEGER NOT NULL REFERENCES shops(id),
        code_hash   TEXT NOT NULL,
        used_at     TIMESTAMPTZ,
        created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
    )
    """,
    "CREATE INDEX IF NOT EXISTS shop_recovery_codes_shop_idx ON shop_recovery_codes (shop_id)",
]

# Each statement runs separately. IF NOT EXISTS makes them safe to run every time.
# A brand new database gets every table with its shop_id. A database from the one-shop
# days gets its shop_id columns from python -m app.migrate_multishop (init_db refuses to
# continue until that has run).
TABLE_STATEMENTS = [
    """
    CREATE TABLE IF NOT EXISTS customers (
        id          INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
        shop_id     INTEGER NOT NULL REFERENCES shops(id),
        name        TEXT NOT NULL,
        phone       TEXT,                                 -- optional, needed for WhatsApp
        created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
    )
    """,
    # Same name in any capitals counts as one customer in ONE shop: Sharma = sharma
    "CREATE UNIQUE INDEX IF NOT EXISTS customers_shop_name_unique ON customers (shop_id, LOWER(name))",
    """
    CREATE TABLE IF NOT EXISTS transactions (
        id          INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
        shop_id     INTEGER NOT NULL REFERENCES shops(id),
        customer_id INTEGER NOT NULL REFERENCES customers(id),
        type        TEXT NOT NULL CHECK (type IN ('credit', 'payment')),
        amount      INTEGER NOT NULL CHECK (amount > 0),  -- whole rupees
        items       TEXT,                                 -- e.g. 'dal 2 kg, oil 1 litre'
        created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
    )
    """,
    # Makes "all transactions of one customer" fast
    "CREATE INDEX IF NOT EXISTS transactions_customer_idx ON transactions (customer_id)",
    "CREATE INDEX IF NOT EXISTS transactions_shop_idx ON transactions (shop_id)",
    """
    CREATE TABLE IF NOT EXISTS reminders (
        id          INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
        shop_id     INTEGER NOT NULL REFERENCES shops(id),
        customer_id INTEGER NOT NULL REFERENCES customers(id),
        message     TEXT NOT NULL,
        status      TEXT NOT NULL DEFAULT 'drafted'
                    CHECK (status IN ('drafted', 'approved', 'rejected', 'sent', 'failed')),
        created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        sent_at     TIMESTAMPTZ
    )
    """,
    "CREATE INDEX IF NOT EXISTS reminders_shop_idx ON reminders (shop_id)",
    # Added later: an optional address for each customer. ADD COLUMN IF NOT EXISTS
    # is safe to run every time and never touches existing data.
    "ALTER TABLE customers ADD COLUMN IF NOT EXISTS address TEXT",
    # ----- The online shop -----
    """
    CREATE TABLE IF NOT EXISTS categories (
        id          INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
        shop_id     INTEGER NOT NULL REFERENCES shops(id),
        name        TEXT NOT NULL,
        emoji       TEXT NOT NULL DEFAULT '',             -- a small icon, e.g. a rice bowl
        sort_order  INTEGER NOT NULL DEFAULT 0,           -- smaller numbers are shown first
        created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
    )
    """,
    # Same category name in any capitals counts as one in ONE shop: Dal = dal
    "CREATE UNIQUE INDEX IF NOT EXISTS categories_shop_name_unique ON categories (shop_id, LOWER(name))",
    # ----- Product and category photos -----
    # The photo itself is stored here as WebP bytes, so it survives a deploy
    # (the disk of the host is wiped on every restart, the database is not).
    """
    CREATE TABLE IF NOT EXISTS product_images (
        id            INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
        shop_id       INTEGER NOT NULL REFERENCES shops(id),
        data          BYTEA NOT NULL,                       -- the WebP image
        content_type  TEXT NOT NULL DEFAULT 'image/webp',
        width         INTEGER NOT NULL,
        height        INTEGER NOT NULL,
        source        TEXT NOT NULL CHECK (source IN ('pexels', 'upload', 'ai')),
        photographer  TEXT,                                 -- the credit for Pexels photos
        source_url    TEXT,                                 -- the Pexels page of the photo
        prompt        TEXT,                                 -- the prompt that made an AI picture
        created_at    TIMESTAMPTZ NOT NULL DEFAULT NOW()
    )
    """,
    "CREATE INDEX IF NOT EXISTS product_images_shop_idx ON product_images (shop_id)",
    # Each category may point to one photo. If the photo row is deleted, the link just becomes empty.
    "ALTER TABLE categories ADD COLUMN IF NOT EXISTS image_id INTEGER REFERENCES product_images(id) ON DELETE SET NULL",
    # Optional names in other languages. Empty means: show the English name.
    "ALTER TABLE categories ADD COLUMN IF NOT EXISTS name_hi TEXT",
    "ALTER TABLE categories ADD COLUMN IF NOT EXISTS name_mr TEXT",
    "CREATE INDEX IF NOT EXISTS categories_shop_idx ON categories (shop_id)",
    """
    CREATE TABLE IF NOT EXISTS products (
        id           INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
        shop_id      INTEGER NOT NULL REFERENCES shops(id),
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
    "CREATE INDEX IF NOT EXISTS products_shop_idx ON products (shop_id)",
    "ALTER TABLE products ADD COLUMN IF NOT EXISTS image_id INTEGER REFERENCES product_images(id) ON DELETE SET NULL",
    "ALTER TABLE products ADD COLUMN IF NOT EXISTS name_hi TEXT",
    "ALTER TABLE products ADD COLUMN IF NOT EXISTS name_mr TEXT",
    # How many are in stock. Empty (NULL) means: the shopkeeper does not count this product.
    "ALTER TABLE products ADD COLUMN IF NOT EXISTS stock_quantity INTEGER CHECK (stock_quantity >= 0)",
    """
    CREATE TABLE IF NOT EXISTS orders (
        id                   INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
        shop_id              INTEGER NOT NULL REFERENCES shops(id),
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
    "CREATE INDEX IF NOT EXISTS orders_shop_idx ON orders (shop_id, created_at DESC)",
    # Set when the stock of this order's items was taken off. Makes the stock change happen only once.
    "ALTER TABLE orders ADD COLUMN IF NOT EXISTS stock_deducted_at TIMESTAMPTZ",
    # Name, unit and price are COPIED here at order time, so changing the
    # price later never changes an old order. product_id is only a reference.
    """
    CREATE TABLE IF NOT EXISTS order_items (
        id            INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
        shop_id       INTEGER NOT NULL REFERENCES shops(id),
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
    "CREATE INDEX IF NOT EXISTS order_items_shop_idx ON order_items (shop_id)",
]


class SchemaNotMigrated(RuntimeError):
    """The database still has the one-shop tables. Run  python -m app.migrate_multishop  once."""


def tables_without_shop_id(conn) -> list[str]:
    """The shop tables that exist but have no shop_id column yet (a database from the one-shop days)."""
    rows = conn.execute(
        "SELECT t.table_name FROM information_schema.tables t "
        "WHERE t.table_schema = current_schema() AND t.table_name = ANY(%s) "
        "AND NOT EXISTS (SELECT 1 FROM information_schema.columns c "
        "                WHERE c.table_schema = t.table_schema AND c.table_name = t.table_name "
        "                AND c.column_name = 'shop_id')",
        (list(SHOP_TABLES),),
    ).fetchall()
    return sorted(row["table_name"] for row in rows)


def init_db():
    """
    Creates the tables and indexes if they don't exist yet. It only ever adds things.
    If the database still has the one-shop tables, it stops with SchemaNotMigrated,
    because the data has to be moved to a shop first (python -m app.migrate_multishop).
    """
    with get_connection() as conn:
        for statement in SHOP_ACCOUNT_STATEMENTS:
            conn.execute(statement)
        old_tables = tables_without_shop_id(conn)
        if old_tables:
            raise SchemaNotMigrated(
                "The database still has the old one-shop tables ("
                + ", ".join(old_tables)
                + "). Run  python -m app.migrate_multishop  once, then start the app again."
            )
        for statement in TABLE_STATEMENTS:
            conn.execute(statement)


# ======================================================================
# Shops (the accounts)
# ======================================================================
# The columns that are safe to send to the website (never the password hash)
_SHOP_COLUMNS = (
    "id, slug, name, owner_name, whatsapp_number, address, phone, free_delivery_above, overdue_days, created_at"
)

# The settings an owner may change on the Settings page
_SHOP_EDITABLE = ("name", "owner_name", "whatsapp_number", "address", "phone", "free_delivery_above", "overdue_days")


def create_shop(
    slug, name, owner_name, whatsapp_number, password_hash, recovery_hashes,
    address=None, phone=None, free_delivery_above=99, overdue_days=30,
):
    """
    Creates a shop and its recovery codes in ONE go (all or nothing) and returns the shop.
    Raises psycopg.errors.UniqueViolation when the slug (Shop ID) is already taken.
    """
    with get_connection() as conn:
        shop = conn.execute(
            f"INSERT INTO shops (slug, name, owner_name, whatsapp_number, address, phone, "
            f"free_delivery_above, overdue_days, password_hash) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s) "
            f"RETURNING {_SHOP_COLUMNS}",
            (slug, name, owner_name, whatsapp_number, address, phone, free_delivery_above, overdue_days, password_hash),
        ).fetchone()
        conn.cursor().executemany(
            "INSERT INTO shop_recovery_codes (shop_id, code_hash) VALUES (%s, %s)",
            [(shop["id"], code_hash) for code_hash in recovery_hashes],
        )
    return shop


def get_shop(shop_id):
    """One shop (without its password hash) as a dict, or None."""
    with get_connection() as conn:
        return conn.execute(f"SELECT {_SHOP_COLUMNS} FROM shops WHERE id = %s", (shop_id,)).fetchone()


def get_shop_by_slug(slug):
    """One shop (without its password hash) found by its Shop ID, or None."""
    with get_connection() as conn:
        return conn.execute(f"SELECT {_SHOP_COLUMNS} FROM shops WHERE slug = %s", (slug,)).fetchone()


def get_shop_for_login(slug):
    """The shop with its password hash, for checking a login. Never send this to the website."""
    with get_connection() as conn:
        return conn.execute(f"SELECT {_SHOP_COLUMNS}, password_hash FROM shops WHERE slug = %s", (slug,)).fetchone()


def get_password_hash(shop_id):
    """The password hash of a shop, or None if the shop does not exist."""
    with get_connection() as conn:
        row = conn.execute("SELECT password_hash FROM shops WHERE id = %s", (shop_id,)).fetchone()
    return row["password_hash"] if row else None


def slug_is_taken(slug):
    """True if a shop already uses this Shop ID."""
    with get_connection() as conn:
        return conn.execute("SELECT 1 FROM shops WHERE slug = %s", (slug,)).fetchone() is not None


def update_shop(shop_id, changes):
    """Changes some settings of a shop (see _SHOP_EDITABLE) and returns the shop, or None."""
    fields = {key: value for key, value in changes.items() if key in _SHOP_EDITABLE}
    if not fields:
        return get_shop(shop_id)
    # The column names come from the fixed list above, the values use %s
    assignments = ", ".join(f"{column} = %s" for column in fields)
    with get_connection() as conn:
        return conn.execute(
            f"UPDATE shops SET {assignments} WHERE id = %s RETURNING {_SHOP_COLUMNS}", (*fields.values(), shop_id)
        ).fetchone()


def set_password_hash(shop_id, password_hash):
    """Saves a new password hash."""
    with get_connection() as conn:
        conn.execute("UPDATE shops SET password_hash = %s WHERE id = %s", (password_hash, shop_id))


def replace_recovery_codes(shop_id, recovery_hashes):
    """Throws away every old recovery code of the shop and saves the new ones (one go)."""
    with get_connection() as conn:
        conn.execute("DELETE FROM shop_recovery_codes WHERE shop_id = %s", (shop_id,))
        conn.cursor().executemany(
            "INSERT INTO shop_recovery_codes (shop_id, code_hash) VALUES (%s, %s)",
            [(shop_id, code_hash) for code_hash in recovery_hashes],
        )


def list_unused_recovery_codes(shop_id):
    """The recovery codes that have not been used yet: id and hash (never the code itself)."""
    with get_connection() as conn:
        return conn.execute(
            "SELECT id, code_hash FROM shop_recovery_codes WHERE shop_id = %s AND used_at IS NULL ORDER BY id",
            (shop_id,),
        ).fetchall()


def use_recovery_code(shop_id, code_id):
    """
    Marks one recovery code as used. The check and the mark are ONE statement, so a code
    can never work twice, even when two requests arrive together. Returns True if this call used it.
    """
    with get_connection() as conn:
        row = conn.execute(
            "UPDATE shop_recovery_codes SET used_at = NOW() "
            "WHERE id = %s AND shop_id = %s AND used_at IS NULL RETURNING id",
            (code_id, shop_id),
        ).fetchone()
    return row is not None


def count_unused_recovery_codes(shop_id):
    """How many recovery codes the shop still has."""
    with get_connection() as conn:
        row = conn.execute(
            "SELECT COUNT(*)::int AS count FROM shop_recovery_codes WHERE shop_id = %s AND used_at IS NULL",
            (shop_id,),
        ).fetchone()
    return row["count"]


def delete_shop(shop_id):
    """
    Deletes a shop with ALL its data (customers, orders, products, pictures, codes) in one go.
    Used by the test clean up and never by a web route. Returns True if the shop existed.
    """
    with get_connection() as conn:
        # Children before parents, because of the foreign keys
        conn.execute("DELETE FROM order_items WHERE shop_id = %s", (shop_id,))
        conn.execute("DELETE FROM orders WHERE shop_id = %s", (shop_id,))
        conn.execute("DELETE FROM reminders WHERE shop_id = %s", (shop_id,))
        conn.execute("DELETE FROM transactions WHERE shop_id = %s", (shop_id,))
        conn.execute("DELETE FROM customers WHERE shop_id = %s", (shop_id,))
        conn.execute("DELETE FROM products WHERE shop_id = %s", (shop_id,))
        conn.execute("DELETE FROM categories WHERE shop_id = %s", (shop_id,))
        conn.execute("DELETE FROM product_images WHERE shop_id = %s", (shop_id,))
        conn.execute("DELETE FROM shop_recovery_codes WHERE shop_id = %s", (shop_id,))
        row = conn.execute("DELETE FROM shops WHERE id = %s RETURNING id", (shop_id,)).fetchone()
    return row is not None


# ======================================================================
# Customers
# ======================================================================
def find_customer(shop_id, name):
    """Returns the customer of this shop as a dict, or None if this name is new."""
    with get_connection() as conn:
        return conn.execute(
            "SELECT id, name, phone FROM customers WHERE shop_id = %s AND LOWER(name) = LOWER(%s)",
            (shop_id, name.strip()),
        ).fetchone()


def add_customer(shop_id, name, phone=None):
    """Adds a new customer to the shop and returns them as a dict."""
    with get_connection() as conn:
        return conn.execute(
            "INSERT INTO customers (shop_id, name, phone) VALUES (%s, %s, %s) "
            "RETURNING id, name, phone",
            (shop_id, name.strip(), phone),
        ).fetchone()


def update_phone(shop_id, customer_id, phone):
    """Saves or changes a customer's phone number."""
    with get_connection() as conn:
        conn.execute(
            "UPDATE customers SET phone = %s WHERE id = %s AND shop_id = %s", (phone, customer_id, shop_id)
        )


# ======================================================================
# Transactions (udhaar and payments)
# ======================================================================
def add_transaction(shop_id, customer_id, txn_type, amount, items="", created_at=None):
    """
    Saves one credit (udhaar) or payment and returns its id.
    created_at is optional: we only pass it in tests, to create old entries.
    If it's None, the database uses NOW().
    The customer must belong to this shop, or nothing is saved (ValueError).
    """
    with get_connection() as conn:
        row = conn.execute(
            "INSERT INTO transactions (shop_id, customer_id, type, amount, items, created_at) "
            "SELECT c.shop_id, c.id, %s, %s, %s, COALESCE(%s::timestamptz, NOW()) "
            "FROM customers c WHERE c.id = %s AND c.shop_id = %s RETURNING id",
            (txn_type, int(amount), items, created_at, customer_id, shop_id),
        ).fetchone()
    if row is None:
        raise ValueError("This customer does not belong to this shop.")
    return row["id"]


def get_history(shop_id, customer_id, limit=10):
    """The customer's latest transactions, newest first."""
    with get_connection() as conn:
        return conn.execute(
            "SELECT type, amount, items, created_at FROM transactions "
            "WHERE shop_id = %s AND customer_id = %s ORDER BY created_at DESC LIMIT %s",
            (shop_id, customer_id, limit),
        ).fetchall()


# ======================================================================
# Balances (calculated, never stored)
# ======================================================================
# One query that works out, for every customer of ONE shop (its first %s is the shop_id):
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
    LEFT JOIN transactions t ON t.customer_id = c.id AND t.shop_id = c.shop_id
    WHERE c.shop_id = %s
    GROUP BY c.id
"""
# Note: PostgreSQL needs a name (alias) for a subquery, so below we
# always write ( ... ) AS totals


def get_customer_summary(shop_id, name):
    """Balance, phone and payment dates for one customer, or None if not found."""
    with get_connection() as conn:
        return conn.execute(
            f"SELECT * FROM ({CUSTOMER_TOTALS_SQL}) AS totals "
            "WHERE LOWER(name) = LOWER(%s)",
            (shop_id, name.strip()),
        ).fetchone()


def get_top_dues(shop_id, limit=5):
    """Customers who owe money, biggest balance first."""
    with get_connection() as conn:
        return conn.execute(
            f"SELECT * FROM ({CUSTOMER_TOTALS_SQL}) AS totals "
            "WHERE balance > 0 ORDER BY balance DESC LIMIT %s",
            (shop_id, limit),
        ).fetchall()


def get_overdue_customers(shop_id, days):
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
            (shop_id, days),
        ).fetchall()


# ======================================================================
# Reminders
# ======================================================================
def add_reminder(shop_id, customer_id, message):
    """Saves a drafted reminder and returns its id. The customer must belong to this shop."""
    with get_connection() as conn:
        row = conn.execute(
            "INSERT INTO reminders (shop_id, customer_id, message) "
            "SELECT c.shop_id, c.id, %s FROM customers c WHERE c.id = %s AND c.shop_id = %s RETURNING id",
            (message, customer_id, shop_id),
        ).fetchone()
    if row is None:
        raise ValueError("This customer does not belong to this shop.")
    return row["id"]


def update_reminder_status(shop_id, reminder_id, status):
    """Changes a reminder's status, and records the time when it is sent."""
    with get_connection() as conn:
        conn.execute(
            "UPDATE reminders "
            "SET status = %s, "
            "    sent_at = CASE WHEN %s = 'sent' THEN NOW() ELSE sent_at END "
            "WHERE id = %s AND shop_id = %s",
            (status, status, reminder_id, shop_id),
        )


# ======================================================================
# Extra read functions used by the API (they only read, nothing changes)
# ======================================================================
def get_customer_by_id(shop_id, customer_id):
    """Returns the customer as a dict, or None if the id does not exist in this shop."""
    with get_connection() as conn:
        return conn.execute(
            "SELECT id, name, phone, address FROM customers WHERE id = %s AND shop_id = %s",
            (customer_id, shop_id),
        ).fetchone()


def update_address(shop_id, customer_id, address):
    """Saves or clears a customer's address. An empty text is stored as no address."""
    with get_connection() as conn:
        conn.execute(
            "UPDATE customers SET address = %s WHERE id = %s AND shop_id = %s",
            ((address or "").strip() or None, customer_id, shop_id),
        )


def get_daily_totals(shop_id):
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
            "FROM transactions WHERE shop_id = %s GROUP BY day ORDER BY day",
            (shop_id,),
        ).fetchall()


def _transactions_between(conn, shop_id, customer_id, start, end):
    """The query behind get_transactions_between, using a connection that is already open."""
    return conn.execute(
        "SELECT type, amount, items, created_at FROM transactions "
        "WHERE shop_id = %s AND customer_id = %s "
        "AND (%s::date IS NULL OR created_at::date >= %s::date) "
        "AND (%s::date IS NULL OR created_at::date <= %s::date) "
        "ORDER BY created_at, id",
        (shop_id, customer_id, start, start, end, end),
    ).fetchall()


def _balance_before(conn, shop_id, customer_id, day):
    """The query behind get_balance_before, using a connection that is already open."""
    row = conn.execute(
        "SELECT COALESCE(SUM(CASE WHEN type = 'credit' THEN amount ELSE -amount END), 0) AS balance "
        "FROM transactions WHERE shop_id = %s AND customer_id = %s AND created_at::date < %s::date",
        (shop_id, customer_id, day),
    ).fetchone()
    return int(row["balance"])


def get_transactions_between(shop_id, customer_id, start=None, end=None):
    """
    One customer's transactions from the start date to the end date, both days
    included, oldest first. Dates are Indian dates (the connection uses IST).
    start or end can be None, which means no limit on that side.
    Used for bills.
    """
    with get_connection() as conn:
        return _transactions_between(conn, shop_id, customer_id, start, end)


def get_balance_before(shop_id, customer_id, day):
    """
    What the customer owed at the start of `day`: all udhaar minus all
    payments on earlier days. Never stored, always calculated.
    """
    with get_connection() as conn:
        return _balance_before(conn, shop_id, customer_id, day)


def get_bill_data(shop_id, customer_id, start=None, end=None):
    """
    Everything a bill needs, read over ONE connection (opening a connection to
    Neon is slow, so three separate calls would make the bill take three times longer):
    the customer, what they owed before `start`, and the transactions in the range.
    Returns None if the customer does not exist in this shop.
    """
    with get_connection() as conn:
        customer = conn.execute(
            "SELECT id, name, phone, address FROM customers WHERE id = %s AND shop_id = %s",
            (customer_id, shop_id),
        ).fetchone()
        if customer is None:
            return None
        previous_balance = _balance_before(conn, shop_id, customer_id, start) if start else 0
        transactions = _transactions_between(conn, shop_id, customer_id, start, end)
    return {"customer": customer, "previous_balance": previous_balance, "transactions": transactions}


def get_all_customers(shop_id):
    """Every customer of the shop with balance and payment dates, biggest balance first."""
    with get_connection() as conn:
        return conn.execute(
            f"SELECT * FROM ({CUSTOMER_TOTALS_SQL}) AS totals "
            "ORDER BY balance DESC, name ASC",
            (shop_id,),
        ).fetchall()


def list_reminders(shop_id, limit=50):
    """The latest reminders of the shop with the customer's name, newest first."""
    with get_connection() as conn:
        return conn.execute(
            "SELECT r.id, r.customer_id, c.name AS customer_name, r.message, "
            "       r.status, r.created_at, r.sent_at "
            "FROM reminders r JOIN customers c ON c.id = r.customer_id "
            "WHERE r.shop_id = %s "
            "ORDER BY r.created_at DESC, r.id DESC LIMIT %s",
            (shop_id, limit),
        ).fetchall()


# ======================================================================
# Online shop: categories
# ======================================================================
def list_categories(shop_id):
    """Every category of the shop in display order."""
    with get_connection() as conn:
        return conn.execute(
            "SELECT id, name, emoji, sort_order FROM categories WHERE shop_id = %s ORDER BY sort_order, id",
            (shop_id,),
        ).fetchall()


def add_category(shop_id, name, emoji=""):
    """Adds a category at the end of the shop's list and returns it."""
    with get_connection() as conn:
        return conn.execute(
            "INSERT INTO categories (shop_id, name, emoji, sort_order) "
            "VALUES (%s, %s, %s, (SELECT COALESCE(MAX(sort_order), 0) + 1 FROM categories WHERE shop_id = %s)) "
            "RETURNING id, name, emoji, sort_order",
            (shop_id, name.strip(), (emoji or "").strip(), shop_id),
        ).fetchone()


def update_category(shop_id, category_id, changes):
    """
    Changes some fields of a category. `changes` may hold name, emoji, name_hi and
    name_mr (an empty name_hi or name_mr is stored as no translation).
    Returns the category, or None if it does not exist in this shop.
    """
    allowed = ("name", "emoji", "name_hi", "name_mr")
    fields = {key: value for key, value in changes.items() if key in allowed}
    if not fields:
        with get_connection() as conn:
            return conn.execute(
                "SELECT id, name, name_hi, name_mr, emoji, sort_order FROM categories "
                "WHERE id = %s AND shop_id = %s",
                (category_id, shop_id),
            ).fetchone()
    # The column names come from the fixed list above, the values use %s
    assignments = ", ".join(f"{column} = %s" for column in fields)
    with get_connection() as conn:
        return conn.execute(
            f"UPDATE categories SET {assignments} WHERE id = %s AND shop_id = %s "
            "RETURNING id, name, name_hi, name_mr, emoji, sort_order",
            (*fields.values(), category_id, shop_id),
        ).fetchone()


def delete_category(shop_id, category_id):
    """
    Deletes a category that has no products.
    Returns "deleted", "has_products" (nothing is deleted) or "not_found".
    """
    with get_connection() as conn:
        if conn.execute(
            "SELECT 1 FROM categories WHERE id = %s AND shop_id = %s", (category_id, shop_id)
        ).fetchone() is None:
            return "not_found"
        if conn.execute(
            "SELECT 1 FROM products WHERE category_id = %s AND shop_id = %s LIMIT 1", (category_id, shop_id)
        ).fetchone():
            return "has_products"
        row = conn.execute(
            "DELETE FROM categories WHERE id = %s AND shop_id = %s RETURNING image_id", (category_id, shop_id)
        ).fetchone()
        _drop_image_if_unused(conn, row["image_id"])
    return "deleted"


def _move_in_order(conn, table, scope_sql, scope_params, item_id, direction):
    """
    Swaps an item with its neighbour in the display order ("up" or "down"),
    then numbers the whole list 1, 2, 3... again. `table` and `scope_sql`
    are fixed text written in this file, never typed by a user; the scope
    always includes the shop_id, so only this shop's list is touched.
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


def move_category(shop_id, category_id, direction):
    """Moves a category one place up or down. Returns False if it does not exist."""
    with get_connection() as conn:
        return _move_in_order(conn, "categories", "WHERE shop_id = %s", (shop_id,), category_id, direction)


# ======================================================================
# Online shop: products
# ======================================================================
def get_catalogue(shop_id):
    """
    The whole shop: a list of categories, each with its products
    (available or not) under the key "products". Categories without products
    are included too; the caller decides whether to show them.
    A product with a stock count of 0 shows is_available False (it is sold out).
    """
    with get_connection() as conn:
        # The photo credit (source, photographer, url) comes from product_images; the image bytes do not
        categories = conn.execute(
            "SELECT c.id, c.name, c.name_hi, c.name_mr, c.emoji, c.sort_order, c.image_id, "
            "       i.source AS image_source, i.photographer AS image_photographer, i.source_url AS image_url "
            "FROM categories c LEFT JOIN product_images i ON i.id = c.image_id "
            "WHERE c.shop_id = %s ORDER BY c.sort_order, c.id",
            (shop_id,),
        ).fetchall()
        products = conn.execute(
            "SELECT p.id, p.category_id, p.name, p.name_hi, p.name_mr, p.price, p.unit, p.sort_order, p.image_id, "
            "       p.stock_quantity, p.is_available AND (p.stock_quantity IS NULL OR p.stock_quantity > 0) AS is_available, "
            "       p.is_available AS switched_on, "
            "       i.source AS image_source, i.photographer AS image_photographer, i.source_url AS image_url "
            "FROM products p LEFT JOIN product_images i ON i.id = p.image_id "
            "WHERE p.shop_id = %s ORDER BY p.sort_order, p.id",
            (shop_id,),
        ).fetchall()
    by_category = {category["id"]: [] for category in categories}
    for product in products:
        by_category[product["category_id"]].append(product)
    return [{**category, "products": by_category[category["id"]]} for category in categories]


def list_all_products(shop_id):
    """
    Every product of the shop (even out of stock ones) with its category name, in shop
    order: category order first, then product order. The AI price lookup
    uses this, and the first matching product wins.
    """
    with get_connection() as conn:
        return conn.execute(
            "SELECT p.id, p.category_id, c.name AS category_name, p.name, p.name_hi, p.name_mr, p.price, p.unit, "
            "       p.is_available AND (p.stock_quantity IS NULL OR p.stock_quantity > 0) AS is_available "
            "FROM products p JOIN categories c ON c.id = p.category_id "
            "WHERE p.shop_id = %s "
            "ORDER BY c.sort_order, c.id, p.sort_order, p.id",
            (shop_id,),
        ).fetchall()


def get_products_by_ids(shop_id, product_ids):
    """
    The products of this shop with these ids, as a dict {id: product}. Unknown ids,
    and ids that belong to ANOTHER shop, are simply missing.
    """
    ids = list({int(one_id) for one_id in product_ids})
    if not ids:
        return {}
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT id, category_id, name, price, unit, stock_quantity, "
            "       is_available AND (stock_quantity IS NULL OR stock_quantity > 0) AS is_available "
            "FROM products WHERE shop_id = %s AND id = ANY(%s)",
            (shop_id, ids),
        ).fetchall()
    return {row["id"]: row for row in rows}


def get_product(shop_id, product_id):
    """One product of the shop as a dict, or None."""
    return get_products_by_ids(shop_id, [product_id]).get(product_id)


_PRODUCT_RETURNING = (
    "id, category_id, name, name_hi, name_mr, price, unit, is_available, stock_quantity, image_id"
)


def add_product(shop_id, category_id, name, price, unit, stock_quantity=None):
    """Adds a product at the end of its category. Returns it, or None if the category is not in this shop."""
    with get_connection() as conn:
        if conn.execute(
            "SELECT 1 FROM categories WHERE id = %s AND shop_id = %s", (category_id, shop_id)
        ).fetchone() is None:
            return None
        return conn.execute(
            "INSERT INTO products (shop_id, category_id, name, price, unit, stock_quantity, sort_order) "
            "VALUES (%s, %s, %s, %s, %s, %s, "
            "  (SELECT COALESCE(MAX(sort_order), 0) + 1 FROM products WHERE category_id = %s AND shop_id = %s)) "
            f"RETURNING {_PRODUCT_RETURNING}",
            (shop_id, category_id, name.strip(), int(price), unit.strip(), stock_quantity, category_id, shop_id),
        ).fetchone()


# The only columns the shopkeeper may change on a product
_PRODUCT_COLUMNS = (
    "name", "name_hi", "name_mr", "price", "unit", "is_available", "category_id", "stock_quantity",
)


def update_product(shop_id, product_id, changes):
    """
    Changes some fields of a product. `changes` is a dict that may hold
    name, price, unit, is_available, category_id and stock_quantity (None means
    "do not count the stock"). Returns the product, or None if it does not exist in this shop.
    """
    fields = {key: value for key, value in changes.items() if key in _PRODUCT_COLUMNS}
    if not fields:
        return get_product(shop_id, product_id)
    # The column names come from the fixed list above, the values use %s
    assignments = ", ".join(f"{column} = %s" for column in fields)
    with get_connection() as conn:
        # A product can only move to a category of the SAME shop
        if "category_id" in fields and conn.execute(
            "SELECT 1 FROM categories WHERE id = %s AND shop_id = %s", (fields["category_id"], shop_id)
        ).fetchone() is None:
            return None
        return conn.execute(
            f"UPDATE products SET {assignments} WHERE id = %s AND shop_id = %s RETURNING {_PRODUCT_RETURNING}",
            (*fields.values(), product_id, shop_id),
        ).fetchone()


def delete_product(shop_id, product_id):
    """Deletes a product. Old orders keep their own copy of its name and price. Returns True if it existed."""
    with get_connection() as conn:
        row = conn.execute(
            "DELETE FROM products WHERE id = %s AND shop_id = %s RETURNING id, image_id", (product_id, shop_id)
        ).fetchone()
        if row is not None:
            _drop_image_if_unused(conn, row["image_id"])  # its photo goes too, if nothing else uses it
    return row is not None


def move_product(shop_id, product_id, direction):
    """Moves a product one place up or down inside its category. Returns False if not found."""
    with get_connection() as conn:
        row = conn.execute(
            "SELECT category_id FROM products WHERE id = %s AND shop_id = %s", (product_id, shop_id)
        ).fetchone()
        if row is None:
            return False
        return _move_in_order(
            conn, "products", "WHERE shop_id = %s AND category_id = %s",
            (shop_id, row["category_id"]), product_id, direction,
        )


# ======================================================================
# Online shop: photos
# ======================================================================
# The two kinds of things that can have a photo, and their table names.
# These names are fixed text in this file, never typed by a user.
_IMAGE_TABLES = {"product": "products", "category": "categories"}


def save_image(conn, shop_id, data, content_type, width, height, source, photographer=None, source_url=None, prompt=None):
    """Saves one photo row on an open connection and returns its id. `prompt` is kept for AI pictures."""
    row = conn.execute(
        "INSERT INTO product_images (shop_id, data, content_type, width, height, source, photographer, source_url, prompt) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s) RETURNING id",
        (shop_id, data, content_type, width, height, source, photographer, source_url, prompt),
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
    shop_id, kind, item_id, data, content_type, width, height, source, photographer=None, source_url=None, prompt=None
):
    """
    Gives a product or category of this shop a new photo (kind is "product" or "category"),
    replacing the old one. Everything happens in ONE go. Returns the new image
    id, or None if the product or category does not exist in this shop.
    """
    table = _IMAGE_TABLES[kind]
    with get_connection() as conn:
        old = conn.execute(
            f"SELECT image_id FROM {table} WHERE id = %s AND shop_id = %s FOR UPDATE", (item_id, shop_id)
        ).fetchone()
        if old is None:
            return None
        image_id = save_image(conn, shop_id, data, content_type, width, height, source, photographer, source_url, prompt)
        conn.execute(f"UPDATE {table} SET image_id = %s WHERE id = %s AND shop_id = %s", (image_id, item_id, shop_id))
        _drop_image_if_unused(conn, old["image_id"])
    return image_id


def remove_image(shop_id, kind, item_id):
    """Removes the photo of a product or category. Returns False if it does not exist in this shop."""
    table = _IMAGE_TABLES[kind]
    with get_connection() as conn:
        old = conn.execute(
            f"SELECT image_id FROM {table} WHERE id = %s AND shop_id = %s FOR UPDATE", (item_id, shop_id)
        ).fetchone()
        if old is None:
            return False
        conn.execute(f"UPDATE {table} SET image_id = NULL WHERE id = %s AND shop_id = %s", (item_id, shop_id))
        _drop_image_if_unused(conn, old["image_id"])
    return True


def get_image(image_id):
    """One photo (data, content_type, created_at) for the public image route, or None."""
    with get_connection() as conn:
        return conn.execute(
            "SELECT data, content_type, created_at FROM product_images WHERE id = %s", (image_id,)
        ).fetchone()


def list_items_for_images(shop_id, kind, only_missing=True, item_id=None):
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
                "WHERE p.shop_id = %s "
                "AND (%s::int IS NULL OR p.id = %s) AND (%s::int IS NOT NULL OR NOT %s OR p.image_id IS NULL) "
                "ORDER BY c.sort_order, p.sort_order, p.id",
                (shop_id, item_id, item_id, item_id, only_missing),
            ).fetchall()
        return conn.execute(
            "SELECT c.id, c.name, NULL AS category_name FROM categories c "
            "WHERE c.shop_id = %s "
            "AND (%s::int IS NULL OR c.id = %s) AND (%s::int IS NOT NULL OR NOT %s OR c.image_id IS NULL) "
            "ORDER BY c.sort_order, c.id",
            (shop_id, item_id, item_id, item_id, only_missing),
        ).fetchall()


# ======================================================================
# Online shop: names in Hindi and Marathi
# ======================================================================
def list_items_to_translate(shop_id, kind, only_missing=True):
    """
    Products or categories for the translation script: id, name, name_hi and name_mr.
    `only_missing` keeps only those that lack a Hindi or a Marathi name.
    """
    table = _IMAGE_TABLES[kind]
    with get_connection() as conn:
        return conn.execute(
            f"SELECT id, name, name_hi, name_mr FROM {table} "
            "WHERE shop_id = %s AND (NOT %s OR name_hi IS NULL OR name_mr IS NULL) ORDER BY id",
            (shop_id, only_missing),
        ).fetchall()


def set_translations(shop_id, kind, item_id, name_hi, name_mr, overwrite=False):
    """
    Saves the Hindi and Marathi names of a product or category. A name that is
    already saved is kept, unless `overwrite` is True (the shopkeeper's own edits are never lost).
    """
    table = _IMAGE_TABLES[kind]
    with get_connection() as conn:
        if overwrite:
            conn.execute(
                f"UPDATE {table} SET name_hi = %s, name_mr = %s WHERE id = %s AND shop_id = %s",
                (name_hi, name_mr, item_id, shop_id),
            )
        else:
            conn.execute(
                f"UPDATE {table} SET name_hi = COALESCE(name_hi, %s), name_mr = COALESCE(name_mr, %s) "
                "WHERE id = %s AND shop_id = %s",
                (name_hi, name_mr, item_id, shop_id),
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


def seed_catalogue(shop_id):
    """
    Adds the starter catalogue to ONE shop, but ONLY if that shop has no products yet, so it
    never overwrites or duplicates what the shopkeeper has set up. New shops start empty;
    this is for tests and for a shopkeeper who asks for it.
    Returns how many products were added (0 when nothing was needed).
    """
    with get_connection() as conn:
        if conn.execute("SELECT 1 FROM products WHERE shop_id = %s LIMIT 1", (shop_id,)).fetchone():
            return 0
        added = 0
        for category_number, (category_name, emoji, items) in enumerate(STARTER_CATALOGUE, start=1):
            # The shopkeeper may already have made an empty category with this name
            row = conn.execute(
                "SELECT id FROM categories WHERE shop_id = %s AND LOWER(name) = LOWER(%s)", (shop_id, category_name)
            ).fetchone()
            if row is None:
                row = conn.execute(
                    "INSERT INTO categories (shop_id, name, emoji, sort_order) VALUES (%s, %s, %s, %s) RETURNING id",
                    (shop_id, category_name, emoji, category_number),
                ).fetchone()
            conn.cursor().executemany(
                "INSERT INTO products (shop_id, category_id, name, price, unit, sort_order) "
                "VALUES (%s, %s, %s, %s, %s, %s)",
                [
                    (shop_id, row["id"], name, price, unit, number)
                    for number, (name, price, unit) in enumerate(items, start=1)
                ],
            )
            added += len(items)
    return added


# ======================================================================
# Online shop: orders
# ======================================================================
def create_order(shop_id, customer_name, customer_phone, address, landmark, note, total, lines):
    """
    Saves an order and all its lines in ONE go (all or nothing).
    `lines` is a list of dicts with product_id, product_name, unit, price,
    quantity and line_total. Returns the new order (id, status, created_at).
    """
    with get_connection() as conn:
        order = conn.execute(
            "INSERT INTO orders (shop_id, customer_name, customer_phone, address, landmark, note, total) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s) RETURNING id, status, created_at",
            (shop_id, customer_name, customer_phone, address, landmark or None, note or None, int(total)),
        ).fetchone()
        conn.cursor().executemany(
            "INSERT INTO order_items (shop_id, order_id, product_id, product_name, unit, price, quantity, line_total) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
            [
                (shop_id, order["id"], line["product_id"], line["product_name"], line["unit"],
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


def list_orders(shop_id, status=None, limit=200):
    """
    The shop's orders newest first, each with item_count (total quantity of all items).
    `status` is optional; without it every status is returned.
    """
    with get_connection() as conn:
        return conn.execute(
            f"SELECT {_ORDER_COLUMNS}, "
            "  COALESCE((SELECT SUM(quantity) FROM order_items i WHERE i.order_id = o.id), 0)::int AS item_count "
            "FROM orders o WHERE o.shop_id = %s AND (%s::text IS NULL OR o.status = %s) "
            "ORDER BY o.created_at DESC, o.id DESC LIMIT %s",
            (shop_id, status, status, limit),
        ).fetchall()


def get_order(shop_id, order_id):
    """One order of the shop with its lines under the key "items", or None if it does not exist here."""
    with get_connection() as conn:
        order = conn.execute(
            f"SELECT {_ORDER_COLUMNS} FROM orders o WHERE o.id = %s AND o.shop_id = %s", (order_id, shop_id)
        ).fetchone()
        if order is None:
            return None
        items = conn.execute(
            "SELECT product_id, product_name, unit, price, quantity, line_total "
            "FROM order_items WHERE order_id = %s AND shop_id = %s ORDER BY id",
            (order_id, shop_id),
        ).fetchall()
    return {**order, "items": items}


# These statuses mean "the shop accepted this order", so the stock is taken off
_STOCK_TAKEN_STATUSES = ("confirmed", "delivered")


def set_order_status(shop_id, order_id, status):
    """
    Changes an order's status (the database only accepts the four allowed words). Returns True if found.
    The stock of the products that count their stock goes down ONCE when the order becomes
    confirmed (or delivered), and comes back if the order is cancelled or put back to new.
    Everything happens in one go, so the status and the stock can never disagree.
    """
    with get_connection() as conn:
        order = conn.execute(
            "SELECT stock_deducted_at FROM orders WHERE id = %s AND shop_id = %s FOR UPDATE", (order_id, shop_id)
        ).fetchone()
        if order is None:
            return False
        conn.execute("UPDATE orders SET status = %s WHERE id = %s AND shop_id = %s", (status, order_id, shop_id))
        taken = order["stock_deducted_at"] is not None
        if status in _STOCK_TAKEN_STATUSES and not taken:
            conn.execute(
                "UPDATE products p SET stock_quantity = GREATEST(p.stock_quantity - q.quantity, 0) "
                "FROM (SELECT product_id, SUM(quantity)::int AS quantity FROM order_items "
                "      WHERE order_id = %s AND shop_id = %s AND product_id IS NOT NULL GROUP BY product_id) q "
                "WHERE p.id = q.product_id AND p.shop_id = %s AND p.stock_quantity IS NOT NULL",
                (order_id, shop_id, shop_id),
            )
            conn.execute("UPDATE orders SET stock_deducted_at = NOW() WHERE id = %s", (order_id,))
        elif status not in _STOCK_TAKEN_STATUSES and taken:
            conn.execute(
                "UPDATE products p SET stock_quantity = p.stock_quantity + q.quantity "
                "FROM (SELECT product_id, SUM(quantity)::int AS quantity FROM order_items "
                "      WHERE order_id = %s AND shop_id = %s AND product_id IS NOT NULL GROUP BY product_id) q "
                "WHERE p.id = q.product_id AND p.shop_id = %s AND p.stock_quantity IS NOT NULL",
                (order_id, shop_id, shop_id),
            )
            conn.execute("UPDATE orders SET stock_deducted_at = NULL WHERE id = %s", (order_id,))
    return True


def count_orders_by_status(shop_id):
    """How many of the shop's orders are in each status, e.g. {"new": 3, "delivered": 10}."""
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT status, COUNT(*)::int AS count FROM orders WHERE shop_id = %s GROUP BY status", (shop_id,)
        ).fetchall()
    return {row["status"]: row["count"] for row in rows}


def get_recent_order_totals(shop_id, days=120):
    """
    The time and total of every order of the shop from the last `days` days, cancelled orders
    left out. stats.orders_per_day turns them into one row per Indian day for
    the dashboard orders graph.
    """
    with get_connection() as conn:
        return conn.execute(
            "SELECT created_at, total FROM orders "
            "WHERE shop_id = %s AND status <> 'cancelled' AND created_at > NOW() - make_interval(days => %s::int) "
            "ORDER BY created_at",
            (shop_id, days),
        ).fetchall()


def count_recent_orders_by_phone(shop_id, phone, hours=1):
    """How many orders this phone number placed in this shop in the last `hours` hours (for rate limiting)."""
    with get_connection() as conn:
        row = conn.execute(
            "SELECT COUNT(*)::int AS count FROM orders "
            "WHERE shop_id = %s AND customer_phone = %s AND created_at > NOW() - make_interval(hours => %s::int)",
            (shop_id, phone, hours),
        ).fetchone()
    return row["count"]


def claim_order_for_khata(shop_id, order_id):
    """
    Marks an order as "being added to the khata", but only if that has not
    happened yet and the order is not cancelled. The check and the mark are
    ONE statement, so two quick taps can never both succeed.
    Returns True if this call got it.
    """
    with get_connection() as conn:
        row = conn.execute(
            "UPDATE orders SET khata_added_at = NOW() "
            "WHERE id = %s AND shop_id = %s AND khata_added_at IS NULL AND status <> 'cancelled' RETURNING id",
            (order_id, shop_id),
        ).fetchone()
    return row is not None


def finish_khata_claim(shop_id, order_id, transaction_id):
    """Remembers which khata entry belongs to the order."""
    with get_connection() as conn:
        conn.execute(
            "UPDATE orders SET khata_transaction_id = %s WHERE id = %s AND shop_id = %s",
            (transaction_id, order_id, shop_id),
        )


def release_khata_claim(shop_id, order_id):
    """Undoes claim_order_for_khata when saving the khata entry failed, so the shopkeeper can retry."""
    with get_connection() as conn:
        conn.execute(
            "UPDATE orders SET khata_added_at = NULL, khata_transaction_id = NULL WHERE id = %s AND shop_id = %s",
            (order_id, shop_id),
        )
