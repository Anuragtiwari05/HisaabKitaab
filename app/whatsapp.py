# whatsapp.py
# Job of this file: everything about WhatsApp numbers and sending.
#   1. Check and clean Indian phone numbers.
#   2. Build wa.me click-to-send links (the shopkeeper taps and sends).
#   3. Send a template message through the WhatsApp Cloud API.
# The Cloud API cannot send free text to a customer who has not messaged
# recently, so reminders go out as an approved TEMPLATE with parameters.

import logging
import re
from dataclasses import dataclass
from datetime import datetime
from urllib.parse import quote

import requests

from app.config import (
    WHATSAPP_PHONE_NUMBER_ID,
    WHATSAPP_TEMPLATE_LANG,
    WHATSAPP_TEMPLATE_NAME,
    WHATSAPP_TOKEN,
)
from app.formatting import now_ist

logger = logging.getLogger(__name__)

GRAPH_API_URL = "https://graph.facebook.com/v21.0"
REQUEST_TIMEOUT_SECONDS = 15

# Reminders may only go out between 9 AM and 8 PM Indian time
SEND_START_HOUR = 9
SEND_END_HOUR = 20

# A stored number looks like 91 followed by 10 digits starting with 6 to 9
_STORED_NUMBER = re.compile(r"^91[6-9]\d{9}$")


def normalize_phone(raw: str | None) -> str | None:
    """
    Turns what the shopkeeper typed into the stored format 91XXXXXXXXXX.
    Accepts spaces, dashes, a leading +91, 91 or 0.
    Returns None if it is not a valid Indian mobile number
    (10 digits, starting with 6, 7, 8 or 9).
    """
    if not raw:
        return None
    digits = re.sub(r"\D", "", raw)
    # Remove the country code or the trunk zero if present
    if len(digits) == 12 and digits.startswith("91"):
        digits = digits[2:]
    elif len(digits) == 11 and digits.startswith("0"):
        digits = digits[1:]
    if re.fullmatch(r"[6-9]\d{9}", digits):
        return "91" + digits
    return None


def is_valid_stored_number(phone: str | None) -> bool:
    """True if the number is already in the stored 91XXXXXXXXXX format."""
    return bool(phone and _STORED_NUMBER.match(phone))


def build_wa_link(phone: str, message: str) -> str:
    """Builds a wa.me link that opens WhatsApp with the message ready to send."""
    return f"https://wa.me/{phone}?text={quote(message, safe='')}"


def is_sending_time(now: datetime | None = None) -> bool:
    """True between 9 AM and 8 PM Indian time, when reminders may be sent."""
    current = now or now_ist()
    return SEND_START_HOUR <= current.hour < SEND_END_HOUR


def cloud_api_configured() -> bool:
    """True only if the token, phone number id and template name are all set."""
    return bool(WHATSAPP_TOKEN and WHATSAPP_PHONE_NUMBER_ID and WHATSAPP_TEMPLATE_NAME)


@dataclass
class SendOutcome:
    """Result of one send attempt: did it work, and a short explanation."""

    ok: bool
    detail: str


def send_template_message(phone: str, customer_name: str, amount_text: str, shop_name: str) -> SendOutcome:
    """
    Sends the approved reminder template through the WhatsApp Cloud API.
    The template body gets three parameters, in this order:
    customer name, amount, shop name.
    Never raises: network and API problems come back as ok=False.
    """
    if not is_valid_stored_number(phone):
        return SendOutcome(False, "Invalid phone number")

    payload = {
        "messaging_product": "whatsapp",
        "to": phone,
        "type": "template",
        "template": {
            "name": WHATSAPP_TEMPLATE_NAME,
            "language": {"code": WHATSAPP_TEMPLATE_LANG or "en"},
            "components": [
                {
                    "type": "body",
                    "parameters": [
                        {"type": "text", "text": customer_name},
                        {"type": "text", "text": amount_text},
                        {"type": "text", "text": shop_name},
                    ],
                }
            ],
        },
    }
    headers = {"Authorization": f"Bearer {WHATSAPP_TOKEN}"}
    url = f"{GRAPH_API_URL}/{WHATSAPP_PHONE_NUMBER_ID}/messages"

    try:
        response = requests.post(url, json=payload, headers=headers, timeout=REQUEST_TIMEOUT_SECONDS)
    except requests.RequestException as error:
        logger.warning("WhatsApp request failed: %s", type(error).__name__)
        return SendOutcome(False, "Could not reach WhatsApp")

    if response.ok:
        return SendOutcome(True, "Sent through WhatsApp Cloud API")

    # WhatsApp explains errors in the JSON body; show that if we can
    try:
        reason = response.json().get("error", {}).get("message", "Unknown error")
    except ValueError:
        reason = "Unknown error"
    logger.warning("WhatsApp API error %s: %s", response.status_code, reason)
    return SendOutcome(False, f"WhatsApp refused the message: {reason}")
