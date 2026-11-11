# test_photos_messages.py
# Tests for: photo upload checks and the WebP resize, the Pexels helper (with a fake
# internet), the structured WhatsApp messages (bill, order, reminder), the signed
# public bill link, and the orders per day numbers (Indian dates).
# The database and the internet are replaced by fakes, so nothing real is touched.

import io
from datetime import date, datetime, timedelta, timezone

import pytest
from itsdangerous import URLSafeTimedSerializer
from PIL import Image

from app import api, bill_links, images, messages, pexels, shop_api
from app.billing import build_bill
from app.formatting import IST
from app.stats import orders_per_day, summarize_orders
from tests.conftest import TEST_SHOP, TEST_SHOP_ID


# ======================================================================
# Helpers: make real pictures in memory
# ======================================================================
def make_picture(width: int, height: int, fmt: str = "PNG", mode: str = "RGB", color=(200, 30, 30)) -> bytes:
    """Draws a plain coloured picture and returns it as the bytes of a JPEG, PNG or WebP file."""
    picture = Image.new(mode, (width, height), color)
    output = io.BytesIO()
    picture.save(output, format=fmt)
    return output.getvalue()


# ======================================================================
# 1. Photo upload checks and the WebP resize
# ======================================================================
@pytest.mark.parametrize("content_type", ["image/jpeg", "image/png", "image/webp", "IMAGE/PNG", "image/png; charset=x"])
def test_allowed_types_pass(content_type: str) -> None:
    images.validate_upload(content_type, 1000)


@pytest.mark.parametrize("content_type", ["image/gif", "application/pdf", "text/plain", "image/svg+xml", "", None])
def test_other_types_are_refused(content_type: str | None) -> None:
    with pytest.raises(images.ImageRejected) as refused:
        images.validate_upload(content_type, 1000)
    assert (refused.value.code, refused.value.status) == ("bad_type", 415)


def test_size_limit_is_5_mb() -> None:
    images.validate_upload("image/png", images.MAX_UPLOAD_BYTES)  # exactly 5 MB is fine
    with pytest.raises(images.ImageRejected) as refused:
        images.validate_upload("image/png", images.MAX_UPLOAD_BYTES + 1)
    assert (refused.value.code, refused.value.status) == ("too_large", 413)
    with pytest.raises(images.ImageRejected):
        images.validate_upload("image/png", 0)  # an empty file


def test_big_picture_is_shrunk_to_600_and_becomes_webp() -> None:
    result = images.process_image(make_picture(2400, 1200, "JPEG"))
    assert (result.width, result.height) == (600, 300)  # the shape is kept
    assert result.content_type == "image/webp"
    reopened = Image.open(io.BytesIO(result.data))
    assert reopened.format == "WEBP" and reopened.size == (600, 300)


def test_tall_picture_fits_inside_the_square() -> None:
    result = images.process_image(make_picture(800, 2000))
    assert (result.width, result.height) == (240, 600)


def test_small_picture_is_not_made_bigger() -> None:
    result = images.process_image(make_picture(120, 80))
    assert (result.width, result.height) == (120, 80)


def test_all_three_formats_are_accepted() -> None:
    for fmt in ("JPEG", "PNG", "WEBP"):
        assert images.process_image(make_picture(300, 300, fmt)).data


def test_result_is_small() -> None:
    result = images.process_image(make_picture(3000, 3000, "JPEG"))
    assert len(result.data) < 120 * 1024


def test_transparent_picture_is_put_on_white() -> None:
    clear = make_picture(50, 50, "PNG", mode="RGBA", color=(255, 0, 0, 0))  # fully see-through
    pixel = Image.open(io.BytesIO(images.process_image(clear).data)).convert("RGB").getpixel((10, 10))
    assert min(pixel) > 240  # white, not black


def test_phone_photo_rotation_is_applied() -> None:
    picture = Image.new("RGB", (400, 200), (10, 120, 10))
    exif = Image.Exif()
    exif[274] = 6  # "turn 90 degrees": how phones mark a photo taken upright
    output = io.BytesIO()
    picture.save(output, format="JPEG", exif=exif)
    result = images.process_image(output.getvalue())
    assert (result.width, result.height) == (200, 400)


