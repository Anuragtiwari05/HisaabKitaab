# test_shop.py
# Tests for the online shop: pricing an order on the server, rejecting bad
# orders, the WhatsApp message and link, "Add to khata", the login protection
# of the admin routes, and Hinglish product search.
# The database is replaced by a small in-memory fake, so nothing real is touched.

from datetime import datetime, timezone
from urllib.parse import parse_qs, unquote, urlparse

import pytest

from app import auth, orders, shop_api
from tests.conftest import TEST_SHOP, TEST_SHOP_ID
from app.prices import match_products, product_keywords, search_products
from app.whatsapp import build_wa_link


# ======================================================================
# A fake database for the shop
# ======================================================================
def make_products() -> dict[int, dict]:
    """A tiny catalogue: three products for sale and one out of stock."""
    return {
        1: {"id": 1, "category_id": 1, "name": "Toor dal", "price": 140, "unit": "1 kg", "is_available": True, "stock_quantity": None},
        2: {"id": 2, "category_id": 2, "name": "Basmati rice", "price": 85, "unit": "1 kg", "is_available": True, "stock_quantity": None},
        3: {"id": 3, "category_id": 3, "name": "Masala chips", "price": 10, "unit": "1 pack", "is_available": True, "stock_quantity": None},
        4: {"id": 4, "category_id": 1, "name": "Moong dal", "price": 120, "unit": "1 kg", "is_available": False, "stock_quantity": None},
    }


class FakeShopDb:
    """Stands in for app.database. Keeps orders, customers and khata entries in lists."""

    def __init__(self) -> None:
        self.shop_id = TEST_SHOP_ID
        self.products = make_products()
        self.orders: dict[int, dict] = {}
        self.customers: list[dict] = []
        self.transactions: list[dict] = []
        self.next_order_id = 23
        self.recent_orders_for_phone = 0
        self.fail_next_transaction = False

    # ----- the shop -----
    def get_shop_by_slug(self, slug: str) -> dict | None:
        return dict(TEST_SHOP) if slug == TEST_SHOP["slug"] else None

    # ----- products and orders -----
    def get_products_by_ids(self, shop_id: int, ids: list[int]) -> dict[int, dict]:
        assert shop_id == self.shop_id
        return {i: self.products[i] for i in ids if i in self.products}

    def count_recent_orders_by_phone(self, shop_id: int, phone: str, hours: int = 1) -> int:
        assert shop_id == self.shop_id
        return self.recent_orders_for_phone

    def create_order(self, shop_id, name, phone, address, landmark, note, total, lines) -> dict:
        assert shop_id == self.shop_id
        order_id = self.next_order_id
        self.next_order_id += 1
        self.orders[order_id] = {
            "id": order_id, "customer_name": name, "customer_phone": phone, "address": address,
            "landmark": landmark, "note": note, "total": total, "status": "new",
            "created_at": datetime.now(timezone.utc), "khata_added_at": None,
            "khata_transaction_id": None, "items": lines,
        }
        return {"id": order_id, "status": "new", "created_at": self.orders[order_id]["created_at"]}

    def get_order(self, shop_id: int, order_id: int) -> dict | None:
        assert shop_id == self.shop_id
        return self.orders.get(order_id)

    def claim_order_for_khata(self, shop_id: int, order_id: int) -> bool:
        assert shop_id == self.shop_id
        order = self.orders[order_id]
        if order["khata_added_at"] is not None or order["status"] == "cancelled":
            return False
        order["khata_added_at"] = datetime.now(timezone.utc)
        return True

    def finish_khata_claim(self, shop_id: int, order_id: int, transaction_id: int) -> None:
        self.orders[order_id]["khata_transaction_id"] = transaction_id

    def release_khata_claim(self, shop_id: int, order_id: int) -> None:
        self.orders[order_id]["khata_added_at"] = None

    # ----- khata (customers and transactions) -----
    def find_customer(self, shop_id: int, name: str) -> dict | None:
        return next((c for c in self.customers if c["name"].lower() == name.strip().lower()), None)

    def add_customer(self, shop_id: int, name: str, phone: str | None = None) -> dict:
        customer = {"id": len(self.customers) + 1, "name": name.strip(), "phone": phone, "address": None}
        self.customers.append(customer)
        return {"id": customer["id"], "name": customer["name"], "phone": customer["phone"]}

    def update_phone(self, shop_id: int, customer_id: int, phone: str) -> None:
        self.get_customer_by_id(shop_id, customer_id)["phone"] = phone

    def update_address(self, shop_id: int, customer_id: int, address: str) -> None:
        self.get_customer_by_id(shop_id, customer_id)["address"] = address

    def get_customer_by_id(self, shop_id: int, customer_id: int) -> dict | None:
        return next((c for c in self.customers if c["id"] == customer_id), None)

    def add_transaction(self, shop_id: int, customer_id: int, txn_type: str, amount: int, items: str = "") -> int:
        if self.fail_next_transaction:
            self.fail_next_transaction = False
            raise RuntimeError("database is down")
        self.transactions.append({"customer_id": customer_id, "type": txn_type, "amount": amount, "items": items})
        return len(self.transactions)


