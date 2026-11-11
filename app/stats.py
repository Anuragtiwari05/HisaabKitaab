# stats.py
# Job of this file: turn raw ledger rows into the numbers the charts show.
# Plain Python, no AI and no database, so it is easy to test.

from datetime import date, timedelta

from app.formatting import IST


def build_daily_series(rows: list[dict], days: int, today: date) -> list[dict]:
    """
    One entry for each of the last `days` days (including today), oldest first:
    udhaar given that day, payments received that day, and the total
    outstanding (all udhaar minus all payments) at the end of that day.
    `rows` holds one dict per day that had entries: {"day", "credit", "payment"}.
    Days without entries are filled with zeros, so the chart has no gaps.
    """
    start = today - timedelta(days=days - 1)
    # Whatever was already owed before the first day shown
    outstanding = sum(row["credit"] - row["payment"] for row in rows if row["day"] < start)
    by_day = {row["day"]: row for row in rows}

    series = []
    for offset in range(days):
        day = start + timedelta(days=offset)
        row = by_day.get(day)
        credit = int(row["credit"]) if row else 0
        payment = int(row["payment"]) if row else 0
        outstanding += credit - payment
        series.append({"date": day.isoformat(), "credit": credit, "payment": payment, "outstanding": outstanding})
    return series


def orders_per_day(orders: list[dict], days: int, today: date) -> list[dict]:
    """
    One entry for each of the last `days` days (including today), oldest first:
    {"date", "orders" (how many) and "value" (total rupees)}.
    `orders` holds {"created_at" (with time zone), "total"}. The day of an order is
    its INDIAN calendar day, so an order at 11:30 pm India time is counted on that
    day, not on the next day in UTC. Days without orders are filled with zeros.
    """
    start = today - timedelta(days=days - 1)
    counts: dict[date, dict] = {}
    for order in orders:
        day = order["created_at"].astimezone(IST).date()
        row = counts.setdefault(day, {"orders": 0, "value": 0})
        row["orders"] += 1
        row["value"] += int(order["total"])
    series = []
    for offset in range(days):
        day = start + timedelta(days=offset)
        row = counts.get(day, {"orders": 0, "value": 0})
        series.append({"date": day.isoformat(), "orders": row["orders"], "value": row["value"]})
    return series


def summarize_orders(series: list[dict], new_orders: int) -> dict:
    """The stat cards above the orders graph: orders in the range, their total value, the average value, new orders waiting."""
    orders = sum(point["orders"] for point in series)
    value = sum(point["value"] for point in series)
    return {
        "orders": orders,
        "total_value": value,
        "average_value": round(value / orders) if orders else 0,
        "new_orders": new_orders,
    }


def summarize_customer(transactions: list[dict]) -> dict:
    """
    The full picture of one customer from all their transactions:
      totals : total udhaar, total paid, balance, number of entries, first and last entry date
      daily  : for each day with entries, udhaar, payment and the balance at the end of the day
      ledger : every transaction, newest first, with the balance right after it
    Transactions need "type", "amount", "items" and "created_at" (a date with time zone).
    """
    ordered = sorted(transactions, key=lambda txn: txn["created_at"])
    balance = 0
    ledger = []
    daily: dict[date, dict] = {}

    for txn in ordered:
        amount = int(txn["amount"])
        signed = amount if txn["type"] == "credit" else -amount
        balance += signed
        day = txn["created_at"].astimezone(IST).date()
        entry = daily.setdefault(day, {"date": day.isoformat(), "credit": 0, "payment": 0, "balance": 0})
        entry[txn["type"]] += amount
        entry["balance"] = balance
        ledger.append({**txn, "balance_after": balance})

    total_credit = sum(int(t["amount"]) for t in ordered if t["type"] == "credit")
    total_payment = sum(int(t["amount"]) for t in ordered if t["type"] == "payment")
    return {
        "totals": {
            "total_credit": total_credit,
            "total_payment": total_payment,
            "balance": total_credit - total_payment,
            "entries": len(ordered),
            "first_entry": min(daily).isoformat() if daily else None,
            "last_entry": max(daily).isoformat() if daily else None,
        },
        "daily": list(daily.values()),
        "ledger": list(reversed(ledger)),
    }
