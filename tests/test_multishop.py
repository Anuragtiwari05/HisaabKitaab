# test_multishop.py
# Tests for HisaabKitaab as a platform of many shops:
#   the Shop ID rules, sign up, login, logout, rate limits, forgot password with one-time
#   recovery codes, the settings page, the shop that every private route works on (always the
#   one in the login cookie), the public shop routes found by Shop ID, orders that refuse the
#   products of another shop, bill links that name their shop, and the conversation names.
# The database is replaced by a small in-memory fake (FakePlatform), so nothing real is touched.
# The SQL itself (isolation, stock, the migration) is tested against a real database in
# tests/integration/test_multishop_db.py, which you run on purpose (see the README).

import re
from datetime import date, datetime, timezone

import psycopg
import pytest
from argon2 import PasswordHasher
from fastapi.testclient import TestClient
from itsdangerous import URLSafeTimedSerializer

from app import api, auth, bill_links, migrate_multishop, orders, owner_api, service, shop_api, shops, tools
from app.config import SESSION_SECRET


@pytest.fixture(autouse=True)
def fast_hashing(monkeypatch: pytest.MonkeyPatch) -> None:
    """Hashing with cheap settings, so the tests run fast (the real settings are in shops.py)."""
    monkeypatch.setattr(shops, "_hasher", PasswordHasher(time_cost=1, memory_cost=8, parallelism=1))
    monkeypatch.setattr(shops, "_DUMMY_HASH", shops.hash_secret("not-a-real-password"))


# ======================================================================
# A fake platform database: shops, recovery codes, customers, products, orders
# ======================================================================
class FakePlatform:
    """Stands in for app.database. Every function that the real one filters by shop_id does so here too."""

    def __init__(self) -> None:
        self.shops: dict[int, dict] = {}
        self.codes: list[dict] = []
        self.customers: list[dict] = []
        self.products: dict[int, dict] = {}
        self.orders: dict[int, dict] = {}
        self.calls: list[tuple[str, int]] = []  # (function, shop_id) so a test can see which shop was used

    # ----- shops -----
    def _public(self, shop: dict) -> dict:
        return {key: value for key, value in shop.items() if key != "password_hash"}

    def create_shop(self, slug, name, owner_name, whatsapp_number, password_hash, recovery_hashes,
                    address=None, phone=None, free_delivery_above=99, overdue_days=30) -> dict:
        if any(shop["slug"] == slug for shop in self.shops.values()):
            raise psycopg.errors.UniqueViolation("duplicate")
        shop_id = len(self.shops) + 1
        self.shops[shop_id] = {
            "id": shop_id, "slug": slug, "name": name, "owner_name": owner_name, "whatsapp_number": whatsapp_number,
            "address": address, "phone": phone, "free_delivery_above": free_delivery_above,
            "overdue_days": overdue_days, "password_hash": password_hash,
            "created_at": datetime.now(timezone.utc),
        }
        self.replace_recovery_codes(shop_id, recovery_hashes)
        return self._public(self.shops[shop_id])

    def get_shop(self, shop_id: int) -> dict | None:
        shop = self.shops.get(shop_id)
        return self._public(shop) if shop else None

    def get_shop_by_slug(self, slug: str) -> dict | None:
        return next((self._public(s) for s in self.shops.values() if s["slug"] == slug), None)

    def get_shop_for_login(self, slug: str) -> dict | None:
        return next((dict(s) for s in self.shops.values() if s["slug"] == slug), None)

    def get_password_hash(self, shop_id: int) -> str | None:
        shop = self.shops.get(shop_id)
        return shop["password_hash"] if shop else None

    def slug_is_taken(self, slug: str) -> bool:
        return any(s["slug"] == slug for s in self.shops.values())

    def update_shop(self, shop_id: int, changes: dict) -> dict | None:
        shop = self.shops.get(shop_id)
        if shop is None:
            return None
        shop.update(changes)
        return self._public(shop)

    def set_password_hash(self, shop_id: int, password_hash: str) -> None:
        self.shops[shop_id]["password_hash"] = password_hash

    def replace_recovery_codes(self, shop_id: int, recovery_hashes: list[str]) -> None:
        self.codes = [c for c in self.codes if c["shop_id"] != shop_id]
        for code_hash in recovery_hashes:
            self.codes.append({"id": len(self.codes) + 1000 * shop_id + 1, "shop_id": shop_id, "code_hash": code_hash, "used": False})

    def list_unused_recovery_codes(self, shop_id: int) -> list[dict]:
        return [{"id": c["id"], "code_hash": c["code_hash"]} for c in self.codes if c["shop_id"] == shop_id and not c["used"]]

    def use_recovery_code(self, shop_id: int, code_id: int) -> bool:
        for code in self.codes:
            if code["id"] == code_id and code["shop_id"] == shop_id and not code["used"]:
                code["used"] = True
                return True
        return False

    def count_unused_recovery_codes(self, shop_id: int) -> int:
        return len(self.list_unused_recovery_codes(shop_id))

    # ----- customers and bills -----
    def add_test_customer(self, shop_id: int, name: str) -> dict:
        customer = {"id": len(self.customers) + 1, "shop_id": shop_id, "name": name, "phone": "919876543210", "address": None}
        self.customers.append(customer)
        return customer

    def get_all_customers(self, shop_id: int) -> list[dict]:
        self.calls.append(("get_all_customers", shop_id))
        return [c for c in self.customers if c["shop_id"] == shop_id]

    def get_bill_data(self, shop_id: int, customer_id: int, start=None, end=None) -> dict | None:
        self.calls.append(("get_bill_data", shop_id))
        customer = next((c for c in self.customers if c["id"] == customer_id and c["shop_id"] == shop_id), None)
        if customer is None:
            return None
        txn = {"type": "credit", "amount": 100, "items": "dal", "created_at": datetime(2026, 1, 5, 10, 0, tzinfo=timezone.utc)}
        return {"customer": customer, "previous_balance": 0, "transactions": [txn]}

    # ----- products and orders -----
    def add_test_product(self, shop_id: int, name: str, price: int, stock: int | None = None) -> dict:
        product_id = len(self.products) + 1
        product = {
            "id": product_id, "shop_id": shop_id, "category_id": 1, "name": name, "price": price, "unit": "1 kg",
            "is_available": True, "stock_quantity": stock, "name_hi": None, "name_mr": None, "image_id": None,
            "sort_order": product_id,
        }
        self.products[product_id] = product
        return product

    def get_catalogue(self, shop_id: int) -> list[dict]:
        self.calls.append(("get_catalogue", shop_id))
        products = [p for p in self.products.values() if p["shop_id"] == shop_id]
        if not products:
            return []
        return [{"id": 1, "name": "Everything", "name_hi": None, "name_mr": None, "emoji": "", "sort_order": 1,
                 "image_id": None, "products": products}]

    def get_products_by_ids(self, shop_id: int, ids: list[int]) -> dict[int, dict]:
        return {i: self.products[i] for i in ids if i in self.products and self.products[i]["shop_id"] == shop_id}

    def count_recent_orders_by_phone(self, shop_id: int, phone: str, hours: int = 1) -> int:
        return 0

    def create_order(self, shop_id, name, phone, address, landmark, note, total, lines) -> dict:
        order_id = len(self.orders) + 1
        self.orders[order_id] = {"id": order_id, "shop_id": shop_id, "total": total, "items": lines}
        return {"id": order_id, "status": "new", "created_at": datetime.now(timezone.utc)}


