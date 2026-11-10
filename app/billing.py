# billing.py
# Job of this file: build the data of a customer's bill (invoice).
# The bill has one row per day of purchases, a list of payments, the balance
# owed before the bill starts, and the summary totals.
# Everything is calculated from the transactions. Nothing is stored.
# Plain Python, no AI and no database, so it is easy to test.

from datetime import date

from app.formatting import IST


def _day_of(transaction: dict) -> date:
    """The Indian calendar date of a transaction."""
    return transaction["created_at"].astimezone(IST).date()


def group_purchases_by_day(transactions: list[dict]) -> list[dict]:
    """
    Combines all the credits (udhaar) of the same day into ONE row:
    {"date", "items", "total"}. `items` lists everything bought that day,
    comma separated (empty if only amounts were written down).
    Payments are ignored here. Rows come oldest day first.
    """
    days: dict[date, dict] = {}
    for transaction in sorted(transactions, key=lambda txn: txn["created_at"]):
        if transaction["type"] != "credit":
            continue
        row = days.setdefault(_day_of(transaction), {"items": [], "total": 0})
        if (transaction.get("items") or "").strip():
            row["items"].append(transaction["items"].strip())
        row["total"] += int(transaction["amount"])
    return [
        {"date": day.isoformat(), "items": ", ".join(row["items"]), "total": row["total"]}
        for day, row in sorted(days.items())
    ]


def list_payments(transactions: list[dict]) -> list[dict]:
    """Every payment as {"date", "amount"}, oldest first."""
    ordered = sorted(transactions, key=lambda txn: txn["created_at"])
    return [
        {"date": _day_of(txn).isoformat(), "amount": int(txn["amount"])} for txn in ordered if txn["type"] == "payment"
    ]


def bill_number(customer_id: int, bill_date: date) -> str:
    """For example HK-12-20261111 (customer 12, bill made on 11 Nov 2026)."""
    return f"HK-{customer_id}-{bill_date:%Y%m%d}"


def build_bill(
    shop: dict,
    customer: dict,
    transactions: list[dict],
    previous_balance: int,
    start: date | None,
    end: date | None,
    today: date,
) -> dict:
    """
    Puts the whole bill together.
      transactions     : only the transactions inside the date range
      previous_balance : what the customer owed before `start` (0 for "all time")
      start, end       : the range asked for; None means from the first entry / until today
    Balance due = previous balance + total purchases - total paid, so the last
    number is right even when the bill does not start at the first entry.
    """
    purchases = group_purchases_by_day(transactions)
    payments = list_payments(transactions)
    total_purchases = sum(row["total"] for row in purchases)
    total_paid = sum(payment["amount"] for payment in payments)

    first_entry = min((_day_of(txn) for txn in transactions), default=None)
    shown_start = start or first_entry or today
    shown_end = end or today

    return {
        "shop": shop,
        "customer": customer,
        "bill_number": bill_number(customer["id"], today),
        "bill_date": today.isoformat(),
        "range": {"start": shown_start.isoformat(), "end": shown_end.isoformat(), "all_time": start is None and end is None},
        "previous_balance": previous_balance,
        "purchases": purchases,
        "payments": payments,
        "summary": {
            "previous_balance": previous_balance,
            "total_purchases": total_purchases,
            "total_paid": total_paid,
            "balance_due": previous_balance + total_purchases - total_paid,
        },
    }
