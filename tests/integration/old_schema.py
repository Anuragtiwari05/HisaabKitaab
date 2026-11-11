# old_schema.py
# Job of this file: the table definitions of the ONE-SHOP version of HisaabKitaab (before shops existed),
# copied from the old database.py. The migration test builds these tables, fills them, and checks
# that python -m app.migrate_multishop moves everything to the first shop.

OLD_SCHEMA_STATEMENTS = [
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
