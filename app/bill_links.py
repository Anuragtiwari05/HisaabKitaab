# bill_links.py
# Job of this file: the public "View full bill" link that is sent on WhatsApp.
# The link holds a signed token that says exactly ONE thing: "this shop, this customer,
# these dates". It is read only (it can show that single bill and nothing else),
# it cannot be guessed or edited (it is signed with SESSION_SECRET, so a changed
# letter makes it invalid) and it stops working after 30 days.
# The token uses its own "salt", so a login cookie can never be used as a bill
# token, and a bill token can never be used as a login cookie.
# No database here.

from datetime import date

from itsdangerous import BadSignature, URLSafeTimedSerializer

from app.config import SESSION_SECRET

# How long a link works
LINK_DAYS = 30
LINK_SECONDS = LINK_DAYS * 24 * 60 * 60

_serializer = URLSafeTimedSerializer(SESSION_SECRET or "", salt="hisaabkitaab-public-bill")


def make_bill_token(shop_id: int, customer_id: int, start: date | None, end: date, bill_date: date) -> str:
    """
    Signs "shop, customer, first day, last day, bill date" into a short URL-safe text.
    `start` None means "from the very first entry".
    """
    return _serializer.dumps(
        {
            "sh": int(shop_id), "c": int(customer_id), "s": start.isoformat() if start else None,
            "e": end.isoformat(), "d": bill_date.isoformat(),
        }
    )


def read_bill_token(token: str | None) -> dict | None:
    """
    Checks a token. Returns {"shop_id", "customer_id", "start", "end", "bill_date"} or None
    when the token is missing, was changed, was signed with another secret, is
    older than 30 days, or does not hold what we expect.
    """
    if not token:
        return None
    try:
        data = _serializer.loads(token, max_age=LINK_SECONDS)
        return {
            # Links made before the multi shop change have no shop; they belong to the first shop (shop_id None)
            "shop_id": int(data["sh"]) if data.get("sh") is not None else None,
            "customer_id": int(data["c"]),
            "start": date.fromisoformat(data["s"]) if data["s"] else None,
            "end": date.fromisoformat(data["e"]),
            "bill_date": date.fromisoformat(data["d"]),
        }
    except (BadSignature, KeyError, TypeError, ValueError):
        # BadSignature also covers an expired token (SignatureExpired is a BadSignature)
        return None


def bill_link(base_url: str, token: str) -> str:
    """The full public address of a bill, for example https://shop.example.com/bill/?t=TOKEN."""
    return f"{base_url.rstrip('/')}/bill/?t={token}"
