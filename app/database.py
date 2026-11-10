# database.py
# Job of this file: the shop's digital notebook, stored on Neon PostgreSQL.
# Creates the 3 tables and has one small function for every
# read or write the app needs. No AI here, just Python and SQL.

from contextlib import contextmanager
from datetime import datetime, timedelta, timezone

import psycopg
from psycopg.rows import dict_row

from app.config import DATABASE_URL


# ======================================================================
# Connection helper
# ======================================================================
@contextmanager
def get_connection():
    """
    Opens a connection to Neon. psycopg's `with` block:
    commits (saves) if everything worked,
    rolls back (cancels) if anything failed,
    and always closes the connection.
    Use it like:  with get_connection() as conn: ...
    """
    # dict_row makes every row come back as a dictionary: row["name"]
    with psycopg.connect(DATABASE_URL, row_factory=dict_row) as conn:
        # Show all dates and times in Indian time
        conn.execute("SET TIME ZONE 'Asia/Kolkata'")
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