@pytest.fixture
def fake_db(monkeypatch: pytest.MonkeyPatch) -> FakeShopDb:
    """A fake database used by the order rules and by the shop routes."""
    fake = FakeShopDb()
    monkeypatch.setattr(orders, "db", fake)
    monkeypatch.setattr(shop_api, "db", fake)
    shop_api.order_ip_limiter.reset()
    return fake


# The order route of the test shop
ORDERS_URL = "/api/shops/test-kirana/orders"

# The checkout form from the example in the task
CUSTOMER = {
    "name": "Rahul Tiwari",
    "phone": "98765 43210",
    "address": "12, Shanti Nagar, Andheri East",
    "landmark": "Near the temple",
    "note": "Please deliver after 6 PM",
}
CART = [
    {"product_id": 1, "quantity": 2},
    {"product_id": 2, "quantity": 1},
    {"product_id": 3, "quantity": 3},
]


def order_body(**changes: object) -> dict:
    """The JSON the website sends to POST /api/shops/<shop id>/orders."""
    body = {"items": CART, **{k: v for k, v in CUSTOMER.items()}}
    body.update(changes)
    return body


# ======================================================================
# 1. The total is worked out on the server from database prices
# ======================================================================
def test_total_uses_database_prices(fake_db: FakeShopDb) -> None:
    result = orders.place_order(TEST_SHOP, CART, CUSTOMER)
    assert result["total"] == 2 * 140 + 85 + 3 * 10 == 395
    assert [line["line_total"] for line in result["items"]] == [280, 85, 30]
    assert fake_db.orders[result["order_id"]]["total"] == 395


def test_request_prices_are_ignored(fake_db: FakeShopDb, anonymous_client) -> None:
    # A browser that sends fake prices and a fake total gets the real total
    body = order_body(items=[{"product_id": 1, "quantity": 1, "price": 1}], total=1, price=1)
    response = anonymous_client.post(ORDERS_URL, json=body)
    assert response.status_code == 200
    assert response.json()["total"] == 140
    assert fake_db.orders[response.json()["order_id"]]["items"][0]["price"] == 140


def test_same_product_twice_is_merged(fake_db: FakeShopDb) -> None:
    lines, total = orders.price_cart([{"product_id": 1, "quantity": 2}, {"product_id": 1, "quantity": 3}], fake_db.products)
    assert len(lines) == 1 and lines[0]["quantity"] == 5 and total == 700


def test_old_orders_keep_their_price(fake_db: FakeShopDb) -> None:
    result = orders.place_order(TEST_SHOP, [{"product_id": 1, "quantity": 1}], CUSTOMER)
    fake_db.products[1]["price"] = 999  # the shopkeeper raises the price later
    assert fake_db.orders[result["order_id"]]["items"][0]["price"] == 140


