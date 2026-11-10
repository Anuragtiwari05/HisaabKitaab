# test_whatsapp.py
# Tests for phone validation, wa.me links and the 9 AM to 8 PM sending window.

from datetime import datetime
from urllib.parse import parse_qs, urlparse

import pytest

from app.formatting import IST, format_rupees
from app.whatsapp import (
    build_wa_link,
    cloud_api_configured,
    is_sending_time,
    is_valid_stored_number,
    normalize_phone,
)


@pytest.mark.parametrize(
    ("typed", "stored"),
    [
        ("9876543210", "919876543210"),
        ("98765 43210", "919876543210"),
        ("98765-43210", "919876543210"),
        ("+91 98765 43210", "919876543210"),
        ("919876543210", "919876543210"),
        ("09876543210", "919876543210"),
        ("6000000001", "916000000001"),
    ],
)
def test_valid_numbers_are_stored_as_91_and_10_digits(typed: str, stored: str) -> None:
    assert normalize_phone(typed) == stored


@pytest.mark.parametrize(
    "typed",
    ["5876543210", "987654321", "98765432100", "abcdefghij", "", None, "1234567890", "+1 415 555 2671"],
)
def test_invalid_numbers_are_rejected(typed: str | None) -> None:
    assert normalize_phone(typed) is None


def test_stored_number_check() -> None:
    assert is_valid_stored_number("919876543210")
    assert not is_valid_stored_number("9876543210")
    assert not is_valid_stored_number("915876543210")
    assert not is_valid_stored_number(None)


def test_wa_link_encodes_the_message() -> None:
    link = build_wa_link("919876543210", "Namaste Sharma ji, Rs. 1,240 baaki hai & dhanyavaad!\nShukriya")
    parsed = urlparse(link)
    assert parsed.netloc == "wa.me"
    assert parsed.path == "/919876543210"
    # No raw spaces or newlines, and decoding gives back the exact message
    assert " " not in link and "\n" not in link
    assert parse_qs(parsed.query)["text"] == ["Namaste Sharma ji, Rs. 1,240 baaki hai & dhanyavaad!\nShukriya"]


@pytest.mark.parametrize(
    ("hour", "minute", "allowed"),
    [(8, 59, False), (9, 0, True), (14, 30, True), (19, 59, True), (20, 0, False), (23, 0, False), (3, 0, False)],
)
def test_sending_window_is_9am_to_8pm_ist(hour: int, minute: int, allowed: bool) -> None:
    assert is_sending_time(datetime(2026, 11, 11, hour, minute, tzinfo=IST)) is allowed


def test_cloud_api_is_off_without_settings() -> None:
    assert cloud_api_configured() is False


@pytest.mark.parametrize(
    ("amount", "text"),
    [(0, "Rs. 0"), (950, "Rs. 950"), (1240, "Rs. 1,240"), (124500, "Rs. 1,24,500"), (10000000, "Rs. 1,00,00,000")],
)
def test_rupees_use_indian_grouping(amount: int, text: str) -> None:
    assert format_rupees(amount) == text
