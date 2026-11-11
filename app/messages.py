# messages.py
# Job of this file: build EVERY WhatsApp message in one place, so they all
# look the same and are easy to read on a phone.
#   bill_message      the customer's bill (sent by the shopkeeper)
#   order_message     a customer's order (sent to the shopkeeper)
#   reminder_message  a payment reminder (sent to a customer)
# WhatsApp shows *text between asterisks* in bold and keeps line breaks.
# Plain Python: no database, no AI, no web code. The website gets ready-made
# text from the backend and only has to open the wa.me link.

from datetime import date

from app.formatting import format_rupees

# A bill with more than this many days of purchases is cut short, so the
# wa.me link never becomes too long
MAX_DAYS_IN_MESSAGE = 15
# ... and then only this many of the latest days are listed
DAYS_SHOWN_WHEN_CUT = 10

# Month names are written here (not taken from the computer's language), so a
# message looks the same on every server
MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")

# The fixed words of a bill message, in the three languages of the app.
# {count} is filled in by the code.
LABELS: dict[str, dict[str, str]] = {
    "en": {
        "bill_no": "Bill No",
        "customer": "Customer",
        "period": "Period",
        "to": "to",
        "purchases": "Purchases",
        "payments": "Payments",
        "previous": "Previous balance",
        "total_purchases": "Total purchases",
        "total_paid": "Total paid",
        "balance_due": "Balance due",
        "view_bill": "View full bill",
        "thanks": "Thank you for shopping with us.",
        "more_days": "and {count} more days, see full bill",
        "more_payments": "and {count} more payments, see full bill",
        "last_payment": "Last payment",
        "no_payment": "No payment yet",
    },
    "hi": {
        "bill_no": "बिल नंबर",
        "customer": "ग्राहक",
        "period": "अवधि",
        "to": "से",
        "purchases": "खरीदारी",
        "payments": "भुगतान",
        "previous": "पिछला बाकी",
        "total_purchases": "कुल खरीदारी",
        "total_paid": "कुल भुगतान",
        "balance_due": "बाकी रकम",
        "view_bill": "पूरा बिल देखें",
        "thanks": "हमारी दुकान से खरीदारी के लिए धन्यवाद।",
        "more_days": "और {count} दिन, पूरा बिल देखें",
        "more_payments": "और {count} भुगतान, पूरा बिल देखें",
        "last_payment": "आखिरी भुगतान",
        "no_payment": "अभी तक कोई भुगतान नहीं",
    },
    "mr": {
        "bill_no": "बिल क्रमांक",
        "customer": "ग्राहक",
        "period": "कालावधी",
        "to": "ते",
        "purchases": "खरेदी",
        "payments": "भरणा",
        "previous": "मागील बाकी",
        "total_purchases": "एकूण खरेदी",
        "total_paid": "एकूण भरलेले",
        "balance_due": "बाकी रक्कम",
        "view_bill": "संपूर्ण बिल पहा",
        "thanks": "आमच्या दुकानातून खरेदी केल्याबद्दल धन्यवाद.",
        "more_days": "आणि आणखी {count} दिवस, संपूर्ण बिल पहा",
        "more_payments": "आणि आणखी {count} भरणा, संपूर्ण बिल पहा",
        "last_payment": "शेवटचा भरणा",
        "no_payment": "अजून भरणा नाही",
    },
}


def _labels(language: str) -> dict[str, str]:
    """The labels for a language (English if the language is not known)."""
    return LABELS.get(language, LABELS["en"])


def bold(text: str) -> str:
    """Makes text bold in WhatsApp: *text*."""
    return f"*{text}*"


def short_date(day: date | str) -> str:
    """A day like '11 Nov'. Accepts a date or an ISO text like '2026-11-11'."""
    value = date.fromisoformat(day) if isinstance(day, str) else day
    return f"{value.day} {MONTHS[value.month - 1]}"


def long_date(day: date | str) -> str:
    """A day with the year, like '11 Nov 2026'."""
    value = date.fromisoformat(day) if isinstance(day, str) else day
    return f"{value.day} {MONTHS[value.month - 1]} {value.year}"


def _cut(rows: list[dict]) -> tuple[list[dict], int]:
    """
    Returns (rows to list, how many were left out). Up to 15 rows are all
    listed. More than 15 means only the latest 10 are listed.
    """
    if len(rows) <= MAX_DAYS_IN_MESSAGE:
        return rows, 0
    return rows[-DAYS_SHOWN_WHEN_CUT:], len(rows) - DAYS_SHOWN_WHEN_CUT