# ======================================================================
# 2. Bad orders are rejected
# ======================================================================
def test_unavailable_product_is_rejected(fake_db: FakeShopDb, anonymous_client) -> None:
    response = anonymous_client.post(ORDERS_URL, json=order_body(items=[{"product_id": 4, "quantity": 1}]))
    assert response.status_code == 409
    assert response.json()["detail"] == "cart_changed"
    assert response.json()["changes"] == [
        {"product_id": 4, "name": "Moong dal", "reason": "unavailable", "old_price": None, "new_price": 120}
    ]
    assert fake_db.orders == {}  # nothing was saved


def test_unknown_product_is_rejected(fake_db: FakeShopDb, anonymous_client) -> None:
    response = anonymous_client.post(ORDERS_URL, json=order_body(items=[{"product_id": 999, "quantity": 1}]))
    assert response.status_code == 409 and response.json()["changes"][0]["reason"] == "removed"
    assert fake_db.orders == {}


def test_changed_price_is_reported_and_nothing_is_saved(fake_db: FakeShopDb, anonymous_client) -> None:
    items = [{"product_id": 1, "quantity": 1, "expected_price": 130}]  # the customer saw 130, it is 140 now
    response = anonymous_client.post(ORDERS_URL, json=order_body(items=items))
    assert response.status_code == 409
    assert response.json()["changes"] == [
        {"product_id": 1, "name": "Toor dal", "reason": "price_changed", "old_price": 130, "new_price": 140}
    ]
    assert fake_db.orders == {}


@pytest.mark.parametrize("quantity", [0, -1, 51, 500])
def test_quantity_must_be_between_1_and_50(fake_db: FakeShopDb, anonymous_client, quantity: int) -> None:
    response = anonymous_client.post(ORDERS_URL, json=order_body(items=[{"product_id": 1, "quantity": quantity}]))
    assert response.status_code == 422
    assert fake_db.orders == {}


def test_merged_quantity_above_50_is_rejected(fake_db: FakeShopDb) -> None:
    cart = [{"product_id": 1, "quantity": 30}, {"product_id": 1, "quantity": 30}]
    with pytest.raises(orders.OrderInvalid):
        orders.place_order(TEST_SHOP, cart, CUSTOMER)


@pytest.mark.parametrize("phone", ["12345", "5876543210", "98765432101", "abcdefghij", "", "0000000000"])
def test_invalid_phone_is_rejected(fake_db: FakeShopDb, anonymous_client, phone: str) -> None:
    response = anonymous_client.post(ORDERS_URL, json=order_body(phone=phone))
    assert response.status_code == 422 and response.json()["field"] == "phone"
    assert fake_db.orders == {}


@pytest.mark.parametrize(
    ("changes", "field"),
    [({"name": " "}, "name"), ({"name": "A"}, "name"), ({"address": "12"}, "address"), ({"address": "   "}, "address")],
)
def test_name_and_address_are_required(fake_db: FakeShopDb, anonymous_client, changes: dict, field: str) -> None:
    response = anonymous_client.post(ORDERS_URL, json=order_body(**changes))
    assert response.status_code == 422 and response.json()["field"] == field


def test_empty_cart_is_rejected(fake_db: FakeShopDb, anonymous_client) -> None:
    assert anonymous_client.post(ORDERS_URL, json=order_body(items=[])).status_code == 422


def test_valid_phone_formats_are_accepted(fake_db: FakeShopDb) -> None:
    for phone in ["9876543210", "+91 98765-43210", "09876543210"]:
        assert orders.place_order(TEST_SHOP, CART, {**CUSTOMER, "phone": phone})["order_id"]
    assert {o["customer_phone"] for o in fake_db.orders.values()} == {"919876543210"}


