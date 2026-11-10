# test_i18n_stats.py
# Tests for the translations (every sentence exists in all 3 languages) and
# for the numbers behind the charts (daily series and customer overview).

import re
from datetime import date, datetime, timedelta

import pytest

from app.formatting import IST
from app.i18n import LANGUAGES, TEXTS, clean_language, t
from app.nodes import review_entries
from app.stats import build_daily_series, summarize_customer


def placeholders(text: str) -> set[str]:
    """The {names} that a sentence expects to be filled in."""
    return set(re.findall(r"{(\w+)}", text))


# ---------- translations ----------
def test_every_sentence_exists_in_every_language() -> None:
    for key, versions in TEXTS.items():
        assert set(versions) == set(LANGUAGES), f"{key} is missing a language"
        assert all(text.strip() for text in versions.values()), f"{key} has an empty text"


def test_placeholders_match_in_every_language() -> None:
    for key, versions in TEXTS.items():
        expected = placeholders(versions["en"])
        for language, text in versions.items():
            assert placeholders(text) == expected, f"{key} ({language}) has different placeholders"


def test_hindi_and_marathi_use_devanagari() -> None:
    for key in ("saved_header", "no_reminders", "unclear"):
        for language in ("hi", "mr"):
            assert re.search(r"[\u0900-\u097F]", t(key, language)), f"{key} ({language}) is not Devanagari"


def test_unknown_language_falls_back_to_english() -> None:
    assert clean_language("fr") == "en"
    assert clean_language(None) == "en"
    assert t("saved_header", "fr") == "Saved:"


def test_english_no_reminders_text_is_exact() -> None:
    assert t("no_reminders", "en") == "No pending reminders today"


@pytest.mark.parametrize("language", LANGUAGES)
def test_questions_follow_the_language(language: str) -> None:
    entries = [{"customer_name": "Gupta", "type": "payment", "amount": None, "items": []}]
    assert review_entries(entries, language) == t("ask_amount_payment", language, name="Gupta")


# ---------- daily series for the dashboard ----------
def test_daily_series_fills_gaps_and_runs_the_total() -> None:
    today = date(2026, 11, 11)
    rows = [
        {"day": date(2026, 11, 1), "credit": 1000, "payment": 0},   # before the window: opening balance
        {"day": date(2026, 11, 9), "credit": 500, "payment": 200},
        {"day": date(2026, 11, 11), "credit": 300, "payment": 0},
    ]
    series = build_daily_series(rows, days=7, today=today)
    assert [point["date"] for point in series][0] == "2026-11-05"
    assert series[-1]["date"] == "2026-11-11"
    assert len(series) == 7
    by_date = {point["date"]: point for point in series}
    assert by_date["2026-11-05"]["outstanding"] == 1000          # nothing new, opening balance
    assert by_date["2026-11-09"]["credit"] == 500 and by_date["2026-11-09"]["payment"] == 200
    assert by_date["2026-11-09"]["outstanding"] == 1300
    assert by_date["2026-11-10"]["credit"] == 0                    # gap day is filled with zeros
    assert by_date["2026-11-11"]["outstanding"] == 1600


def test_daily_series_without_any_data() -> None:
    series = build_daily_series([], days=7, today=date(2026, 11, 11))
    assert len(series) == 7 and all(p["credit"] == p["payment"] == p["outstanding"] == 0 for p in series)


# ---------- one customer's overview ----------
def txn(kind: str, amount: int, when: datetime, items: str = "") -> dict:
    return {"type": kind, "amount": amount, "items": items, "created_at": when}


def test_customer_overview_totals_daily_and_running_balance() -> None:
    day1 = datetime(2026, 11, 9, 10, 0, tzinfo=IST)
    day2 = day1 + timedelta(days=2)
    overview = summarize_customer(
        [
            txn("payment", 200, day2 + timedelta(hours=1)),
            txn("credit", 1000, day1, "dal 2 kg"),
            txn("credit", 500, day1 + timedelta(hours=2)),
        ]
    )
    assert overview["totals"] == {
        "total_credit": 1500, "total_payment": 200, "balance": 1300,
        "entries": 3, "first_entry": "2026-11-09", "last_entry": "2026-11-11",
    }
    assert overview["daily"] == [
        {"date": "2026-11-09", "credit": 1500, "payment": 0, "balance": 1500},
        {"date": "2026-11-11", "credit": 0, "payment": 200, "balance": 1300},
    ]
    # Newest first, each with the balance right after it
    assert [row["balance_after"] for row in overview["ledger"]] == [1300, 1500, 1000]


def test_customer_overview_of_a_new_customer() -> None:
    overview = summarize_customer([])
    assert overview["totals"]["entries"] == 0 and overview["daily"] == [] and overview["ledger"] == []