# ======================================================================
# The bill
# ======================================================================
def bill_message(bill: dict, link: str | None, language: str = "en") -> str:
    """
    The WhatsApp text of a bill (the dict made by billing.build_bill):

        *Sharma Kirana Store*
        Bill No: HK-12-20261111
        Customer: Rahul Tiwari
        Period: 1 Nov 2026 to 11 Nov 2026

        *Purchases*
        11 Nov: Toor dal 2 kg, Basmati rice 1 kg = Rs. 365

        *Payments*
        12 Nov: Rs. 200

        Previous balance: Rs. 0
        Total purchases: Rs. 365
        Total paid: Rs. 200
        *Balance due: Rs. 165*

        View full bill: <link>
        Thank you for shopping with us.

    A section with no rows is left out. A very long bill lists only the latest
    10 days and says how many more there are. `link` is the public bill link
    (None leaves that line out).
    """
    words = _labels(language)
    summary = bill["summary"]
    lines = [
        bold(bill["shop"]["name"]),
        f"{words['bill_no']}: {bill['bill_number']}",
        f"{words['customer']}: {bill['customer']['name']}",
        f"{words['period']}: {long_date(bill['range']['start'])} {words['to']} {long_date(bill['range']['end'])}",
    ]

    shown_days, hidden_days = _cut(bill["purchases"])
    if shown_days:
        lines += ["", bold(words["purchases"])]
        for row in shown_days:
            items = f"{row['items']} = " if row["items"] else ""
            lines.append(f"{short_date(row['date'])}: {items}{format_rupees(row['total'])}")
        if hidden_days:
            lines.append(words["more_days"].format(count=hidden_days))

    shown_payments, hidden_payments = _cut(bill["payments"])
    if shown_payments:
        lines += ["", bold(words["payments"])]
        for payment in shown_payments:
            lines.append(f"{short_date(payment['date'])}: {format_rupees(payment['amount'])}")
        if hidden_payments:
            lines.append(words["more_payments"].format(count=hidden_payments))

    lines += [
        "",
        f"{words['previous']}: {format_rupees(summary['previous_balance'])}",
        f"{words['total_purchases']}: {format_rupees(summary['total_purchases'])}",
        f"{words['total_paid']}: {format_rupees(summary['total_paid'])}",
        bold(f"{words['balance_due']}: {format_rupees(summary['balance_due'])}"),
        "",
    ]
    if link:
        lines.append(f"{words['view_bill']}: {link}")
    lines.append(words["thanks"])
    return "\n".join(lines)


# ======================================================================
# A customer's order
# ======================================================================
def order_message(
    shop_name: str,
    order_id: int,
    name: str,
    phone: str,
    lines: list[dict],
    total: int,
    address: str,
    landmark: str | None,
    note: str | None,
) -> str:
    """
    The text a customer sends to the shop on WhatsApp:

        *Sharma Kirana Store*
        *Order #23*

        1. Toor dal (1 kg) x 2 = Rs. 280
        2. Basmati rice (1 kg) x 1 = Rs. 85

        *Total: Rs. 365*

        Name: Rahul Tiwari
        Phone: 9876543210
        Address: 12, Shanti Nagar, Andheri East
        Landmark: Near the temple
        Note: Please deliver after 6 PM

    `phone` may be stored (91XXXXXXXXXX) or plain; it is shown as 10 digits.
    The landmark and note lines are left out when empty.
    """
    ten_digits = phone[2:] if len(phone) == 12 and phone.startswith("91") else phone
    rows = [
        f"{number}. {line['product_name']} ({line['unit']}) x {line['quantity']} = {format_rupees(line['line_total'])}"
        for number, line in enumerate(lines, start=1)
    ]
    parts = [
        bold(shop_name),
        bold(f"Order #{order_id}"),
        "",
        *rows,
        "",
        bold(f"Total: {format_rupees(total)}"),
        "",
        f"Name: {name}",
        f"Phone: {ten_digits}",
        f"Address: {address}",
    ]
    if landmark:
        parts.append(f"Landmark: {landmark}")
    if note:
        parts.append(f"Note: {note}")
    return "\n".join(parts)


# ======================================================================
# A payment reminder
# ======================================================================
def reminder_message(shop_name: str, body: str, amount: int, last_payment: date | None, language: str = "en") -> str:
    """
    A short structured reminder:

        *Sharma Kirana Store*
        Namaste Rahul ji, a gentle reminder that a payment is pending. Thank you!

        *Balance due: Rs. 1,240*
        Last payment: 12 Oct 2026

    `body` is the polite sentence (written by the AI, or the fixed fallback).
    The amount is added here in bold, so it is always exact.
    """
    words = _labels(language)
    last = long_date(last_payment) if last_payment else words["no_payment"]
    return "\n".join(
        [
            bold(shop_name),
            body.strip(),
            "",
            bold(f"{words['balance_due']}: {format_rupees(amount)}"),
            f"{words['last_payment']}: {last}",
        ]
    )