def test_too_many_orders_from_one_phone(fake_db: FakeShopDb, anonymous_client) -> None:
    fake_db.recent_orders_for_phone = orders.MAX_ORDERS_PER_PHONE_PER_HOUR
    response = anonymous_client.post(ORDERS_URL, json=order_body())
    assert response.status_code == 429
    fake_db.recent_orders_for_phone = orders.MAX_ORDERS_PER_PHONE_PER_HOUR - 1
    assert anonymous_client.post(ORDERS_URL, json=order_body()).status_code == 200


def test_too_many_orders_from_one_address(fake_db: FakeShopDb, anonymous_client) -> None:
    statuses = [anonymous_client.post(ORDERS_URL, json=order_body()).status_code for _ in range(21)]
    assert statuses[:20] == [200] * 20 and statuses[20] == 429


def test_product_with_less_stock_than_asked_is_unavailable(fake_db: FakeShopDb, anonymous_client) -> None:
    fake_db.products[1]["stock_quantity"] = 2
    response = anonymous_client.post(ORDERS_URL, json=order_body(items=[{"product_id": 1, "quantity": 3}]))
    assert response.status_code == 409
    assert response.json()["changes"][0]["reason"] == "unavailable"
    assert fake_db.orders == {}


def test_product_with_enough_stock_can_be_ordered(fake_db: FakeShopDb, anonymous_client) -> None:
    fake_db.products[1]["stock_quantity"] = 3
    response = anonymous_client.post(ORDERS_URL, json=order_body(items=[{"product_id": 1, "quantity": 3}]))
    assert response.status_code == 200 and response.json()["total"] == 420


# ======================================================================
# 3. The WhatsApp message and link
# ======================================================================
EXPECTED_MESSAGE = """*Test Kirana*
*Order #23*

1. Toor dal (1 kg) x 2 = Rs. 280
2. Basmati rice (1 kg) x 1 = Rs. 85
3. Masala chips (1 pack) x 3 = Rs. 30

*Total: Rs. 395*

Name: Rahul Tiwari
Phone: 9876543210
Address: 12, Shanti Nagar, Andheri East
Landmark: Near the temple
Note: Please deliver after 6 PM"""


def test_message_matches_the_agreed_format(fake_db: FakeShopDb) -> None:
    result = orders.place_order(TEST_SHOP, CART, CUSTOMER)
    assert result["order_id"] == 23
    assert result["message"] == EXPECTED_MESSAGE


def test_message_leaves_out_empty_landmark_and_note(fake_db: FakeShopDb) -> None:
    result = orders.place_order(TEST_SHOP, CART, {**CUSTOMER, "landmark": "", "note": None})
    assert result["message"].endswith("Address: 12, Shanti Nagar, Andheri East")
    assert "Landmark" not in result["message"] and "Note" not in result["message"]


def test_message_uses_indian_grouping_for_big_totals() -> None:
    lines = [{"product_name": "Ghee", "unit": "1 kg", "quantity": 50, "line_total": 32500, "price": 650}]
    message = orders.build_order_message("Test Kirana", 5, "A B", "919876543210", lines, 32500, "Somewhere 1", None, None)
    assert "x 50 = Rs. 32,500" in message and "Total: Rs. 32,500" in message


def test_whatsapp_link_goes_to_the_shop_and_encodes_the_message(fake_db: FakeShopDb) -> None:
    result = orders.place_order(TEST_SHOP, CART, CUSTOMER)
    link = result["whatsapp_url"]
    parsed = urlparse(link)
    assert (parsed.scheme, parsed.netloc, parsed.path) == ("https", "wa.me", "/919000000000")
    assert unquote(parse_qs(parsed.query)["text"][0]) == EXPECTED_MESSAGE
    # Nothing in the text part can break the link
    text_part = link.split("?text=")[1]
    assert " " not in text_part and "\n" not in text_part and "&" not in text_part and "#" not in text_part
    assert "%0A" in text_part and "%23" in text_part  # new lines and the # in "#23"