@pytest.fixture
def platform(monkeypatch: pytest.MonkeyPatch) -> FakePlatform:
    """The fake database, plugged into every module that talks to the database."""
    fake = FakePlatform()
    for module in (owner_api, shop_api, api, orders):
        monkeypatch.setattr(module, "db", fake)
    monkeypatch.setattr(tools, "db", fake)
    shop_api.order_ip_limiter.reset()
    return fake


@pytest.fixture
def client(platform: FakePlatform) -> TestClient:
    """A test browser that is not logged in."""
    return TestClient(api.app, base_url="http://localhost")


def signup_body(**changes: object) -> dict:
    """A good sign up form; tests change what they want to break."""
    body = {
        "shop_id": "ram-store", "shop_name": "Ram Store", "owner_name": "Ram Patil",
        "whatsapp_number": "98765 43210", "password": "a-good-password", "address": "1 Main Road", "phone": "",
    }
    body.update(changes)
    return body


def sign_up(client: TestClient, **changes: object):
    """Posts the sign up form and returns the response."""
    return client.post("/api/owner/signup", json=signup_body(**changes))


# ======================================================================
# 1. The Shop ID rules
# ======================================================================
@pytest.mark.parametrize("slug", ["sharma-kirana", "abc", "shop-123", "a1b2c3", "x" * 30, "ram-store-2"])
def test_good_shop_ids_are_accepted(slug: str) -> None:
    assert shops.slug_problem(slug) is None


@pytest.mark.parametrize(
    ("slug", "reason"),
    [
        ("ab", "too_short"), ("", "too_short"), ("x" * 31, "too_long"),
        ("Sharma", "invalid"), ("sharma kirana", "invalid"), ("-abc", "invalid"), ("abc-", "invalid"),
        ("a--b", "invalid"), ("sharma_kirana", "invalid"), ("दुकान", "invalid"), ("a/b", "invalid"),
        ("admin", "reserved"), ("api", "reserved"), ("owner", "reserved"), ("s", "too_short"), ("bill", "reserved"),
    ],
)
def test_bad_shop_ids_say_why(slug: str, reason: str) -> None:
    assert shops.slug_problem(slug) == reason


def test_shop_id_is_trimmed_and_lowercase() -> None:
    assert shops.clean_slug("  Sharma-KIRANA ") == "sharma-kirana"


