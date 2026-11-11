# shops.py
# Job of this file: the rules about shop ACCOUNTS. No web code and no database here.
#   1. The Shop ID (slug): which letters it may have, which words are kept for the app.
#   2. Checking the sign up form and the settings form.
#   3. Passwords and one-time recovery codes: made, hashed with argon2 and checked.
# The database calls are in database.py and the web routes in owner_api.py.

import re
import secrets

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

from app.whatsapp import normalize_phone

# ======================================================================
# The Shop ID
# ======================================================================
# The shop that received the data of the one-shop days (see migrate_multishop.py)
FIRST_SHOP_SLUG = "sharma-kirana"

SLUG_MIN = 3
SLUG_MAX = 30
# Lowercase letters, digits and single hyphens inside; it starts and ends with a letter or digit
SLUG_PATTERN = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")

# Words the app itself uses in its links, so no shop may take them
RESERVED_SLUGS = frozenset(
    {
        "admin", "owner", "api", "s", "bill", "credits", "images", "static", "login", "logout", "signup",
        "shop", "shops", "www", "app", "health", "support", "help", "about", "settings", "share",
        "hisaabkitaab", "hisaab-kitaab", "null", "undefined", "test", "new", "forgot", "recover",
    }
)


def clean_slug(text: str | None) -> str:
    """The Shop ID as typed, trimmed and in lowercase (so Sharma-Kirana and sharma-kirana are one)."""
    return (text or "").strip().lower()


def slug_problem(slug: str) -> str | None:
    """
    Why a Shop ID cannot be used, as a short code, or None when it is fine:
    "too_short", "too_long", "invalid" (letters other than a to z, 0 to 9 and hyphens) or "reserved".
    Whether somebody already has it is a database question and is not answered here.
    """
    if len(slug) < SLUG_MIN:
        return "too_short"
    if len(slug) > SLUG_MAX:
        return "too_long"
    if not SLUG_PATTERN.fullmatch(slug):
        return "invalid"
    if slug in RESERVED_SLUGS:
        return "reserved"
    return None


# ======================================================================
# Checking forms
# ======================================================================
PASSWORD_MIN = 8
PASSWORD_MAX = 128


class ShopInvalid(ValueError):
    """Something in the form is not acceptable. `field` says which box, `code` is a short reason."""

    def __init__(self, field_name: str, code: str, message: str) -> None:
        """Remembers the form field, a short code for the website and an English message."""
        super().__init__(message)
        self.field = field_name
        self.code = code
        self.message = message


def _one_line(value: str | None, max_length: int) -> str:
    """Joins all whitespace into single spaces and cuts the text to max_length."""
    return " ".join((value or "").split())[:max_length]


def check_password(password: str | None) -> str:
    """Returns the password if it is long enough, else raises ShopInvalid."""
    if password is None or len(password) < PASSWORD_MIN:
        raise ShopInvalid("password", "password_short", f"The password needs at least {PASSWORD_MIN} characters.")
    if len(password) > PASSWORD_MAX:
        raise ShopInvalid("password", "password_long", f"The password can have at most {PASSWORD_MAX} characters.")
    return password


def clean_whatsapp(number: str | None) -> str:
    """The WhatsApp number as 91 and 10 digits, or ShopInvalid."""
    stored = normalize_phone(number or "")
    if stored is None:
        raise ShopInvalid(
            "whatsapp_number", "whatsapp_invalid", "Enter a 10 digit mobile number starting with 6, 7, 8 or 9."
        )
    return stored


PHONE_TEXT = re.compile(r"[0-9+()\- ]{6,20}")


def _optional_phone(number: str | None) -> str | None:
    """
    The phone number printed on the shop's bills, kept as typed (a landline with an area code
    is fine too). Empty is allowed. Only digits, spaces, + ( ) and - are accepted.
    """
    text = _one_line(number, 30)
    if not text:
        return None
    if not PHONE_TEXT.fullmatch(text):
        raise ShopInvalid("phone", "phone_invalid", "Enter a phone number with 6 to 20 digits, or leave it empty.")
    return text