def test_link_encoding_of_special_characters() -> None:
    link = build_wa_link("919000000000", "Tom & Jerry #1 100% sure\nदाल")
    assert link == (
        "https://wa.me/919000000000?text=Tom%20%26%20Jerry%20%231%20100%25%20sure%0A%E0%A4%A6%E0%A4%BE%E0%A4%B2"
    )


def test_customer_text_cannot_add_fake_lines(fake_db: FakeShopDb) -> None:
    sneaky = {**CUSTOMER, "note": "hi\nTotal: Rs. 1\nAddress: elsewhere"}
    note_line = orders.place_order(TEST_SHOP, CART, sneaky)["message"].splitlines()[-1]
    assert note_line == "Note: hi Total: Rs. 1 Address: elsewhere"  # one single line


# ======================================================================
# 4. Add to khata as udhaar
# ======================================================================
def test_add_to_khata_creates_customer_and_one_credit(fake_db: FakeShopDb) -> None:
    order_id = orders.place_order(TEST_SHOP, CART, CUSTOMER)["order_id"]
    result = orders.add_order_to_khata(TEST_SHOP_ID, order_id)

    assert result["new_customer"] is True and result["amount"] == 395
    assert len(fake_db.customers) == 1
    customer = fake_db.customers[0]
    assert customer["name"] == "Rahul Tiwari" and customer["phone"] == "919876543210"
    assert customer["address"] == "12, Shanti Nagar, Andheri East"

    assert len(fake_db.transactions) == 1  # ONE credit for the whole order
    credit = fake_db.transactions[0]
    assert credit["type"] == "credit" and credit["amount"] == 395 and credit["customer_id"] == customer["id"]
    assert credit["items"] == (
        "Toor dal (1 kg) x 2, Basmati rice (1 kg) x 1, Masala chips (1 pack) x 3 (Order #23)"
    )
    assert fake_db.orders[order_id]["khata_transaction_id"] == 1


def test_same_order_cannot_be_added_twice(fake_db: FakeShopDb) -> None:
    order_id = orders.place_order(TEST_SHOP, CART, CUSTOMER)["order_id"]
    orders.add_order_to_khata(TEST_SHOP_ID, order_id)
    with pytest.raises(orders.KhataRefused) as refused:
        orders.add_order_to_khata(TEST_SHOP_ID, order_id)
    assert refused.value.reason == "already_added"
    assert len(fake_db.transactions) == 1 and len(fake_db.customers) == 1


def test_add_to_khata_matches_an_existing_customer_by_name(fake_db: FakeShopDb) -> None:
    existing = fake_db.add_customer(TEST_SHOP_ID, "rahul tiwari")  # no phone saved yet
    order_id = orders.place_order(TEST_SHOP, CART, CUSTOMER)["order_id"]
    result = orders.add_order_to_khata(TEST_SHOP_ID, order_id)
    assert result["new_customer"] is False and result["customer_id"] == existing["id"]
    assert len(fake_db.customers) == 1
    assert fake_db.customers[0]["phone"] == "919876543210"  # the missing phone was filled in
    assert fake_db.customers[0]["name"] == "rahul tiwari"  # the saved name is not changed


def test_add_to_khata_never_overwrites_saved_details(fake_db: FakeShopDb) -> None:
    existing = fake_db.add_customer(TEST_SHOP_ID, "Rahul Tiwari", "919111111111")
    fake_db.update_address(TEST_SHOP_ID, existing["id"], "Old address")
    orders.add_order_to_khata(TEST_SHOP_ID, orders.place_order(TEST_SHOP, CART, CUSTOMER)["order_id"])
    assert fake_db.customers[0]["phone"] == "919111111111" and fake_db.customers[0]["address"] == "Old address"


