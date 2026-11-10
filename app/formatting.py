# formatting.py
# Job of this file: small helpers that turn numbers and dates into
# text the shopkeeper can read. No AI and no database here.

from datetime import datetime
from zoneinfo import ZoneInfo

# All shop times are shown in Indian Standard Time
IST = ZoneInfo("Asia/Kolkata")


def now_ist() -> datetime:
    """Returns the current date and time in India."""
    return datetime.now(IST)


def format_rupees(amount: int | float) -> str:
    """
    Writes money the Indian way: 124500 becomes 'Rs. 1,24,500'.
    Indian grouping puts the last 3 digits together, then groups of 2.
    """
    sign = "-" if amount < 0 else ""
    digits = str(int(round(abs(amount))))
    if len(digits) > 3:
        head, tail = digits[:-3], digits[-3:]
        # Split the front part into groups of 2 from the right
        groups = []
        while len(head) > 2:
            groups.insert(0, head[-2:])
            head = head[:-2]
        if head:
            groups.insert(0, head)
        digits = ",".join(groups + [tail])
    return f"{sign}Rs. {digits}"


def format_date(value: datetime | None) -> str:
    """Writes a date like '05 Nov 2026', or 'kabhi nahi' if there is none."""
    if value is None:
        return "kabhi nahi"
    return value.astimezone(IST).strftime("%d %b %Y")


def days_since(value: datetime | None) -> int | None:
    """How many whole days ago a date was. None if there is no date."""
    if value is None:
        return None
    return (now_ist() - value.astimezone(IST)).days
