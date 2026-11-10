# tools.py
# Job of this file: the ledger "tools" the answer agent can call.
# The AI decides WHICH tool to call, but the numbers always come from
# the database through these small functions, so it cannot invent them.

from difflib import get_close_matches

from langchain_core.tools import tool

from app import database as db
from app.config import OVERDUE_DAYS
from app.formatting import days_since, format_date, format_rupees
from app.schemas import clean_customer_name


def _not_found_message(name: str) -> str:
    """Tells the agent a customer does not exist, and suggests similar names."""
    names = [customer["name"] for customer in db.get_all_customers()]
    similar = get_close_matches(name, names, n=3, cutoff=0.6)
    hint = f" Similar names: {', '.join(similar)}." if similar else ""
    return f"No customer named '{name}' was found.{hint}"


@tool
def get_balance(customer_name: str) -> str:
    """Get how much one customer owes (balance), their phone and last payment date."""
    summary = db.get_customer_summary(clean_customer_name(customer_name))
    if summary is None:
        return _not_found_message(customer_name)
    balance = summary["balance"]
    status = f"owes {format_rupees(balance)}" if balance > 0 else (
        "has nothing pending" if balance == 0 else f"has paid {format_rupees(-balance)} in advance"
    )
    return (
        f"{summary['name']} {status}. "
        f"Last payment: {format_date(summary['last_payment'])}. "
        f"Phone saved: {'yes' if summary['phone'] else 'no'}."
    )


@tool
def get_top_dues(limit: int = 5) -> str:
    """Get the customers who owe the most money, biggest first."""
    customers = db.get_top_dues(limit)
    if not customers:
        return "Nobody owes any money right now."
    lines = [f"{i}. {c['name']}: {format_rupees(c['balance'])}" for i, c in enumerate(customers, 1)]
    return "\n".join(lines)


@tool
def get_history(customer_name: str, limit: int = 5) -> str:
    """Get the latest credits (udhaar) and payments of one customer, newest first."""
    customer = db.find_customer(clean_customer_name(customer_name))
    if customer is None:
        return _not_found_message(customer_name)
    history = db.get_history(customer["id"], limit)
    if not history:
        return f"{customer['name']} has no entries yet."
    lines = []
    for txn in history:
        kind = "udhaar" if txn["type"] == "credit" else "payment"
        items = f" ({txn['items']})" if txn["items"] else ""
        lines.append(f"{format_date(txn['created_at'])}: {kind} {format_rupees(txn['amount'])}{items}")
    return "\n".join(lines)


@tool
def get_overdue() -> str:
    """Get customers who owe money and have not paid for a long time."""
    customers = db.get_overdue_customers(OVERDUE_DAYS)
    if not customers:
        return f"Nobody is overdue (limit is {OVERDUE_DAYS} days)."
    lines = []
    for c in customers:
        quiet_days = days_since(c["last_payment"] or c["first_credit"])
        lines.append(f"{c['name']}: {format_rupees(c['balance'])}, no payment for {quiet_days} days")
    return "\n".join(lines)


# The list handed to the AI model and to the tools node of the graph
TOOLS = [get_balance, get_top_dues, get_history, get_overdue]