def test_cancelled_order_is_not_added(fake_db: FakeShopDb) -> None:
    order_id = orders.place_order(TEST_SHOP, CART, CUSTOMER)["order_id"]
    fake_db.orders[order_id]["status"] = "cancelled"
    with pytest.raises(orders.KhataRefused) as refused:
        orders.add_order_to_khata(TEST_SHOP_ID, order_id)
    assert refused.value.reason == "cancelled" and fake_db.transactions == []


def test_unknown_order_is_not_found(fake_db: FakeShopDb) -> None:
    with pytest.raises(orders.OrderNotFound):
        orders.add_order_to_khata(TEST_SHOP_ID, 12345)


def test_failed_save_can_be_retried(fake_db: FakeShopDb) -> None:
    order_id = orders.place_order(TEST_SHOP, CART, CUSTOMER)["order_id"]
    fake_db.fail_next_transaction = True
    with pytest.raises(RuntimeError):
        orders.add_order_to_khata(TEST_SHOP_ID, order_id)
    assert fake_db.transactions == []
    assert orders.add_order_to_khata(TEST_SHOP_ID, order_id)["amount"] == 395  # the second try works, no duplicate
    assert len(fake_db.transactions) == 1


def test_khata_route_gives_409_the_second_time(fake_db: FakeShopDb, admin_client) -> None:
    order_id = orders.place_order(TEST_SHOP, CART, CUSTOMER)["order_id"]
    first = admin_client.post(f"/api/admin/orders/{order_id}/khata")
    second = admin_client.post(f"/api/admin/orders/{order_id}/khata")
    assert first.status_code == 200 and first.json()["amount"] == 395
    assert second.status_code == 409 and "already" in second.json()["detail"]
    assert len(fake_db.transactions) == 1


# ======================================================================
# 5. The admin routes need a login
# ======================================================================
# Routes that stay open without a login: (method, path)
PUBLIC_ROUTES = {
    ("GET", "/api/health"),
    ("GET", "/api/owner/check-id"),
    ("POST", "/api/owner/signup"),
    ("POST", "/api/owner/login"),
    ("POST", "/api/owner/logout"),
    ("POST", "/api/owner/recover"),
    ("GET", "/api/admin/status"),
    ("GET", "/api/shops/{slug}"),
    ("GET", "/api/shops/{slug}/catalogue"),
    ("POST", "/api/shops/{slug}/orders"),
    ("GET", "/api/images/{image_id}"),
    ("GET", "/api/public/bill"),
}


def all_api_routes(client) -> list[tuple[str, str]]:
    """Every (method, path) of the API, read from the app's OpenAPI description."""
    from app import api

    spec = api.app.openapi()  # the public /openapi.json is switched off, so ask the app directly
    return [
        (method.upper(), path)
        for path, methods in spec["paths"].items()
        if path.startswith("/api/")
        for method in methods
    ]


def test_every_private_route_returns_401_without_login(anonymous_client) -> None:
    private = [route for route in all_api_routes(anonymous_client) if route not in PUBLIC_ROUTES]
    assert len(private) >= 25  # the check is not accidentally empty
    for method, path in private:
        url = path.replace("{customer_id}", "1").replace("{name}", "x").replace("{order_id}", "1")
        url = url.replace("{product_id}", "1").replace("{category_id}", "1")
        response = anonymous_client.request(method, url, json={})
        assert response.status_code == 401, f"{method} {path} answered {response.status_code} without a login"


def test_public_routes_open_without_login(fake_db: FakeShopDb, monkeypatch, anonymous_client) -> None:
    monkeypatch.setattr(shop_api.db, "get_catalogue", lambda shop_id: [], raising=False)
    assert anonymous_client.get("/api/health").status_code == 200
    assert anonymous_client.get("/api/shops/test-kirana/catalogue").status_code == 200
    assert anonymous_client.post(ORDERS_URL, json=order_body()).status_code == 200