# ======================================================================
# 2. Passwords and recovery codes
# ======================================================================
def test_secrets_are_hashed_with_argon2_and_checked(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.undo()  # the real hasher, not the fast one
    stored = shops.hash_secret("my password")
    assert stored.startswith("$argon2id$") and "my password" not in stored
    assert shops.secret_matches("my password", stored)
    assert not shops.secret_matches("My password", stored)
    assert not shops.secret_matches("x", "not a hash at all")  # never raises


def test_recovery_codes_are_eight_random_readable_codes() -> None:
    codes = shops.new_recovery_codes()
    assert len(codes) == 8 and len(set(codes)) == 8
    for code in codes:
        assert re.fullmatch(r"[2-9A-HJKMNP-Z]{5}-[2-9A-HJKMNP-Z]{5}", code)  # no 0, 1, I, L or O


def test_typed_codes_are_cleaned() -> None:
    assert shops.clean_code(" k7m2p 9qxwa ") == "K7M2P9QXWA"
    assert shops.clean_code("k7m2p-9qxwa") == shops.clean_code("K7M2P9QXWA")


def test_password_rules() -> None:
    assert shops.check_password("12345678") == "12345678"
    for bad in ("1234567", "", None):
        with pytest.raises(shops.ShopInvalid) as error:
            shops.check_password(bad)
        assert (error.value.field, error.value.code) == ("password", "password_short")
    with pytest.raises(shops.ShopInvalid):
        shops.check_password("x" * 129)


# ======================================================================
# 3. Sign up
# ======================================================================
def test_signup_creates_the_shop_logs_in_and_gives_eight_codes(client: TestClient, platform: FakePlatform) -> None:
    response = sign_up(client)
    assert response.status_code == 200
    body = response.json()
    assert body["shop"]["slug"] == "ram-store" and body["shop"]["whatsapp_number"] == "919876543210"
    assert len(body["recovery_codes"]) == 8
    assert "password" not in response.text
    # The cookie names the new shop, and the status route agrees
    assert auth.read_session_token(client.cookies.get(auth.COOKIE_NAME)) == body["shop"]["id"]
    assert client.get("/api/admin/status").json() == {"logged_in": True, "shop": {"slug": "ram-store", "name": "Ram Store"}}
    cookie_flags = response.headers["set-cookie"].lower()
    assert "httponly" in cookie_flags and "samesite=lax" in cookie_flags


def test_signup_stores_only_hashes(client: TestClient, platform: FakePlatform) -> None:
    body = sign_up(client).json()
    stored_shop = platform.shops[body["shop"]["id"]]
    assert stored_shop["password_hash"].startswith("$argon2") and "a-good-password" not in stored_shop["password_hash"]
    plain = {shops.clean_code(code) for code in body["recovery_codes"]}
    assert len(platform.codes) == 8
    for code in platform.codes:
        assert code["code_hash"].startswith("$argon2")
        assert code["code_hash"] not in plain
        assert any(shops.secret_matches(one, code["code_hash"]) for one in plain)


def test_signup_refuses_a_taken_shop_id(client: TestClient) -> None:
    assert sign_up(client).status_code == 200
    other = TestClient(api.app, base_url="http://localhost")
    taken = sign_up(other, shop_name="Another")
    assert taken.status_code == 409 and taken.json() == {"detail": "taken", "field": "shop_id"}


@pytest.mark.parametrize(
    ("changes", "field", "code"),
    [
        ({"shop_id": "AB"}, "shop_id", "too_short"),
        ({"shop_id": "bad id"}, "shop_id", "invalid"),
        ({"shop_id": "admin"}, "shop_id", "reserved"),
        ({"shop_name": " "}, "name", "name_short"),
        ({"owner_name": ""}, "owner_name", "owner_short"),
        ({"whatsapp_number": "12345"}, "whatsapp_number", "whatsapp_invalid"),
        ({"whatsapp_number": "5876543210"}, "whatsapp_number", "whatsapp_invalid"),
        ({"password": "short"}, "password", "password_short"),
        ({"phone": "abc"}, "phone", "phone_invalid"),
    ],
)
def test_signup_checks_every_box(client: TestClient, platform: FakePlatform, changes: dict, field: str, code: str) -> None:
    response = sign_up(client, **changes)
    assert response.status_code == 422
    assert response.json() == {"detail": code, "field": field}
    assert platform.shops == {}  # nothing was created


def test_the_shop_id_is_saved_in_lowercase(client: TestClient, platform: FakePlatform) -> None:
    assert sign_up(client, shop_id="  Ram-Store ").status_code == 200
    assert platform.get_shop_by_slug("ram-store") is not None


def test_live_shop_id_check(client: TestClient) -> None:
    assert client.get("/api/owner/check-id", params={"shop_id": "ram-store"}).json() == {"available": True, "reason": None}
    assert sign_up(client).status_code == 200
    assert client.get("/api/owner/check-id", params={"shop_id": "Ram-Store"}).json() == {"available": False, "reason": "taken"}
    assert client.get("/api/owner/check-id", params={"shop_id": "admin"}).json()["reason"] == "reserved"
    assert client.get("/api/owner/check-id", params={"shop_id": "a b"}).json()["reason"] == "invalid"
    assert client.get("/api/owner/check-id", params={"shop_id": "ab"}).json()["reason"] == "too_short"


def test_signup_is_rate_limited_per_address(client: TestClient) -> None:
    for number in range(5):
        assert sign_up(client, shop_id=f"shop-{number}x").status_code == 200
    assert sign_up(client, shop_id="shop-last").status_code == 429


# ======================================================================
# 4. Login, logout, rate limits
# ======================================================================
def make_shop(platform: FakePlatform, slug: str = "ram-store", password: str = "a-good-password") -> dict:
    """Creates a shop straight in the fake database."""
    return platform.create_shop(
        slug, slug.title(), "Owner", "919876543210", shops.hash_secret(password),
        [shops.hash_recovery_code(code) for code in shops.new_recovery_codes()],
    )


def log_in(client: TestClient, slug: str = "ram-store", password: str = "a-good-password", ip: str = "1.1.1.1"):
    return client.post("/api/owner/login", json={"shop_id": slug, "password": password}, headers={"X-Forwarded-For": ip})


def test_login_with_the_right_password(client: TestClient, platform: FakePlatform) -> None:
    shop = make_shop(platform)
    response = log_in(client, "Ram-Store")  # capitals do not matter
    assert response.status_code == 200 and response.json() == {"shop": {"slug": "ram-store", "name": "Ram-Store".title()}}
    assert auth.read_session_token(client.cookies.get(auth.COOKIE_NAME)) == shop["id"]


def test_wrong_password_and_unknown_shop_get_the_same_answer(client: TestClient, platform: FakePlatform) -> None:
    make_shop(platform)
    wrong = log_in(client, password="nope-nope")
    unknown = log_in(client, slug="no-such-shop")
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json() == {"detail": "wrong_credentials"}
    assert auth.COOKIE_NAME not in client.cookies


def test_login_is_limited_per_shop_id_even_from_many_addresses(client: TestClient, platform: FakePlatform) -> None:
    make_shop(platform)
    for number in range(10):
        assert log_in(client, password="wrong-password", ip=f"9.9.9.{number}").status_code == 401
    # The 11th try for this Shop ID is stopped, even from a new address and with the right password
    assert log_in(client, ip="8.8.8.8").status_code == 429


def test_login_is_limited_per_address(client: TestClient, platform: FakePlatform) -> None:
    make_shop(platform)
    for number in range(20):
        assert log_in(client, slug=f"nobody-{number}", ip="5.5.5.5").status_code == 401
    assert log_in(client, slug="ram-store", ip="5.5.5.5").status_code == 429
    assert log_in(client, slug="ram-store", ip="6.6.6.6").status_code == 200  # another address is fine


def test_logout_removes_the_cookie_and_closes_the_private_routes(client: TestClient, platform: FakePlatform) -> None:
    make_shop(platform)
    assert log_in(client).status_code == 200
    assert client.get("/api/customers").status_code == 200
    assert client.post("/api/owner/logout").json() == {"ok": True}
    assert client.get("/api/customers").status_code == 401
    assert client.get("/api/admin/status").json() == {"logged_in": False, "shop": None}


def test_logout_is_safe_when_not_logged_in(client: TestClient) -> None:
    assert client.post("/api/owner/logout").status_code == 200


def test_cookie_can_only_name_a_shop_if_we_signed_it(client: TestClient, platform: FakePlatform) -> None:
    make_shop(platform)
    forged = {
        "other secret": URLSafeTimedSerializer("another-secret-0123456789", salt="hisaabkitaab-owner-session").dumps({"shop_id": 1}),
        "other salt": URLSafeTimedSerializer(SESSION_SECRET, salt="hisaabkitaab-public-bill").dumps({"shop_id": 1}),
        "old one shop cookie": URLSafeTimedSerializer(SESSION_SECRET, salt="hisaabkitaab-admin-session").dumps({"admin": True}),
        "no shop": URLSafeTimedSerializer(SESSION_SECRET, salt="hisaabkitaab-owner-session").dumps({"admin": True}),
        "text shop": URLSafeTimedSerializer(SESSION_SECRET, salt="hisaabkitaab-owner-session").dumps({"shop_id": "1"}),
        "plain text": "shop_id=1",
    }
    for label, token in forged.items():
        client.cookies.set(auth.COOKIE_NAME, token)
        assert client.get("/api/customers").status_code == 401, label


def test_cookie_is_secure_on_a_real_domain(platform: FakePlatform) -> None:
    make_shop(platform)
    secure_client = TestClient(api.app, base_url="https://shop.example.com")
    flags = log_in(secure_client).headers["set-cookie"].lower()
    assert "secure" in flags and "httponly" in flags


def test_private_routes_always_use_the_shop_in_the_cookie(client: TestClient, platform: FakePlatform) -> None:
    first, second = make_shop(platform, "first-shop"), make_shop(platform, "second-shop")
    platform.add_test_customer(first["id"], "Alice")
    platform.add_test_customer(second["id"], "Bob")
    assert log_in(client, "first-shop").status_code == 200
    # The caller tries to name the other shop in every place a request can carry it
    response = client.get(
        f"/api/customers?shop_id={second['id']}&shop={second['slug']}",
        headers={"X-Shop-Id": str(second["id"]), "X-Forwarded-Host": "second-shop"},
    )
    assert [c["name"] for c in response.json()] == ["Alice"]
    assert ("get_all_customers", first["id"]) in platform.calls
    assert all(shop_id == first["id"] for _name, shop_id in platform.calls)


def test_two_owners_each_see_only_their_customers(platform: FakePlatform) -> None:
    first, second = make_shop(platform, "first-shop"), make_shop(platform, "second-shop")
    platform.add_test_customer(first["id"], "Alice")
    platform.add_test_customer(second["id"], "Bob")
    one, two = TestClient(api.app, base_url="http://localhost"), TestClient(api.app, base_url="http://localhost")
    log_in(one, "first-shop", ip="1.0.0.1")
    log_in(two, "second-shop", ip="1.0.0.2")
    assert [c["name"] for c in one.get("/api/customers").json()] == ["Alice"]
    assert [c["name"] for c in two.get("/api/customers").json()] == ["Bob"]


# ======================================================================
# 5. Forgot password with one-time recovery codes
# ======================================================================
def recover(client: TestClient, code: str, new_password: str = "brand-new-pass", slug: str = "ram-store", ip: str = "2.2.2.2"):
    return client.post(
        "/api/owner/recover", json={"shop_id": slug, "recovery_code": code, "new_password": new_password},
        headers={"X-Forwarded-For": ip},
    )


def test_a_recovery_code_sets_a_new_password_and_works_once(client: TestClient, platform: FakePlatform) -> None:
    codes = sign_up(client).json()["recovery_codes"]
    client.post("/api/owner/logout")
    response = recover(client, codes[0])
    assert response.status_code == 200 and response.json() == {"ok": True, "codes_left": 7}
    assert client.get("/api/admin/status").json()["logged_in"] is True  # logged in by the recovery
    # The old password is gone, the new one works
    client.post("/api/owner/logout")
    assert log_in(client, password="a-good-password", ip="3.3.3.3").status_code == 401
    assert log_in(client, password="brand-new-pass", ip="3.3.3.4").status_code == 200
    # The same code cannot be used again, another code still can
    again = recover(client, codes[0], "another-new-pass")
    assert again.status_code == 401 and again.json() == {"detail": "wrong_recovery"}
    assert recover(client, codes[1], "another-new-pass").json()["codes_left"] == 6


def test_recovery_codes_may_be_typed_loosely(client: TestClient) -> None:
    code = sign_up(client).json()["recovery_codes"][0]
    client.post("/api/owner/logout")
    assert recover(client, code.lower().replace("-", " ")).status_code == 200


def test_a_wrong_code_and_an_unknown_shop_get_the_same_answer(client: TestClient, platform: FakePlatform) -> None:
    sign_up(client)
    wrong = recover(client, "AAAAA-AAAAA")
    unknown = recover(client, "AAAAA-AAAAA", slug="no-such-shop")
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json() == {"detail": "wrong_recovery"}


def test_a_code_of_another_shop_does_not_work(client: TestClient, platform: FakePlatform) -> None:
    code_of_first = sign_up(client).json()["recovery_codes"][0]
    second = TestClient(api.app, base_url="http://localhost")
    sign_up(second, shop_id="other-shop")
    assert recover(second, code_of_first, slug="other-shop").status_code == 401


def test_a_short_new_password_does_not_use_up_the_code(client: TestClient, platform: FakePlatform) -> None:
    shop = sign_up(client).json()
    code = shop["recovery_codes"][0]
    assert recover(client, code, "short").status_code == 422
    assert platform.count_unused_recovery_codes(shop["shop"]["id"]) == 8
    assert recover(client, code).status_code == 200


def test_recovery_is_rate_limited_per_shop_id(client: TestClient, platform: FakePlatform) -> None:
    sign_up(client)
    for number in range(5):
        assert recover(client, "AAAAA-AAAAA", ip=f"7.7.7.{number}").status_code == 401
    assert recover(client, "AAAAA-AAAAA", ip="7.7.7.99").status_code == 429


def test_new_recovery_codes_need_the_password_and_replace_the_old_ones(client: TestClient, platform: FakePlatform) -> None:
    old = sign_up(client).json()["recovery_codes"]
    wrong = client.post("/api/admin/recovery-codes", json={"password": "not-the-password"})
    assert wrong.status_code == 401 and wrong.json()["detail"] == "wrong_password"
    assert recover(TestClient(api.app, base_url="http://localhost"), old[0], slug="ram-store").status_code == 200  # still valid

    # (the recovery above also set the new password "brand-new-pass")
    fresh = client.post("/api/admin/recovery-codes", json={"password": "brand-new-pass"}).json()["recovery_codes"]
    assert len(fresh) == 8 and not set(fresh) & set(old)
    other = TestClient(api.app, base_url="http://localhost")
    assert recover(other, old[1], ip="4.4.4.4").status_code == 401  # the old ones stop working
    assert recover(other, fresh[0], ip="4.4.4.5").status_code == 200


# ======================================================================
# 6. Settings and password change (only for the logged in owner, only their shop)
# ======================================================================
def test_settings_need_a_login(client: TestClient) -> None:
    assert client.get("/api/admin/shop").status_code == 401
    assert client.patch("/api/admin/shop", json={"name": "Hacked"}).status_code == 401
    assert client.post("/api/admin/password", json={"current_password": "x", "new_password": "12345678"}).status_code == 401
    assert client.post("/api/admin/recovery-codes", json={"password": "x"}).status_code == 401


def test_settings_are_read_and_saved(client: TestClient, platform: FakePlatform) -> None:
    shop = sign_up(client).json()["shop"]
    settings = client.get("/api/admin/shop").json()
    assert settings["slug"] == "ram-store" and settings["free_delivery_above"] == 99 and settings["overdue_days"] == 30
    assert settings["recovery_codes_left"] == 8 and "password_hash" not in settings

    saved = client.patch(
        "/api/admin/shop",
        json={"name": "Ram Super Store", "free_delivery_above": 249, "overdue_days": 15, "whatsapp_number": "9123456789", "phone": "022 1234567"},
    )
    assert saved.status_code == 200
    assert platform.shops[shop["id"]]["name"] == "Ram Super Store"
    assert platform.shops[shop["id"]]["free_delivery_above"] == 249
    assert platform.shops[shop["id"]]["whatsapp_number"] == "919123456789"
    assert platform.shops[shop["id"]]["slug"] == "ram-store"  # the Shop ID never changes
    # A request that tries to change the Shop ID or the password hash is simply ignored
    client.patch("/api/admin/shop", json={"slug": "stolen", "password_hash": "x"})
    assert platform.shops[shop["id"]]["slug"] == "ram-store" and platform.shops[shop["id"]]["password_hash"].startswith("$argon2")


@pytest.mark.parametrize(
    ("changes", "field", "code"),
    [
        ({"free_delivery_above": -1}, "free_delivery_above", "amount_invalid"),
        ({"free_delivery_above": 100001}, "free_delivery_above", "amount_invalid"),
        ({"overdue_days": 0}, "overdue_days", "days_invalid"),
        ({"overdue_days": 400}, "overdue_days", "days_invalid"),
        ({"whatsapp_number": "123"}, "whatsapp_number", "whatsapp_invalid"),
        ({"name": ""}, "name", "name_short"),
    ],
)
def test_settings_check_every_box(client: TestClient, changes: dict, field: str, code: str) -> None:
    sign_up(client)
    response = client.patch("/api/admin/shop", json=changes)
    assert response.status_code == 422 and response.json() == {"detail": code, "field": field}


def test_free_delivery_zero_switches_the_offer_off(client: TestClient, platform: FakePlatform) -> None:
    sign_up(client)
    assert client.patch("/api/admin/shop", json={"free_delivery_above": 0}).status_code == 200


def test_changing_the_password(client: TestClient, platform: FakePlatform) -> None:
    sign_up(client)
    wrong = client.post("/api/admin/password", json={"current_password": "wrong-one", "new_password": "newer-password"})
    assert wrong.status_code == 401 and wrong.json()["field"] == "current_password"
    short = client.post("/api/admin/password", json={"current_password": "a-good-password", "new_password": "short"})
    assert short.status_code == 422
    assert client.post("/api/admin/password", json={"current_password": "a-good-password", "new_password": "newer-password"}).status_code == 200
    client.post("/api/owner/logout")
    assert log_in(client, password="a-good-password", ip="3.1.1.1").status_code == 401
    assert log_in(client, password="newer-password", ip="3.1.1.2").status_code == 200


# ======================================================================
# 7. The public shop routes find the shop by its Shop ID
# ======================================================================
@pytest.fixture
def two_shops(platform: FakePlatform) -> tuple[dict, dict]:
    """Shop A sells Toor dal, shop B sells Rice; each has its own WhatsApp number and delivery amount."""
    a = platform.create_shop("shop-a", "Shop A", "A", "919111111111", "x", [], free_delivery_above=150)
    b = platform.create_shop("shop-b", "Shop B", "B", "919222222222", "x", [], free_delivery_above=0)
    platform.add_test_product(a["id"], "Toor dal", 140)
    platform.add_test_product(b["id"], "Rice", 80)
    return a, b


ORDER_FORM = {"name": "Rahul Tiwari", "phone": "9876543210", "address": "12 Shanti Nagar, Andheri", "landmark": "", "note": ""}


def test_unknown_shop_ids_get_a_404(client: TestClient, two_shops) -> None:
    for path in ("/api/shops/nobody", "/api/shops/nobody/catalogue"):
        response = client.get(path)
        assert response.status_code == 404 and response.json() == {"detail": "shop_not_found"}
    order = client.post("/api/shops/nobody/orders", json={"items": [{"product_id": 1, "quantity": 1}], **ORDER_FORM})
    assert order.status_code == 404
    assert client.get("/api/shops/ad").status_code == 404  # not even a possible Shop ID


def test_each_shop_shows_only_its_own_products(client: TestClient, two_shops) -> None:
    first = client.get("/api/shops/shop-a/catalogue").json()
    second = client.get("/api/shops/SHOP-B/catalogue").json()  # capitals in the address are fine
    assert [p["name"] for c in first["categories"] for p in c["products"]] == ["Toor dal"]
    assert [p["name"] for c in second["categories"] for p in c["products"]] == ["Rice"]
    assert first["shop"] == {"slug": "shop-a", "name": "Shop A"} and second["shop"]["name"] == "Shop B"
    assert first["free_delivery_above"] == 150 and second["free_delivery_above"] == 0  # a per shop setting now


def test_the_shop_details_are_public_but_not_private_fields(client: TestClient, two_shops) -> None:
    details = client.get("/api/shops/shop-a").json()
    assert details == {"slug": "shop-a", "name": "Shop A", "address": None, "phone": None, "free_delivery_above": 150}


def test_an_order_cannot_contain_a_product_of_another_shop(client: TestClient, platform: FakePlatform, two_shops) -> None:
    rice_of_b = next(p["id"] for p in platform.products.values() if p["name"] == "Rice")
    response = client.post("/api/shops/shop-a/orders", json={"items": [{"product_id": rice_of_b, "quantity": 1}], **ORDER_FORM})
    assert response.status_code == 409
    assert response.json()["changes"][0]["reason"] == "removed"
    assert platform.orders == {}  # nothing was saved


def test_an_order_is_saved_in_the_shop_and_goes_to_its_whatsapp(client: TestClient, platform: FakePlatform, two_shops) -> None:
    a, b = two_shops
    toor = next(p["id"] for p in platform.products.values() if p["name"] == "Toor dal")
    response = client.post("/api/shops/shop-a/orders", json={"items": [{"product_id": toor, "quantity": 2}], **ORDER_FORM})
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 280 and body["whatsapp_url"].startswith("https://wa.me/919111111111?text=")
    assert "Shop A" in body["whatsapp_url"].replace("%20", " ") or "Shop%20A" in body["whatsapp_url"]
    assert platform.orders[body["order_id"]]["shop_id"] == a["id"]
    assert body["delivery"]["free"] is True  # 280 is above shop A's 150
    assert b["whatsapp_number"] not in body["whatsapp_url"]


def test_free_delivery_in_the_answer_follows_the_shop(client: TestClient, platform: FakePlatform, two_shops) -> None:
    rice = next(p["id"] for p in platform.products.values() if p["name"] == "Rice")
    body = client.post("/api/shops/shop-b/orders", json={"items": [{"product_id": rice, "quantity": 1}], **ORDER_FORM}).json()
    assert body["delivery"]["enabled"] is False  # shop B switched the offer off


def test_a_product_with_not_enough_stock_cannot_be_ordered() -> None:
    products = {1: {"id": 1, "name": "Eggs", "price": 8, "unit": "1 piece", "is_available": True, "stock_quantity": 3}}
    lines, total = orders.price_cart([{"product_id": 1, "quantity": 3}], products)
    assert total == 24 and lines[0]["quantity"] == 3
    with pytest.raises(orders.CartChanged) as changed:
        orders.price_cart([{"product_id": 1, "quantity": 4}], products)
    assert changed.value.changes[0]["reason"] == "unavailable"
    products[1]["stock_quantity"] = None  # not counted: any quantity is fine
    assert orders.price_cart([{"product_id": 1, "quantity": 50}], products)[1] == 400


# ======================================================================
# 8. Bills: the link names its shop
# ======================================================================
def test_bill_tokens_carry_the_shop(client: TestClient) -> None:
    token = bill_links.make_bill_token(4, 9, date(2026, 1, 1), date(2026, 1, 31), date(2026, 2, 1))
    assert bill_links.read_bill_token(token)["shop_id"] == 4
    other_shop = bill_links.make_bill_token(5, 9, date(2026, 1, 1), date(2026, 1, 31), date(2026, 2, 1))
    assert other_shop != token


def test_a_public_bill_only_shows_its_own_shop(client: TestClient, platform: FakePlatform) -> None:
    a = make_shop(platform, "shop-a")
    b = make_shop(platform, "shop-b")
    alice = platform.add_test_customer(a["id"], "Alice")
    # A token that says shop B but names Alice (a customer of shop A) finds nothing
    wrong = bill_links.make_bill_token(b["id"], alice["id"], None, date(2026, 1, 31), date(2026, 2, 1))
    assert client.get("/api/public/bill", params={"token": wrong}).status_code == 404
    right = bill_links.make_bill_token(a["id"], alice["id"], None, date(2026, 1, 31), date(2026, 2, 1))
    response = client.get("/api/public/bill", params={"token": right})
    assert response.status_code == 200 and response.json()["customer"]["name"] == "Alice"
    assert response.json()["shop"]["name"] == "Shop-A".title() or response.json()["shop"]["name"] == "Shop-A"


def test_old_bill_links_without_a_shop_belong_to_the_first_shop(client: TestClient, platform: FakePlatform) -> None:
    first = make_shop(platform, shops.FIRST_SHOP_SLUG)
    other = make_shop(platform, "another-shop")
    alice = platform.add_test_customer(first["id"], "Alice")
    old_token = URLSafeTimedSerializer(SESSION_SECRET, salt="hisaabkitaab-public-bill").dumps(
        {"c": alice["id"], "s": None, "e": "2026-01-31", "d": "2026-02-01"}
    )
    assert bill_links.read_bill_token(old_token)["shop_id"] is None
    assert client.get("/api/public/bill", params={"token": old_token}).status_code == 200
    # ... and it can never reach a customer of any other shop
    bob = platform.add_test_customer(other["id"], "Bob")
    old_bob = URLSafeTimedSerializer(SESSION_SECRET, salt="hisaabkitaab-public-bill").dumps(
        {"c": bob["id"], "s": None, "e": "2026-01-31", "d": "2026-02-01"}
    )
    assert client.get("/api/public/bill", params={"token": old_bob}).status_code == 404


def test_the_owner_cannot_open_the_bill_of_another_shops_customer(client: TestClient, platform: FakePlatform) -> None:
    a = make_shop(platform, "shop-a")
    b = make_shop(platform, "shop-b")
    bob = platform.add_test_customer(b["id"], "Bob")
    assert log_in(client, "shop-a").status_code == 200
    assert client.get(f"/api/customers/{bob['id']}/bill").status_code == 404
    assert a["id"] != b["id"]


# ======================================================================
# 9. The AI chat: conversations and tools belong to one shop
# ======================================================================
def test_conversation_names_start_with_the_shop() -> None:
    assert service.thread_key(3, "abc") == "3:abc"
    assert service.thread_key(4, "abc") != service.thread_key(3, "abc")


def test_chat_hands_the_shop_to_the_graph(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: dict = {}

    class FakeGraph:
        def get_state(self, config):
            seen["state_thread"] = config["configurable"]["thread_id"]
            return type("Snapshot", (), {"tasks": []})()

        def invoke(self, payload, config):
            seen["payload"], seen["config"] = payload, config
            return {"reply": "ok"}

    monkeypatch.setattr(service, "get_graph", lambda: FakeGraph())
    result = service.chat(6, "Sharma ko 100 udhaar", "web-1", "en")
    assert result["reply"] == "ok"
    assert seen["payload"]["shop_id"] == 6
    assert seen["config"]["configurable"]["thread_id"] == "6:web-1" == seen["state_thread"]
    assert seen["config"]["configurable"]["shop_id"] == 6


def test_the_chat_route_uses_the_shop_of_the_cookie(client: TestClient, platform: FakePlatform, monkeypatch: pytest.MonkeyPatch) -> None:
    make_shop(platform, "shop-a")
    second = make_shop(platform, "shop-b")
    used: list[tuple[int, str]] = []
    monkeypatch.setattr(api.service, "chat", lambda shop_id, message, thread_id, language="en": used.append((shop_id, thread_id)) or {"reply": "ok", "approval": None, "sent_results": []})
    assert log_in(client, "shop-b").status_code == 200
    client.post("/api/chat", json={"message": "hello", "thread_id": "t1", "shop_id": 1})
    assert used == [(second["id"], "t1")]


def test_the_ledger_tools_read_the_shop_from_the_run_settings(platform: FakePlatform, monkeypatch: pytest.MonkeyPatch) -> None:
    first, second = make_shop(platform, "shop-a"), make_shop(platform, "shop-b")
    platform.add_test_customer(first["id"], "Alice")
    seen: list[int] = []
    monkeypatch.setattr(tools.db, "get_customer_summary", lambda shop_id, name: seen.append(shop_id) or None, raising=False)
    monkeypatch.setattr(tools.db, "get_all_customers", lambda shop_id: [], raising=False)
    config = {"configurable": {"shop_id": second["id"]}}
    answer = tools.get_balance.invoke({"customer_name": "Alice"}, config=config)
    assert seen == [second["id"]]
    assert "No customer named" in answer  # Alice belongs to the other shop


def test_the_model_cannot_choose_the_shop() -> None:
    # The tool schema that the AI sees has no shop and no config argument
    for one_tool in tools.TOOLS:
        assert "shop_id" not in one_tool.args and "config" not in one_tool.args


# ======================================================================
# 10. The shop page and the migration settings
# ======================================================================
def test_every_shop_address_gets_the_shop_page(client: TestClient, tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    (tmp_path / "s").mkdir()
    (tmp_path / "s" / "index.html").write_text("<html>shop page</html>", encoding="utf-8")
    monkeypatch.setattr(api, "FRONTEND_DIR", tmp_path)
    for path in ("/s/sharma-kirana", "/s/sharma-kirana/", "/s/anything-at-all/", "/s/%E0%A4%A6"):
        response = client.get(path)
        assert response.status_code == 200 and "shop page" in response.text, path
        assert response.headers["content-type"].startswith("text/html")


GOOD_LEGACY = {
    "name": "Sharma Kirana Store", "whatsapp_number": "919876543210", "address": "Main Road", "phone": "022 12345678",
    "free_delivery_above": 99, "overdue_days": 30, "password": "the-old-admin-password",
}


def test_the_old_env_settings_become_the_first_shop() -> None:
    profile = migrate_multishop.check_legacy_settings(GOOD_LEGACY)
    assert profile["name"] == "Sharma Kirana Store" and profile["whatsapp_number"] == "919876543210"
    assert profile["phone"] == "022 12345678" and profile["free_delivery_above"] == 99


@pytest.mark.parametrize(
    "changes",
    [{"password": ""}, {"whatsapp_number": ""}, {"whatsapp_number": "12345"}, {"overdue_days": 0}, {"free_delivery_above": -5}],
)
def test_the_migration_stops_before_changing_anything_when_a_setting_is_bad(changes: dict) -> None:
    with pytest.raises(migrate_multishop.MigrationRefused):
        migrate_multishop.check_legacy_settings({**GOOD_LEGACY, **changes})


def test_the_first_shop_id_is_sharma_kirana() -> None:
    assert shops.FIRST_SHOP_SLUG == "sharma-kirana"
    assert shops.slug_problem(shops.FIRST_SHOP_SLUG) is None


def test_login_cookie_secure_flag_only_off_for_local_and_private_hosts():
    """Secure everywhere except localhost and private network addresses (a phone on the same Wi-Fi)."""
    from types import SimpleNamespace

    from app.auth import _use_secure_cookie

    def request_for(host):
        return SimpleNamespace(url=SimpleNamespace(hostname=host))

    for local in ("localhost", "127.0.0.1", "::1", "192.168.1.5", "10.156.251.155", "172.16.0.9", "testserver"):
        assert _use_secure_cookie(request_for(local)) is False, local
    for public in ("hisaabkitaab-vmcz.onrender.com", "8.8.8.8", "example.com"):
        assert _use_secure_cookie(request_for(public)) is True, public
