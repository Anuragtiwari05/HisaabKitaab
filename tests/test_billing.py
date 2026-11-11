# test_billing.py
# Tests for the bill: one row per day (Indian dates), the balance before the
# range, the totals, and the /bill endpoint (with the database replaced by fakes).

from datetime import date, datetime, timezone

from app import api
from app.billing import bill_number, build_bill, group_purchases_by_day, list_payments
from app.formatting import IST

SHOP = {"name": "Sharma Kirana Store", "address": None, "phone": None}
CUSTOMER = {"id": 12, "name": "Sharma", "phone": "919876543210", "address": None}


def txn(kind: str, amount: int, when: datetime, items: str = "") -> dict:
    """A transaction the way the database returns it."""
    return {"type": kind, "amount": amount, "items": items, "created_at": when}


def ist(day: int, hour: int = 12, month: int = 11) -> datetime:
    """A moment on a day of Nov 2026 in Indian time."""
    return datetime(2026, month, day, hour, 0, tzinfo=IST)


# ---------- grouping by day ----------
def test_credits_of_the_same_day_become_one_row() -> None:
    rows = group_purchases_by_day(
        [
            txn("credit", 500, ist(9, 10), "atta 5 kg"),
            txn("credit", 700, ist(9, 18), "dal 2 kg, oil 1 litre"),
            txn("credit", 300, ist(11, 9), "sugar 2 kg"),
        ]
    )
    assert rows == [
        {"date": "2026-11-09", "items": "atta 5 kg, dal 2 kg, oil 1 litre", "total": 1200},
        {"date": "2026-11-11", "items": "sugar 2 kg", "total": 300},
    ]


def test_payments_are_not_purchases() -> None:
    rows = group_purchases_by_day([txn("payment", 400, ist(9)), txn("credit", 100, ist(9), "tea")])
    assert rows == [{"date": "2026-11-09", "items": "tea", "total": 100}]


def test_a_credit_without_items_still_counts() -> None:
    rows = group_purchases_by_day([txn("credit", 350, ist(9)), txn("credit", 150, ist(9), "soap")])
    assert rows == [{"date": "2026-11-09", "items": "soap", "total": 500}]


def test_days_follow_indian_time_not_utc() -> None:
    # 23:30 UTC on 10 Nov is 05:00 on 11 Nov in India, and 19:00 UTC on 11 Nov is 00:30 on 12 Nov
    early = datetime(2026, 11, 10, 23, 30, tzinfo=timezone.utc)
    late = datetime(2026, 11, 11, 19, 0, tzinfo=timezone.utc)
    rows = group_purchases_by_day([txn("credit", 100, early), txn("credit", 200, late)])
    assert [row["date"] for row in rows] == ["2026-11-11", "2026-11-12"]


def test_payments_list() -> None:
    payments = list_payments([txn("credit", 900, ist(8)), txn("payment", 400, ist(10)), txn("payment", 100, ist(9))])
    assert payments == [{"date": "2026-11-09", "amount": 100}, {"date": "2026-11-10", "amount": 400}]


# ---------- totals and the previous balance ----------
def test_summary_includes_the_previous_balance() -> None:
    bill = build_bill(
        SHOP,
        CUSTOMER,
        [txn("credit", 1200, ist(9), "dal"), txn("credit", 300, ist(10), "oil"), txn("payment", 400, ist(10))],
        previous_balance=500,
        start=date(2026, 11, 9),
        end=date(2026, 11, 30),
        today=date(2026, 11, 11),
    )
    assert bill["summary"] == {"previous_balance": 500, "total_purchases": 1500, "total_paid": 400, "balance_due": 1600}
    assert bill["range"] == {"start": "2026-11-09", "end": "2026-11-30", "all_time": False}


def test_all_time_bill_starts_at_the_first_entry_with_no_previous_balance() -> None:
    bill = build_bill(
        SHOP,
        CUSTOMER,
        [txn("credit", 1000, ist(3), "rice"), txn("payment", 250, ist(5))],
        previous_balance=0,
        start=None,
        end=None,
        today=date(2026, 11, 11),
    )
    assert bill["range"] == {"start": "2026-11-03", "end": "2026-11-11", "all_time": True}
    assert bill["summary"]["balance_due"] == 750


def test_overpaid_customer_has_a_negative_balance_due() -> None:
    bill = build_bill(SHOP, CUSTOMER, [txn("payment", 300, ist(9))], 0, None, None, date(2026, 11, 11))
    assert bill["summary"]["balance_due"] == -300


def test_bill_without_any_entries() -> None:
    bill = build_bill(SHOP, CUSTOMER, [], 800, date(2026, 12, 1), None, date(2026, 12, 5))
    assert bill["purchases"] == [] and bill["payments"] == []
    assert bill["summary"]["balance_due"] == 800


def test_bill_number_and_header() -> None:
    assert bill_number(12, date(2026, 11, 11)) == "HK-12-20261111"
    bill = build_bill(SHOP, CUSTOMER, [], 0, None, None, date(2026, 11, 11))
    assert bill["bill_number"] == "HK-12-20261111" and bill["bill_date"] == "2026-11-11"
    assert bill["shop"] == SHOP and bill["customer"] == CUSTOMER


# ---------- the endpoint (database replaced by fakes) ----------
class FakeDb:
    """Stands in for app.database so the endpoint can be tested without a database."""

    def __init__(self) -> None:
        self.asked_for: list = []

    def get_shop(self, shop_id: int) -> dict | None:
        return {"name": "Test Kirana", "address": "1 Test Road", "phone": "9000000001"} if shop_id == 7 else None

    def get_bill_data(self, shop_id: int, customer_id: int, start: date | None, end: date | None) -> dict | None:
        self.asked_for.append((shop_id, customer_id, start, end))
        if customer_id != 12:
            return None
        # The real function only reads a balance before `start` when a start date is given
        previous = 500 if start else 0
        return {
            "customer": CUSTOMER,
            "previous_balance": previous,
            "transactions": [txn("credit", 200, ist(9), "tea"), txn("payment", 50, ist(10))],
        }


def test_bill_endpoint_returns_the_bill(monkeypatch, admin_client) -> None:
    fake = FakeDb()
    monkeypatch.setattr(api, "db", fake)
    body = admin_client.get("/api/customers/12/bill?start=2026-11-09&end=2026-11-30").json()
    assert body["summary"] == {"previous_balance": 500, "total_purchases": 200, "total_paid": 50, "balance_due": 650}
    assert fake.asked_for == [(7, 12, date(2026, 11, 9), date(2026, 11, 30))]


def test_bill_endpoint_all_time_has_no_previous_balance(monkeypatch, admin_client) -> None:
    fake = FakeDb()
    monkeypatch.setattr(api, "db", fake)
    body = admin_client.get("/api/customers/12/bill").json()
    assert body["previous_balance"] == 0 and body["summary"]["balance_due"] == 150
    assert fake.asked_for == [(7, 12, None, None)]


def test_bill_endpoint_errors(monkeypatch, admin_client) -> None:
    monkeypatch.setattr(api, "db", FakeDb())
    client = admin_client
    assert client.get("/api/customers/99/bill").status_code == 404
    assert client.get("/api/customers/12/bill?start=2026-12-01&end=2026-11-01").status_code == 422
    assert client.get("/api/customers/12/bill?start=not-a-date").status_code == 422
