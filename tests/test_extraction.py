# test_extraction.py
# Tests for the rules about amounts when notes are read: ONE total for several
# items stays ONE entry (never split, price list not used), separate amounts
# stay separate, and with no amount the price list is used or a question is asked.
# The AI model is replaced by a fake, so these tests are instant and free.

from app import nodes
from app.nodes import extract_entries, format_items, review_entries, save_entries
from app.schemas import ExtractedEntries, ExtractedEntry, ItemLine


def fake_model(monkeypatch, entries: list[ExtractedEntry]) -> None:
    """Makes the extraction step 'read' the given entries instead of calling Gemini."""
    monkeypatch.setattr(nodes, "ask_structured", lambda schema, system, prompt: ExtractedEntries(entries=entries))


def credit(name: str, items: list[tuple[str, float, str]], amount: int | None) -> ExtractedEntry:
    """A credit entry the way the model would return it."""
    return ExtractedEntry(
        customer_name=name,
        type="credit",
        amount=amount,
        items=[ItemLine(name=n, quantity=q, unit=u) for n, q, u in items],
    )


def test_one_total_for_many_items_is_one_entry_and_not_priced(monkeypatch) -> None:
    # "2 kilo dal aur 15 kilo chawal, total bill 1500" (the price list would say 1180)
    fake_model(monkeypatch, [credit("Sharma", [("dal", 2, "kg"), ("chawal", 15, "kg")], 1500)])
    entries = extract_entries({"user_message": "voice note", "shop_id": 7})["entries"]
    assert len(entries) == 1
    assert entries[0]["amount"] == 1500
    assert entries[0]["amount_from_price_list"] is False
    assert format_items(entries[0]["items"]) == "dal 2 kg, chawal 15 kg"
    assert review_entries(entries) is None  # nothing left to ask


def test_separate_amounts_stay_separate_entries(monkeypatch) -> None:
    fake_model(monkeypatch, [credit("Verma", [("cheeni", 1, "kg")], 50), credit("Verma", [("chawal", 2, "kg")], 120)])
    entries = extract_entries({"user_message": "voice note", "shop_id": 7})["entries"]
    assert [(e["customer_name"], e["amount"]) for e in entries] == [("Verma", 50), ("Verma", 120)]


def test_no_amount_uses_the_price_list(monkeypatch) -> None:
    fake_model(monkeypatch, [credit("Joshi", [("dal", 2, "kg"), ("cheeni", 1, "kg")], None)])
    entry = extract_entries({"user_message": "voice note", "shop_id": 7})["entries"][0]
    assert entry["amount"] == 325 and entry["amount_from_price_list"] is True  # 2 x 140 + 1 x 45


def test_no_amount_and_unknown_item_asks_a_question(monkeypatch) -> None:
    fake_model(monkeypatch, [credit("Rao", [("shahad", 1, "kg"), ("dal", 2, "kg")], None)])
    entries = extract_entries({"user_message": "voice note", "shop_id": 7})["entries"]
    assert entries[0]["amount"] is None
    question = review_entries(entries)
    assert question and "Rao" in question  # never guess money


def test_the_total_is_saved_as_one_credit_with_both_items(monkeypatch) -> None:
    saved: list[tuple] = []
    fake_model(monkeypatch, [credit("Sharma", [("dal", 2, "kg"), ("chawal", 15, "kg")], 1500)])
    entries = extract_entries({"user_message": "voice note", "shop_id": 7})["entries"]

    class FakeDb:
        """A pretend database that only remembers what was saved."""

        def find_customer(self, shop_id: int, name: str) -> dict:
            return {"id": 1, "name": "Sharma", "phone": None}

        def add_transaction(self, shop_id: int, customer_id: int, kind: str, amount: int, items: str) -> int:
            saved.append((customer_id, kind, amount, items))
            return 1

        def get_customer_summary(self, shop_id: int, name: str) -> dict:
            return {"balance": 1500}

    monkeypatch.setattr(nodes, "db", FakeDb())
    reply = save_entries({"entries": entries, "language": "en", "shop_id": 7})["reply"]
    assert saved == [(1, "credit", 1500, "dal 2 kg, chawal 15 kg")]  # ONE transaction, both items
    assert "Rs. 1,500" in reply