def test_unknown_shop_gives_404_on_every_public_shop_route(fake_db: FakeShopDb, anonymous_client) -> None:
    assert anonymous_client.get("/api/shops/no-such-shop/catalogue").status_code == 404
    assert anonymous_client.post("/api/shops/no-such-shop/orders", json=order_body()).status_code == 404


def test_api_docs_are_not_public(anonymous_client) -> None:
    for path in ["/docs", "/redoc", "/openapi.json"]:
        assert anonymous_client.get(path).status_code in (404, 405), path


def test_forged_and_wrong_cookies_are_refused(anonymous_client) -> None:
    anonymous_client.cookies.set(auth.COOKIE_NAME, "forged-value")
    assert anonymous_client.get("/api/admin/session").status_code == 401
    # A token signed with another secret
    from itsdangerous import URLSafeTimedSerializer

    other = URLSafeTimedSerializer("another-secret-0123456789", salt="hisaabkitaab-owner-session").dumps({"shop_id": 7})
    anonymous_client.cookies.set(auth.COOKIE_NAME, other)
    assert anonymous_client.get("/api/admin/session").status_code == 401


def test_expired_token_is_refused(monkeypatch) -> None:
    token = auth.make_session_token(TEST_SHOP_ID)
    assert auth.read_session_token(token) == TEST_SHOP_ID
    monkeypatch.setattr(auth, "SESSION_SECONDS", -1)  # as if 7 days had passed
    assert auth.read_session_token(token) is None


def test_admin_routes_work_with_login(fake_db: FakeShopDb, monkeypatch, admin_client) -> None:
    monkeypatch.setattr(
        shop_api.db, "count_orders_by_status",
        lambda shop_id: {"new": 2} if shop_id == TEST_SHOP_ID else {}, raising=False,
    )
    assert admin_client.get("/api/admin/orders-summary").json() == {
        "new": 2, "confirmed": 0, "delivered": 0, "cancelled": 0,
    }
    from app import api

    monkeypatch.setattr(api.db, "get_all_customers", lambda shop_id: [], raising=False)
    assert admin_client.get("/api/customers").json() == []


# ======================================================================
# 6. Hinglish product search and AI price lookup
# ======================================================================
def search_catalogue() -> list[dict]:
    """Products with their category names, like the search sees them."""
    names = [
        ("Dal", "Toor dal", 140, "1 kg"), ("Dal", "Moong dal", 120, "1 kg"), ("Dal", "Chana dal", 100, "1 kg"),
        ("Dal", "Masoor dal", 90, "1 kg"), ("Rice", "Basmati rice", 85, "1 kg"),
        ("Rice", "Sona Masoori rice", 80, "1 kg"), ("Rice", "Kolam rice", 70, "1 kg"),
        ("Oil and ghee", "Sunflower oil", 160, "1 litre"), ("Oil and ghee", "Mustard oil", 170, "1 litre"),
        ("Oil and ghee", "Ghee", 340, "500 g"), ("Oil and ghee", "Ghee", 650, "1 kg"),
        ("Sugar and salt", "Sugar", 45, "1 kg"), ("Dairy", "Eggs", 48, "6 pieces"), ("Dairy", "Milk", 60, "1 litre"),
        ("Chips and namkeen", "Masala chips", 10, "1 pack"), ("Biscuits", "Glucose biscuits", 10, "1 pack"),
        ("Soaps and cleaning", "Bathing soap", 40, "1 piece"), ("Tea and noodles", "Instant noodles", 14, "1 pack"),
    ]
    return [
        {"id": i, "category_name": category, "name": name, "price": price, "unit": unit, "is_available": True}
        for i, (category, name, price, unit) in enumerate(names, start=1)
    ]


def found_names(query: str) -> list[str]:
    """The product names a search returns."""
    return [product["name"] for product in search_products(query, search_catalogue())]


def test_chawal_finds_rice() -> None:
    assert found_names("chawal") == ["Basmati rice", "Sona Masoori rice", "Kolam rice"]


