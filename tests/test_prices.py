# test_prices.py
# Tests for the price list: names, spelling mistakes, units and totals.

import pytest

from app.prices import PRICES, compute_item_cost, compute_total, lookup_item


def test_price_list_has_about_25_items() -> None:
    assert len(PRICES) == 25


@pytest.mark.parametrize(
    ("written", "expected"),
    [
        ("dal", "dal"),
        ("Toor Dal", "dal"),
        ("chawal", "rice"),
        ("CHINI", "sugar"),
        ("tel", "oil"),
        ("sabbun", "soap"),      # spelling mistake
        ("doodh", "milk"),
        ("aloo", "potato"),
        ("anda", "eggs"),
    ],
)
def test_lookup_handles_hinglish_and_spelling(written: str, expected: str) -> None:
    assert lookup_item(written) == expected


@pytest.mark.parametrize("written", ["shahad", "", "   ", "xyz", "car"])
def test_lookup_returns_none_for_unknown_items(written: str) -> None:
    assert lookup_item(written) is None


def test_cost_uses_quantity_and_default_unit() -> None:
    assert compute_item_cost("dal", 2, "kg") == 280
    assert compute_item_cost("dal", 2, None) == 280  # no unit means the usual unit


def test_cost_converts_units() -> None:
    assert compute_item_cost("dal", 500, "g") == 70
    assert compute_item_cost("oil", 500, "ml") == 80
    assert compute_item_cost("eggs", 2, "dozen") == 192
    assert compute_item_cost("maggi", 1, "packt") == 14  # unit spelling mistake


def test_cost_is_none_when_it_cannot_be_known() -> None:
    assert compute_item_cost("dal", None, "kg") is None      # no quantity
    assert compute_item_cost("dal", 0, "kg") is None
    assert compute_item_cost("eggs", 2, "kg") is None        # unit does not fit the item
    assert compute_item_cost("shahad", 2, "kg") is None      # unknown item
    assert compute_item_cost("dal", 2, "bori") is None       # unknown unit


def test_total_is_all_or_nothing() -> None:
    assert compute_total([("dal", 2, "kg"), ("oil", 1, "litre")]) == 440
    assert compute_total([("dal", 2, "kg"), ("shahad", 1, "kg")]) is None
    assert compute_total([]) is None