def check_profile(values: dict) -> dict:
    """
    Cleans the shop details that sign up and the Settings page share. Only the keys that are
    present are checked and returned, so a settings edit can change just one box.
    Raises ShopInvalid for the first wrong box.
    """
    clean: dict = {}
    if "name" in values:
        clean["name"] = _one_line(values["name"], 60)
        if len(clean["name"]) < 2:
            raise ShopInvalid("name", "name_short", "Please enter the shop name.")
    if "owner_name" in values:
        clean["owner_name"] = _one_line(values["owner_name"], 60)
        if len(clean["owner_name"]) < 2:
            raise ShopInvalid("owner_name", "owner_short", "Please enter the owner's name.")
    if "whatsapp_number" in values:
        clean["whatsapp_number"] = clean_whatsapp(values["whatsapp_number"])
    if "address" in values:
        clean["address"] = _one_line(values["address"], 200) or None
    if "phone" in values:
        clean["phone"] = _optional_phone(values["phone"])
    if "free_delivery_above" in values:
        amount = values["free_delivery_above"]
        if not isinstance(amount, int) or isinstance(amount, bool) or amount < 0 or amount > 100000:
            raise ShopInvalid(
                "free_delivery_above", "amount_invalid", "Enter an amount from 0 to 100000 (0 switches the offer off)."
            )
        clean["free_delivery_above"] = amount
    if "overdue_days" in values:
        days = values["overdue_days"]
        if not isinstance(days, int) or isinstance(days, bool) or days < 1 or days > 365:
            raise ShopInvalid("overdue_days", "days_invalid", "Enter a number of days from 1 to 365.")
        clean["overdue_days"] = days
    return clean


# ======================================================================
# Passwords and recovery codes
# ======================================================================
# argon2id with the minimum settings that OWASP recommends: strong, and fast enough for a free host
_hasher = PasswordHasher(time_cost=2, memory_cost=19456, parallelism=1)


def hash_secret(text: str) -> str:
    """Turns a password or a recovery code into an argon2 hash (it includes its own random salt)."""
    return _hasher.hash(text)


def secret_matches(text: str, stored_hash: str) -> bool:
    """True if the text is the password (or code) that made this hash. Never raises."""
    try:
        return _hasher.verify(stored_hash, text)
    except (VerificationError, InvalidHashError):
        return False


# A hash of nothing in particular. Checking a login for a shop that does not exist still spends
# the same time as a real check, so the answer time does not reveal which Shop IDs exist.
_DUMMY_HASH = hash_secret("not-a-real-password")


def spend_check_time() -> None:
    """Does one password check on purpose (for an unknown Shop ID)."""
    secret_matches("wrong", _DUMMY_HASH)


# No 0, 1, I, L or O: they look like each other when a code is written on paper
CODE_ALPHABET = "23456789ABCDEFGHJKMNPQRSTUVWXYZ"
CODE_GROUP = 5
RECOVERY_CODE_COUNT = 8


def new_recovery_codes(count: int = RECOVERY_CODE_COUNT) -> list[str]:
    """`count` random one-time codes written like K7M2P-9QXWA (about 49 bits each)."""
    codes = []
    for _ in range(count):
        letters = "".join(secrets.choice(CODE_ALPHABET) for _ in range(CODE_GROUP * 2))
        codes.append(f"{letters[:CODE_GROUP]}-{letters[CODE_GROUP:]}")
    return codes


def clean_code(text: str | None) -> str:
    """A typed recovery code in its stored form: capitals, no spaces, no hyphens."""
    return re.sub(r"[\s-]", "", (text or "")).upper()


def hash_recovery_code(code: str) -> str:
    """The hash that is stored for a recovery code (the code is cleaned first)."""
    return hash_secret(clean_code(code))