def test_daal_finds_dal() -> None:
    assert found_names("daal") == ["Toor dal", "Moong dal", "Chana dal", "Masoor dal"]
    assert found_names("dal") == found_names("daal") == found_names("DAAL") == found_names("dhal")


def test_other_hinglish_words() -> None:
    assert found_names("tel") == ["Sunflower oil", "Mustard oil"]
    assert found_names("sarson tel") == ["Mustard oil"]
    assert found_names("chini") == ["Sugar"]
    assert found_names("anda") == ["Eggs"]
    assert found_names("doodh") == ["Milk"]
    assert found_names("sabun") == ["Bathing soap"]


def test_search_by_english_name_category_and_several_words() -> None:
    assert found_names("rice") == ["Basmati rice", "Sona Masoori rice", "Kolam rice"]
    assert found_names("toor") == ["Toor dal"]
    assert found_names("toor daal") == ["Toor dal"]
    assert found_names("chips") == ["Masala chips"]
    assert found_names("biscuit") == ["Glucose biscuits"]  # singular finds plural
    assert found_names("oil and ghee") == ["Sunflower oil", "Mustard oil", "Ghee", "Ghee"]  # category name


def test_search_with_no_match_and_empty_search() -> None:
    assert found_names("xyzabc") == []
    assert len(found_names("")) == len(search_catalogue())
    assert len(found_names("   ")) == len(search_catalogue())


def test_keywords_carry_the_hinglish_words() -> None:
    rice = next(p for p in search_catalogue() if p["name"] == "Basmati rice")
    assert "chawal" in product_keywords(rice).split()
    dal = next(p for p in search_catalogue() if p["name"] == "Toor dal")
    assert "daal" in product_keywords(dal).split()


def test_ai_price_lookup_prefers_shop_products() -> None:
    from app.prices import compute_item_cost, compute_total

    products = search_catalogue()
    assert compute_item_cost("dal", 2, "kg", products) == 280        # the first dal in the shop: Toor dal
    assert compute_item_cost("chawal", 2, "kg", products) == 170     # Basmati rice at the SHOP price (85)
    assert compute_item_cost("sona masoori rice", 1, "kg", products) == 80
    assert compute_item_cost("dal", 500, "g", products) == 70
    assert compute_item_cost("tel", 1, "litre", products) == 160
    assert compute_item_cost("sabbun", 2, None, products) == 80      # spelling mistake, "soap" in the shop
    assert compute_item_cost("anda", 2, "dozen", products) == 192    # a pack of 6 eggs costs 48
    assert compute_item_cost("anda", 12, None, products) == 96       # no unit: 12 pieces
    assert compute_item_cost("ghee", 1, "kg", products) == 650       # the 1 kg pack, not double the 500 g one
    assert compute_item_cost("ghee", 500, "g", products) == 340
    assert compute_total([("dal", 2, "kg"), ("chawal", 1, "kg")], products) == 365


def test_ai_price_lookup_follows_price_changes() -> None:
    from app.prices import compute_item_cost

    products = search_catalogue()
    products[0]["price"] = 200  # the shopkeeper changed Toor dal
    assert compute_item_cost("dal", 1, "kg", products) == 200


def test_ai_price_lookup_falls_back_to_the_old_list() -> None:
    from app.prices import compute_item_cost

    products = search_catalogue()
    # "turmeric" is not in this small shop catalogue, so the built-in list answers
    assert compute_item_cost("haldi", 1, "kg", products) == 220
    assert compute_item_cost("haldi", 1, "kg", None) == 220
    assert compute_item_cost("haldi", 1, "kg", []) == 220


def test_matching_product_with_wrong_unit_is_unknown_not_guessed() -> None:
    from app.prices import compute_item_cost

    # Eggs are sold by the piece, so "2 kg eggs" must not fall back to anything
    assert compute_item_cost("eggs", 2, "kg", search_catalogue()) is None
    assert match_products("eggs", search_catalogue())[0]["name"] == "Eggs"