def test_a_file_that_is_not_a_picture_is_refused() -> None:
    with pytest.raises(images.ImageRejected) as refused:
        images.process_image(b"this is just text, named .png")
    assert (refused.value.code, refused.value.status) == ("corrupt", 422)


def test_a_damaged_picture_is_refused() -> None:
    good = make_picture(200, 200, "PNG")
    with pytest.raises(images.ImageRejected) as refused:
        images.process_image(good[: len(good) // 2])
    assert refused.value.status == 422


def test_other_formats_are_refused_even_if_the_browser_says_png() -> None:
    gif = make_picture(20, 20, "GIF", mode="P", color=1)
    with pytest.raises(images.ImageRejected) as refused:
        images.process_image(gif)
    assert refused.value.code == "bad_type"


def test_too_big_bytes_are_refused() -> None:
    with pytest.raises(images.ImageRejected) as refused:
        images.process_image(b"x" * (images.MAX_UPLOAD_BYTES + 1))
    assert refused.value.code == "too_large"


# ----- the upload routes (database replaced by a fake) -----
class FakePhotoDb:
    """Keeps photos in memory instead of PostgreSQL."""

    def __init__(self) -> None:
        self.saved: list[dict] = []
        self.removed: list[tuple] = []
        self.missing = False

    def attach_image(self, shop_id, kind, item_id, data, content_type, width, height, source, photographer=None, source_url=None, prompt=None):
        if self.missing:
            return None
        self.saved.append(
            {"shop_id": shop_id, "kind": kind, "id": item_id, "data": data, "type": content_type, "size": (width, height),
             "source": source, "photographer": photographer, "url": source_url}
        )
        return 77

    def remove_image(self, shop_id, kind, item_id):
        assert shop_id == TEST_SHOP_ID
        self.removed.append((kind, item_id))
        return not self.missing

    def get_image(self, image_id):
        return {"data": b"RIFFwebp", "content_type": "image/webp", "created_at": None} if image_id == 5 else None


@pytest.fixture
def photo_db(monkeypatch: pytest.MonkeyPatch) -> FakePhotoDb:
    fake = FakePhotoDb()
    monkeypatch.setattr(shop_api, "db", fake)
    return fake


def upload(client, content: bytes, content_type: str = "image/png", path: str = "/api/admin/products/3/image"):
    """Posts a file the way the admin page does."""
    return client.post(path, files={"file": ("photo", content, content_type)})


def test_upload_saves_a_small_webp(photo_db: FakePhotoDb, admin_client) -> None:
    response = upload(admin_client, make_picture(1600, 1600, "JPEG"), "image/jpeg")
    assert response.status_code == 200 and response.json() == {"image_id": 77}
    saved = photo_db.saved[0]
    assert (saved["kind"], saved["id"], saved["source"], saved["type"]) == ("product", 3, "upload", "image/webp")
    assert saved["size"] == (600, 600) and Image.open(io.BytesIO(saved["data"])).format == "WEBP"


def test_category_upload(photo_db: FakePhotoDb, admin_client) -> None:
    response = upload(admin_client, make_picture(100, 100), path="/api/admin/categories/9/image")
    assert response.status_code == 200 and photo_db.saved[0]["kind"] == "category"


def test_upload_refuses_the_wrong_type(photo_db: FakePhotoDb, admin_client) -> None:
    assert upload(admin_client, b"GIF89a....", "image/gif").status_code == 415
    assert upload(admin_client, b"not a picture", "image/png").status_code == 422
    assert photo_db.saved == []


def test_upload_refuses_a_file_over_5_mb(photo_db: FakePhotoDb, admin_client) -> None:
    response = upload(admin_client, b"x" * (images.MAX_UPLOAD_BYTES + 200_000))
    assert response.status_code == 413 and response.json()["detail"] == "too_large"
    assert photo_db.saved == []


def test_upload_needs_login(photo_db: FakePhotoDb, anonymous_client) -> None:
    assert upload(anonymous_client, make_picture(50, 50)).status_code == 401
    assert anonymous_client.delete("/api/admin/products/3/image").status_code == 401
    assert photo_db.saved == []


def test_upload_for_a_missing_product_is_404(photo_db: FakePhotoDb, admin_client) -> None:
    photo_db.missing = True
    assert upload(admin_client, make_picture(50, 50)).status_code == 404


def test_remove_photo(photo_db: FakePhotoDb, admin_client) -> None:
    assert admin_client.delete("/api/admin/products/3/image").status_code == 200
    assert admin_client.delete("/api/admin/categories/2/image").status_code == 200
    assert photo_db.removed == [("product", 3), ("category", 2)]


def test_public_image_has_long_cache_headers_and_etag(photo_db: FakePhotoDb, anonymous_client) -> None:
    response = anonymous_client.get("/api/images/5")
    assert response.status_code == 200 and response.headers["content-type"] == "image/webp"
    assert "max-age=2592000" in response.headers["cache-control"]  # 30 days
    assert response.headers["cache-control"].startswith("public")
    etag = response.headers["etag"]
    again = anonymous_client.get("/api/images/5", headers={"If-None-Match": etag})
    assert again.status_code == 304 and again.content == b""
    assert anonymous_client.get("/api/images/999").status_code == 404


# ----- Pexels (fake internet) -----
class FakeResponse:
    """Looks like a requests response."""

    def __init__(self, status: int = 200, body: dict | None = None, raw: bytes = b"") -> None:
        self.status_code = status
        self.ok = 200 <= status < 300
        self._body = body or {}
        self.raw = io.BytesIO(raw)

    def json(self) -> dict:
        return self._body


PHOTO = {
    "id": 4242, "url": "https://www.pexels.com/photo/4242/", "photographer": "Asha Rao", "alt": "A bowl of lentils",
    "width": 4000, "height": 3000, "src": {"medium": "https://images.pexels.com/m.jpg", "large": "https://images.pexels.com/l.jpg"},
}


def test_pexels_search_uses_the_documented_call(monkeypatch: pytest.MonkeyPatch) -> None:
    seen = {}

    def fake_get(url, params=None, headers=None, timeout=None, stream=False):
        seen.update(url=url, params=params, headers=headers)
        return FakeResponse(200, {"photos": [PHOTO]})

    monkeypatch.setattr(pexels, "PEXELS_API_KEY", "secret-key")
    monkeypatch.setattr(pexels.requests, "get", fake_get)
    found = pexels.search_photos("toor dal", per_page=9, orientation="square")
    assert seen["url"] == "https://api.pexels.com/v1/search"
    assert seen["headers"] == {"Authorization": "secret-key"}  # the key alone, no "Bearer"
    assert seen["params"] == {"query": "toor dal", "per_page": 9, "orientation": "square"}
    assert found == [{
        "id": 4242, "url": PHOTO["url"], "photographer": "Asha Rao", "alt": "A bowl of lentils", "width": 4000,
        "height": 3000, "thumb": "https://images.pexels.com/m.jpg", "large": "https://images.pexels.com/l.jpg",
    }]


@pytest.mark.parametrize(("status", "code"), [(401, "bad_key"), (429, "rate_limited"), (404, "not_found"), (500, "unavailable")])
def test_pexels_errors_become_short_codes(monkeypatch: pytest.MonkeyPatch, status: int, code: str) -> None:
    monkeypatch.setattr(pexels, "PEXELS_API_KEY", "k")
    monkeypatch.setattr(pexels.requests, "get", lambda *a, **k: FakeResponse(status))
    with pytest.raises(pexels.PexelsError) as error:
        pexels.search_photos("rice")
    assert error.value.code == code


def test_pexels_without_a_key_does_not_call_the_internet(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(pexels, "PEXELS_API_KEY", None)
    monkeypatch.setattr(pexels.requests, "get", lambda *a, **k: pytest.fail("must not call Pexels"))
    with pytest.raises(pexels.PexelsNotConfigured):
        pexels.search_photos("rice")


def test_pexels_download_only_from_the_pexels_picture_host(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(pexels.requests, "get", lambda *a, **k: pytest.fail("must not download"))
    for bad in ["https://evil.example.com/a.jpg", "http://images.pexels.com/a.jpg", "https://images.pexels.com.evil.com/a.jpg", ""]:
        with pytest.raises(pexels.PexelsError):
            pexels.download_photo({"large": bad})


def test_find_free_photo_route_without_key(monkeypatch: pytest.MonkeyPatch, admin_client) -> None:
    monkeypatch.setattr(pexels, "PEXELS_API_KEY", None)
    response = admin_client.get("/api/admin/photos/search", params={"q": "toor dal"})
    assert response.status_code == 503 and response.json()["detail"] == "pexels_not_configured"


def test_find_free_photo_route_lists_options(monkeypatch: pytest.MonkeyPatch, admin_client) -> None:
    monkeypatch.setattr(pexels, "PEXELS_API_KEY", "k")
    monkeypatch.setattr(pexels.requests, "get", lambda *a, **k: FakeResponse(200, {"photos": [PHOTO] * 4}))
    body = admin_client.get("/api/admin/photos/search", params={"q": "toor dal"}).json()
    assert len(body["photos"]) == 4
    assert body["photos"][0] == {"id": 4242, "thumb": "https://images.pexels.com/m.jpg", "photographer": "Asha Rao", "url": PHOTO["url"]}


def test_choosing_a_pexels_photo_saves_it_with_the_credit(monkeypatch: pytest.MonkeyPatch, photo_db: FakePhotoDb, admin_client) -> None:
    monkeypatch.setattr(pexels, "PEXELS_API_KEY", "k")
    monkeypatch.setattr(pexels, "get_photo", lambda photo_id: {**PHOTO, "thumb": "", "large": "https://images.pexels.com/l.jpg"})
    monkeypatch.setattr(pexels, "download_photo", lambda photo: make_picture(1500, 1000, "JPEG"))
    response = admin_client.post("/api/admin/products/3/image/pexels", json={"photo_id": 4242})
    assert response.status_code == 200
    saved = photo_db.saved[0]
    assert (saved["source"], saved["photographer"], saved["url"]) == ("pexels", "Asha Rao", PHOTO["url"])
    assert saved["size"] == (600, 400)


def test_fetch_script_skips_brand_photos() -> None:
    from app.fetch_images import choose_photo, search_term

    photos = [{"id": 1, "alt": "Brand logo on a sign"}, {"id": 2, "alt": "Lentils in a bowl"}, {"id": 3, "alt": "More lentils"}]
    assert choose_photo(photos)["id"] == 2
    assert choose_photo([{"id": 1, "alt": "Store billboard advert"}]) is None
    assert search_term("product", "Toor dal") == "toor dal pigeon peas lentils bowl"
    assert search_term("product", "Some new item") == "Some new item"  # unknown names are searched as they are


# ======================================================================
# 2. The bill message
# ======================================================================
SHOP = {"name": "Sharma Kirana Store", "address": None, "phone": None}
CUSTOMER = {"id": 12, "name": "Rahul Tiwari", "phone": "919876543210", "address": None}


def at(day: int, month: int = 11, hour: int = 12) -> datetime:
    """A moment in Nov 2026 (Indian time)."""
    return datetime(2026, month, day, hour, 0, tzinfo=IST)


def txn(kind: str, amount: int, when: datetime, items: str = "") -> dict:
    """A transaction the way the database returns it."""
    return {"type": kind, "amount": amount, "items": items, "created_at": when}


def make_bill(transactions: list[dict], previous: int = 0, start=None, end=None) -> dict:
    """A bill for Rahul, made on 11 Nov 2026."""
    return build_bill(SHOP, CUSTOMER, transactions, previous, start, end, date(2026, 11, 11))


EXPECTED_BILL = """*Sharma Kirana Store*
Bill No: HK-12-20261111
Customer: Rahul Tiwari
Period: 1 Nov 2026 to 11 Nov 2026

*Purchases*
9 Nov: Toor dal 2 kg, Basmati rice 1 kg = Rs. 365
10 Nov: Masala chips x3 = Rs. 30

*Payments*
10 Nov: Rs. 200

Previous balance: Rs. 0
Total purchases: Rs. 395
Total paid: Rs. 200
*Balance due: Rs. 195*

View full bill: https://shop.example.com/bill/?t=abc
Thank you for shopping with us."""


def test_bill_message_has_the_agreed_structure() -> None:
    bill = make_bill(
        [
            txn("credit", 300, at(9, hour=9), "Toor dal 2 kg"),
            txn("credit", 65, at(9, hour=15), "Basmati rice 1 kg"),
            txn("credit", 30, at(10), "Masala chips x3"),
            txn("payment", 200, at(10, hour=18)),
        ],
        start=date(2026, 11, 1), end=date(2026, 11, 11),
    )
    assert messages.bill_message(bill, "https://shop.example.com/bill/?t=abc") == EXPECTED_BILL


def test_bill_message_leaves_out_empty_sections_and_link() -> None:
    bill = make_bill([txn("credit", 50, at(5), "")], start=date(2026, 11, 1), end=date(2026, 11, 11))
    text = messages.bill_message(bill, None)
    assert "*Payments*" not in text and "View full bill" not in text
    assert "5 Nov: Rs. 50" in text  # a day with only an amount, no items
    assert text.endswith("*Balance due: Rs. 50*\n\nThank you for shopping with us.")


def test_bill_message_shows_a_credit_balance() -> None:
    bill = make_bill([txn("payment", 300, at(9))], previous=0)
    assert "*Balance due: -Rs. 300*" in messages.bill_message(bill, None)


def many_days(count: int) -> dict:
    """A bill with one purchase on each of `count` different days (July onwards, Rs. 10 + the day number)."""
    start = datetime(2026, 7, 1, 12, 0, tzinfo=IST)
    return make_bill([txn("credit", 10 + n, start + timedelta(days=n), f"item{n + 1}") for n in range(count)])


def test_15_days_are_all_listed() -> None:
    text = messages.bill_message(many_days(15), "https://x/bill/?t=1")
    assert text.count("item") == 15 and "more days" not in text


def test_more_than_15_days_lists_the_latest_10_and_counts_the_rest() -> None:
    text = messages.bill_message(many_days(25), "https://x/bill/?t=1")
    assert text.count(" = Rs. ") == 10
    assert "item25" in text and "item16" in text  # the latest 10 days
    assert "item15" not in text and "item1:" not in text and "item1 " not in text.replace("item10", "")
    assert "and 15 more days, see full bill" in text
    # The totals still count every day, not only the listed ones
    assert f"Total purchases: Rs. {sum(10 + n for n in range(25))}" in text


def test_long_bill_link_stays_short() -> None:
    long_bill = many_days(400)  # a customer with more than a year of entries
    text = messages.bill_message(long_bill, "https://shop.example.com/bill/?t=" + "x" * 150)
    assert len(text) < 1500 and "and 390 more days" in text


def test_bill_message_in_hindi_keeps_the_structure() -> None:
    text = messages.bill_message(make_bill([txn("credit", 50, at(5), "dal")]), "https://x/", "hi")
    assert text.splitlines()[0] == "*Sharma Kirana Store*" and "*बाकी रकम: Rs. 50*" in text and "Rs." in text


# ======================================================================
# 3. The signed public bill link
# ======================================================================
def test_a_fresh_token_works() -> None:
    token = bill_links.make_bill_token(7, 12, date(2026, 11, 1), date(2026, 11, 11), date(2026, 11, 11))
    assert bill_links.read_bill_token(token) == {
        "shop_id": 7, "customer_id": 12, "start": date(2026, 11, 1), "end": date(2026, 11, 11), "bill_date": date(2026, 11, 11),
    }
    all_time = bill_links.make_bill_token(7, 12, None, date(2026, 11, 11), date(2026, 11, 11))
    assert bill_links.read_bill_token(all_time)["start"] is None


def test_an_edited_token_is_refused() -> None:
    token = bill_links.make_bill_token(7, 12, None, date(2026, 11, 11), date(2026, 11, 11))
    for index in (0, len(token) // 2, len(token) - 1):
        flipped = token[:index] + ("A" if token[index] != "A" else "B") + token[index + 1:]
        assert bill_links.read_bill_token(flipped) is None
    assert bill_links.read_bill_token(token + "x") is None
    assert bill_links.read_bill_token(token[:-5]) is None
    for junk in ["", None, "abc", "a.b.c", "!!!"]:
        assert bill_links.read_bill_token(junk) is None


def test_a_token_signed_with_another_secret_is_refused() -> None:
    other = URLSafeTimedSerializer("another-secret-0123456789", salt="hisaabkitaab-public-bill")
    forged = other.dumps({"c": 13, "s": None, "e": "2026-11-11", "d": "2026-11-11"})
    assert bill_links.read_bill_token(forged) is None


def test_the_login_cookie_is_not_a_bill_token() -> None:
    from app import auth

    assert bill_links.read_bill_token(auth.make_session_token(7)) is None


def test_an_expired_token_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    token = bill_links.make_bill_token(7, 12, None, date(2026, 11, 11), date(2026, 11, 11))
    assert bill_links.LINK_DAYS == 30
    assert bill_links.read_bill_token(token) is not None
    monkeypatch.setattr(bill_links, "LINK_SECONDS", -1)  # as if 30 days had passed
    assert bill_links.read_bill_token(token) is None


class FakeBillDb:
    """Two customers with their own entries. Records which customer was asked for."""

    def __init__(self) -> None:
        self.asked: list[tuple] = []
        self.customers = {
            12: {"id": 12, "name": "Rahul Tiwari", "phone": "919876543210", "address": None},
            13: {"id": 13, "name": "Secret Other Customer", "phone": "919111111111", "address": None},
        }

    def get_shop(self, shop_id):
        return dict(TEST_SHOP) if shop_id == TEST_SHOP_ID else None

    def get_bill_data(self, shop_id, customer_id, start, end):
        self.asked.append((customer_id, start, end))
        assert shop_id == TEST_SHOP_ID
        if customer_id not in self.customers:
            return None
        rows = [txn("credit", 120 if customer_id == 12 else 999, at(9), "tea")]
        return {"customer": self.customers[customer_id], "previous_balance": 0, "transactions": rows}


@pytest.fixture
def bill_db(monkeypatch: pytest.MonkeyPatch) -> FakeBillDb:
    fake = FakeBillDb()
    monkeypatch.setattr(api, "db", fake)
    return fake


def test_the_bill_route_gives_a_link_and_ready_text(bill_db: FakeBillDb, admin_client) -> None:
    body = admin_client.get("/api/customers/12/bill?start=2026-11-01&end=2026-11-11", headers={"Origin": "https://shop.example.com"}).json()
    share = body["share"]
    assert share["url"].startswith("https://shop.example.com/bill/?t=")
    assert "View full bill: " + share["url"] in share["text"]
    assert share["whatsapp_url"].startswith("https://wa.me/919876543210?text=")
    assert "*Balance due: Rs. 120*" in share["text"]
    # The token inside the link says exactly this customer and these dates
    claims = bill_links.read_bill_token(share["url"].split("?t=")[1])
    assert (claims["shop_id"], claims["customer_id"], claims["start"], claims["end"]) == (
        TEST_SHOP_ID, 12, date(2026, 11, 1), date(2026, 11, 11),
    )


def test_no_phone_means_no_whatsapp_link(bill_db: FakeBillDb, admin_client) -> None:
    bill_db.customers[12]["phone"] = None
    assert admin_client.get("/api/customers/12/bill").json()["share"]["whatsapp_url"] is None


def test_the_public_bill_needs_no_login_and_shows_only_that_bill(bill_db: FakeBillDb, admin_client, anonymous_client) -> None:
    link = admin_client.get("/api/customers/12/bill").json()["share"]["url"]
    token = link.split("?t=")[1]
    from fastapi.testclient import TestClient

    public = TestClient(api.app, base_url="http://localhost")  # a private window: no cookie at all
    response = public.get("/api/public/bill", params={"token": token})
    assert response.status_code == 200
    body = response.json()
    assert body["customer"]["name"] == "Rahul Tiwari" and body["summary"]["balance_due"] == 120
    assert "Secret Other Customer" not in response.text and "999" not in response.text
    assert bill_db.asked[-1][0] == 12
    # The read only link does not open anything else
    assert public.get("/api/customers").status_code == 401
    assert public.get("/api/customers/13/bill").status_code == 401


def test_a_changed_token_cannot_reach_another_customer(bill_db: FakeBillDb, anonymous_client) -> None:
    token = bill_links.make_bill_token(7, 12, None, date(2026, 11, 11), date(2026, 11, 11))
    # Someone edits the customer number inside the signed text
    forged = token.replace(token.split(".")[0], URLSafeTimedSerializer("x", salt="s").dumps({"c": 13}).split(".")[0])
    for bad in (forged, token[:-1] + ("A" if token[-1] != "A" else "B")):
        assert anonymous_client.get("/api/public/bill", params={"token": bad}).status_code == 404
    assert anonymous_client.get("/api/public/bill", params={"token": "13"}).status_code == 404
    assert anonymous_client.get("/api/public/bill").status_code == 422  # no token at all
    assert all(call[0] == 12 for call in bill_db.asked) or bill_db.asked == []


def test_the_public_bill_keeps_its_own_dates(bill_db: FakeBillDb, anonymous_client) -> None:
    token = bill_links.make_bill_token(7, 12, date(2026, 11, 1), date(2026, 11, 10), date(2026, 11, 10))
    body = anonymous_client.get("/api/public/bill", params={"token": token}).json()
    assert bill_db.asked[-1] == (12, date(2026, 11, 1), date(2026, 11, 10))
    assert body["bill_number"] == "HK-12-20261110" and body["range"] == {"start": "2026-11-01", "end": "2026-11-10", "all_time": False}


# ======================================================================
# 4. Orders per day (Indian dates)
# ======================================================================
def at_utc(year: int, month: int, day: int, hour: int, minute: int = 0) -> datetime:
    """A moment in UTC, the way the database may hand it over."""
    return datetime(year, month, day, hour, minute, tzinfo=timezone.utc)


def test_orders_are_counted_on_the_indian_day() -> None:
    orders = [
        {"created_at": at_utc(2026, 11, 11, 18, 0), "total": 100},   # 11 Nov 11:30 pm in India
        {"created_at": at_utc(2026, 11, 11, 19, 0), "total": 250},   # 12 Nov 12:30 am in India, still 11 Nov in UTC
        {"created_at": at_utc(2026, 11, 12, 3, 0), "total": 50},     # 12 Nov 8:30 am in India
    ]
    series = orders_per_day(orders, 7, date(2026, 11, 12))
    by_date = {point["date"]: point for point in series}
    assert by_date["2026-11-11"] == {"date": "2026-11-11", "orders": 1, "value": 100}
    assert by_date["2026-11-12"] == {"date": "2026-11-12", "orders": 2, "value": 300}  # a UTC grouping would say 1 and 3


def test_orders_per_day_has_no_gaps_and_is_oldest_first() -> None:
    series = orders_per_day([{"created_at": at_utc(2026, 11, 9, 6), "total": 80}], 7, date(2026, 11, 11))
    assert [p["date"] for p in series] == ["2026-11-05", "2026-11-06", "2026-11-07", "2026-11-08", "2026-11-09", "2026-11-10", "2026-11-11"]
    assert [p["orders"] for p in series] == [0, 0, 0, 0, 1, 0, 0]
    assert sum(p["value"] for p in series) == 80


def test_orders_outside_the_range_are_ignored() -> None:
    old = {"created_at": at_utc(2026, 10, 1, 6), "total": 999}
    series = orders_per_day([old], 7, date(2026, 11, 11))
    assert sum(p["orders"] for p in series) == 0


def test_order_summary_cards() -> None:
    series = [{"date": "d1", "orders": 2, "value": 300}, {"date": "d2", "orders": 1, "value": 150}, {"date": "d3", "orders": 0, "value": 0}]
    assert summarize_orders(series, 4) == {"orders": 3, "total_value": 450, "average_value": 150, "new_orders": 4}
    assert summarize_orders([{"date": "d", "orders": 0, "value": 0}], 0)["average_value"] == 0  # no division by zero


def test_orders_stats_route(monkeypatch: pytest.MonkeyPatch, admin_client) -> None:
    from app.formatting import now_ist

    now = now_ist()
    fake_rows = [{"created_at": now, "total": 395}, {"created_at": now - timedelta(days=1), "total": 105}]
    monkeypatch.setattr(api.db, "get_recent_order_totals", lambda shop_id, days: fake_rows, raising=False)
    monkeypatch.setattr(api.db, "count_orders_by_status", lambda shop_id: {"new": 2, "delivered": 5}, raising=False)
    body = admin_client.get("/api/admin/stats/orders?days=7").json()
    assert len(body["series"]) == 7 and body["series"][-1]["orders"] == 1 and body["series"][-1]["value"] == 395
    assert body["summary"] == {"orders": 2, "total_value": 500, "average_value": 250, "new_orders": 2}
    from fastapi.testclient import TestClient

    # a second browser with no cookie
    assert TestClient(api.app, base_url="http://localhost").get("/api/admin/stats/orders").status_code == 401


# ======================================================================
# 5. The order message and the reminder message
# ======================================================================
def test_order_message_is_structured() -> None:
    lines = [
        {"product_name": "Toor dal", "unit": "1 kg", "quantity": 2, "line_total": 280},
        {"product_name": "Masala chips", "unit": "1 pack", "quantity": 3, "line_total": 30},
    ]
    text = messages.order_message("Sharma Kirana Store", 23, "Rahul Tiwari", "919876543210", lines, 310, "12, Shanti Nagar", "Near the temple", "After 6 PM")
    assert text == (
        "*Sharma Kirana Store*\n*Order #23*\n\n"
        "1. Toor dal (1 kg) x 2 = Rs. 280\n2. Masala chips (1 pack) x 3 = Rs. 30\n\n"
        "*Total: Rs. 310*\n\n"
        "Name: Rahul Tiwari\nPhone: 9876543210\nAddress: 12, Shanti Nagar\nLandmark: Near the temple\nNote: After 6 PM"
    )


def test_order_message_bold_markers_are_balanced() -> None:
    text = messages.order_message("Shop", 1, "A B", "9876543210", [{"product_name": "X", "unit": "1 kg", "quantity": 1, "line_total": 5}], 5, "Addr 1", None, None)
    assert all(line.count("*") in (0, 2) for line in text.splitlines())


def test_reminder_message_has_the_bold_balance() -> None:
    text = messages.reminder_message("Sharma Kirana Store", "Namaste Rahul ji, a gentle reminder. Thank you!", 1240, date(2026, 10, 12))
    assert text == (
        "*Sharma Kirana Store*\nNamaste Rahul ji, a gentle reminder. Thank you!\n\n"
        "*Balance due: Rs. 1,240*\nLast payment: 12 Oct 2026"
    )
    assert messages.reminder_message("S", "Hi", 50, None).endswith("Last payment: No payment yet")


def test_no_dashes_in_any_message_text() -> None:
    sample = messages.bill_message(make_bill([txn("credit", 50, at(5), "dal")]), "https://x/") + messages.reminder_message("S", "Hi", 5, None)
    assert "\u2014" not in sample and "\u2013" not in sample
    for language in messages.LABELS.values():
        assert all("\u2014" not in text and "\u2013" not in text for text in language.values())
