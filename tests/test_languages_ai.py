# test_languages_ai.py
# Tests for: the free delivery rule, names in other languages (a missing translation shows
# English), search in English, Hinglish, Hindi and Marathi, the AI picture module (prompt style,
# subjects, reading Gemini's answer, error codes) and the script around it, and the shop
# catalogue / admin routes that carry the new fields.
# The database and the internet are replaced by fakes, so nothing real is touched.

import base64
import io

import pytest
from PIL import Image

from app import generate_images, image_ai, shop_api
from app.database import STARTER_CATALOGUE
from app.delivery import delivery_status
from app.prices import pick_name, search_products
from tests.conftest import TEST_SHOP, TEST_SHOP_ID


# ======================================================================
# Free delivery
# ======================================================================
def test_delivery_below_the_amount() -> None:
    status = delivery_status(75, 99)
    assert status == {"enabled": True, "free": False, "remaining": 24, "progress": 75 / 99}


def test_delivery_exactly_at_the_amount_is_free() -> None:
    assert delivery_status(99, 99)["free"] is True and delivery_status(99, 99)["remaining"] == 0
    assert delivery_status(98, 99)["free"] is False and delivery_status(98, 99)["remaining"] == 1


def test_delivery_above_the_amount() -> None:
    status = delivery_status(500, 99)
    assert status["free"] is True and status["remaining"] == 0 and status["progress"] == 1.0


def test_delivery_empty_cart_and_odd_totals() -> None:
    assert delivery_status(0, 99)["remaining"] == 99 and delivery_status(0, 99)["progress"] == 0.0
    assert delivery_status(-5, 99)["remaining"] == 99  # a negative total never gives a head start


def test_delivery_switched_off() -> None:
    assert delivery_status(1000, 0) == {"enabled": False, "free": False, "remaining": 0, "progress": 0.0}
    assert delivery_status(10, -1)["enabled"] is False


def test_delivery_amount_comes_from_one_setting(monkeypatch: pytest.MonkeyPatch, anonymous_client) -> None:
    assert TEST_SHOP["free_delivery_above"] == 99  # the default of a new shop
    monkeypatch.setattr(shop_api.db, "get_catalogue", lambda shop_id: [], raising=False)
    monkeypatch.setattr(shop_api.db, "get_shop_by_slug", lambda slug: {**TEST_SHOP, "free_delivery_above": 149}, raising=False)
    body = anonymous_client.get("/api/shops/test-kirana/catalogue").json()
    assert body["free_delivery_above"] == 149  # the banner, cart and checkout read this one number (a setting of the shop)


# ======================================================================
# Names in other languages
# ======================================================================
def test_name_in_each_language() -> None:
    item = {"name": "Toor dal", "name_hi": "तूर दाल", "name_mr": "तूर डाळ"}
    assert pick_name(item, "en") == "Toor dal"
    assert pick_name(item, "hi") == "तूर दाल"
    assert pick_name(item, "mr") == "तूर डाळ"


def test_missing_translation_shows_english() -> None:
    assert pick_name({"name": "Toor dal"}, "hi") == "Toor dal"
    assert pick_name({"name": "Toor dal", "name_hi": None, "name_mr": "तूर डाळ"}, "hi") == "Toor dal"
    assert pick_name({"name": "Toor dal", "name_hi": "", "name_mr": "   "}, "hi") == "Toor dal"
    assert pick_name({"name": "Toor dal", "name_hi": "", "name_mr": "   "}, "mr") == "Toor dal"


def test_unknown_language_shows_english() -> None:
    assert pick_name({"name": "Toor dal", "name_hi": "तूर दाल"}, "fr") == "Toor dal"
    assert pick_name({"name": "Toor dal", "name_hi": "तूर दाल"}, "") == "Toor dal"


# ======================================================================
# Search in every language
# ======================================================================
def shop() -> list[dict]:
    """A small catalogue with Hindi and Marathi names (some missing)."""
    rows = [
        ("Dal", "दाल", "डाळ", "Toor dal", "तूर दाल", "तूर डाळ"),
        ("Dal", "दाल", "डाळ", "Moong dal", "मूंग दाल", None),
        ("Rice", "चावल", "तांदूळ", "Basmati rice", "बासमती चावल", "बासमती तांदूळ"),
        ("Rice", "चावल", "तांदूळ", "Kolam rice", "कोलम चावल", "कोलम तांदूळ"),
        ("Vegetables", "सब्जी", "भाजीपाला", "Potato", "आलू", "बटाटा"),
        ("Vegetables", "सब्जी", "भाजीपाला", "Onion", "प्याज़", "कांदा"),
        ("Oil and ghee", "तेल और घी", "तेल आणि तूप", "Mustard oil", "सरसों का तेल", "मोहरीचे तेल"),
        ("Biscuits", "बिस्कुट", "बिस्किट", "Glucose biscuits", None, None),  # no translations at all
    ]
    return [
        {"name": name, "name_hi": hi, "name_mr": mr, "category_name": cat, "category_name_hi": cat_hi, "category_name_mr": cat_mr}
        for cat, cat_hi, cat_mr, name, hi, mr in rows
    ]


def found(query: str) -> list[str]:
    """The English names a search returns."""
    return [product["name"] for product in search_products(query, shop())]


@pytest.mark.parametrize("query", ["rice", "chawal", "चावल", "तांदूळ", "tandul", "RICE", "  chawal  "])
def test_rice_is_found_in_every_language(query: str) -> None:
    assert found(query) == ["Basmati rice", "Kolam rice"]


@pytest.mark.parametrize("query", ["dal", "daal", "दाल", "डाळ"])
def test_dal_is_found_in_every_language(query: str) -> None:
    assert found(query) == ["Toor dal", "Moong dal"]


def test_search_by_a_translated_product_name() -> None:
    assert found("बासमती") == ["Basmati rice"]
    assert found("तूर डाळ") == ["Toor dal"]  # the Marathi name
    assert found("तूर दाल") == ["Toor dal"]  # the Hindi name
    assert found("आलू") == ["Potato"] and found("बटाटा") == ["Potato"]
    assert found("कांदा") == ["Onion"]


def test_search_works_whichever_language_the_shop_shows() -> None:
    # A customer may type Hindi while the page is in English, or English while it is in Marathi
    assert found("प्याज़") == ["Onion"] and found("onion") == ["Onion"] and found("pyaz") == ["Onion"]


def test_search_by_category_name_in_any_language() -> None:
    assert found("सब्जी") == ["Potato", "Onion"]
    assert found("भाजीपाला") == ["Potato", "Onion"]
    assert found("vegetables") == ["Potato", "Onion"]


def test_several_words_must_all_match() -> None:
    assert found("basmati chawal") == ["Basmati rice"]
    assert found("बासमती चावल") == ["Basmati rice"]
    assert found("tel sarson") == ["Mustard oil"]


def test_item_without_translations_is_still_found_by_english_words() -> None:
    assert found("biscuit") == ["Glucose biscuits"]
    assert found("बिस्कुट") == ["Glucose biscuits"]  # through its Hindi category name


def test_no_match_and_empty_search() -> None:
    assert found("zzzz") == [] and found("ज्ज्ज") == []
    assert len(found("")) == len(shop())


def test_hindi_letters_with_vowel_signs_stay_whole() -> None:
    # If vowel signs were stripped, "चावल" would turn into "चवल" and stop matching
    assert found("चावल") != [] and found("चवल") == []


# ======================================================================
# The AI picture module
# ======================================================================
def test_every_starter_category_and_product_has_a_written_subject() -> None:
    for category, _emoji, items in STARTER_CATALOGUE:
        assert category in image_ai.CATEGORY_SUBJECTS, category
        for name, _price, _unit in items:
            assert name in image_ai.PRODUCT_SUBJECTS, name


def test_prompt_uses_the_one_style_for_every_item() -> None:
    for subject in list(image_ai.CATEGORY_SUBJECTS.values()) + list(image_ai.PRODUCT_SUBJECTS.values()):
        prompt = image_ai.build_prompt(subject)
        assert prompt.startswith("A clean, bright, flat 3D style illustration of " + subject + ", centered")
        for rule in ("plain very light cream background", "no text, no letters", "no brand names, no logos", "no packaging labels", "square"):
            assert rule in prompt


def test_subjects_never_ask_for_brands_or_packets() -> None:
    for subject in image_ai.PRODUCT_SUBJECTS.values():
        assert "brand" not in subject.lower() and "logo" not in subject.lower()


def test_subject_for_an_item_without_a_written_subject() -> None:
    assert image_ai.subject_for("product", "Toor dal") == image_ai.PRODUCT_SUBJECTS["Toor dal"]
    new = image_ai.subject_for("product", "Poha")
    assert "Poha" in new and "not as a branded packet" in new
    assert "Pickles" in image_ai.subject_for("category", "Pickles")


def png_base64() -> str:
    """A tiny real PNG as base64 text."""
    output = io.BytesIO()
    Image.new("RGB", (8, 8), (200, 120, 20)).save(output, format="PNG")
    return base64.b64encode(output.getvalue()).decode("ascii")


@pytest.mark.parametrize(
    "answer",
    [
        {"steps": [{"type": "model_output", "content": [{"type": "text", "text": "Here you go"}, {"type": "image", "data": "@@"}]}]},
        {"output_image": {"type": "image", "data": "@@"}},
        {"candidates": [{"content": {"parts": [{"inlineData": {"mimeType": "image/png", "data": "@@"}}]}}]},
        {"candidates": [{"content": {"parts": [{"inline_data": {"mime_type": "image/png", "data": "@@"}}]}}]},
    ],
)
def test_the_picture_is_found_in_every_answer_layout(answer: dict) -> None:
    text = png_base64()
    wrapped = str(answer).replace("@@", text)
    import ast

    found_bytes = image_ai.find_image_bytes(ast.literal_eval(wrapped))
    assert found_bytes and Image.open(io.BytesIO(found_bytes)).size == (8, 8)


def test_no_picture_in_the_answer() -> None:
    assert image_ai.find_image_bytes({"steps": [{"type": "model_output", "content": [{"type": "text", "text": "Sorry"}]}]}) is None
    assert image_ai.find_image_bytes({}) is None and image_ai.find_image_bytes("text") is None


class FakeHttp:
    """Looks like a requests response."""

    def __init__(self, status: int, body: dict | None = None, text: str = "", headers: dict | None = None) -> None:
        self.status_code = status
        self.ok = 200 <= status < 300
        self._body = body
        self.text = text or str(body)
        self.headers = headers or {}

    def json(self) -> dict:
        if self._body is None:
            raise ValueError("no json")
        return self._body


def call(monkeypatch: pytest.MonkeyPatch, response: FakeHttp):
    """Runs generate_image with a fake Gemini answer and returns what was sent."""
    sent = {}

    def fake_post(url, headers=None, json=None, timeout=None):
        sent.update(url=url, headers=headers, body=json)
        return response

    monkeypatch.setattr(image_ai.requests, "post", fake_post)
    return sent


def test_the_request_follows_the_documented_format(monkeypatch: pytest.MonkeyPatch) -> None:
    sent = call(monkeypatch, FakeHttp(200, {"output_image": {"type": "image", "data": png_base64()}}))
    picture = image_ai.generate_image("a prompt")
    assert Image.open(io.BytesIO(picture)).size == (8, 8)
    assert sent["url"] == "https://generativelanguage.googleapis.com/v1beta/interactions"
    assert sent["headers"]["x-goog-api-key"] and sent["headers"]["Content-Type"] == "application/json"
    assert sent["body"] == {"model": image_ai.IMAGE_MODEL, "input": "a prompt", "response_format": {"type": "image", "aspect_ratio": "1:1"}}
    assert image_ai.IMAGE_MODEL == "gemini-nano-banana-2.1"


@pytest.mark.parametrize(
    ("response", "code"),
    [
        (FakeHttp(429, text='{"error":{"message":"limit: 0 requests per day on Free Tier"}}'), "no_quota"),
        (FakeHttp(429, text="You exceeded your current quota, please check your plan and billing details"), "no_quota"),
        (FakeHttp(429, text="slow down", headers={"retry-after": "12"}), "rate_limited"),
        (FakeHttp(403, text="no"), "bad_key"),
        (FakeHttp(400, text="bad model"), "bad_request"),
        (FakeHttp(500, text="oops"), "unavailable"),
        (FakeHttp(200, {"steps": []}), "no_image"),
    ],
)
def test_errors_become_short_codes(monkeypatch: pytest.MonkeyPatch, response: FakeHttp, code: str) -> None:
    call(monkeypatch, response)
    with pytest.raises(image_ai.AiImageError) as error:
        image_ai.generate_image("a prompt")
    assert error.value.code == code
    if code == "rate_limited":
        assert error.value.retry_after == 12


# ======================================================================
# The generate_images script (no real Gemini, no real database)
# ======================================================================
def test_draw_waits_and_retries_on_a_rate_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    answers = [image_ai.AiImageError("rate_limited", retry_after=7), image_ai.AiImageError("unavailable"), b"\x89PNG-bytes"]
    waits: list[int] = []

    def fake_generate(prompt: str) -> bytes:
        result = answers.pop(0)
        if isinstance(result, Exception):
            raise result
        return result

    monkeypatch.setattr(image_ai, "generate_image", fake_generate)
    picture = generate_images.draw("prompt", check=False, sleep=waits.append)
    assert picture == (b"\x89PNG-bytes", "image/png")
    assert waits == [7, 30]  # the rate limit asked for 7 seconds, then a server problem waits 15 x 2


def test_draw_gives_up_after_too_many_retries(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(image_ai, "generate_image", lambda prompt: (_ for _ in ()).throw(image_ai.AiImageError("rate_limited")))
    waits: list[int] = []
    assert generate_images.draw("prompt", check=False, sleep=waits.append) is None
    assert len(waits) == generate_images.MAX_RETRIES


def test_free_plan_stops_the_whole_script_with_a_clear_message(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(image_ai, "generate_image", lambda prompt: (_ for _ in ()).throw(image_ai.AiImageError("no_quota")))
    with pytest.raises(generate_images.StopScript) as stop:
        generate_images.draw("prompt", check=False, sleep=lambda seconds: None)
    assert "PAID Gemini plan" in str(stop.value) and "free plan" in str(stop.value)


def test_a_picture_with_text_is_drawn_again(monkeypatch: pytest.MonkeyPatch) -> None:
    drawn = []
    monkeypatch.setattr(image_ai, "generate_image", lambda prompt: drawn.append(1) or b"\x89PNG" + bytes(len(drawn)))
    verdicts = [False, False, True]  # text found twice, then a clean picture
    monkeypatch.setattr(image_ai, "looks_clean", lambda picture, mime="image/png": verdicts.pop(0))
    picture = generate_images.draw("prompt", check=True, sleep=lambda seconds: None)
    assert len(drawn) == 3 and picture[0].endswith(bytes(3))


def test_redraws_are_limited(monkeypatch: pytest.MonkeyPatch) -> None:
    drawn = []
    monkeypatch.setattr(image_ai, "generate_image", lambda prompt: drawn.append(1) or b"\x89PNG")
    monkeypatch.setattr(image_ai, "looks_clean", lambda picture, mime="image/png": False)  # always dirty
    assert generate_images.draw("prompt", check=True, sleep=lambda seconds: None) is not None  # last one is kept
    assert len(drawn) == 1 + generate_images.MAX_REDRAWS


class FakeImageDb:
    """Keeps what the script saves."""

    def __init__(self) -> None:
        self.saved: list[dict] = []
        self.items = {"category": [{"id": 1, "name": "Dal", "category_name": None}], "product": [{"id": 5, "name": "Toor dal", "category_name": "Dal"}]}

    def list_items_for_images(self, shop_id, kind, only_missing=True, item_id=None):
        assert shop_id == TEST_SHOP_ID
        return self.items[kind]

    def attach_image(self, shop_id, kind, item_id, data, content_type, width, height, source, photographer=None, source_url=None, prompt=None):
        self.saved.append({"kind": kind, "id": item_id, "type": content_type, "size": (width, height), "source": source, "prompt": prompt})
        return 1


def png_bytes() -> bytes:
    output = io.BytesIO()
    Image.new("RGB", (1500, 900), (240, 200, 90)).save(output, format="PNG")
    return output.getvalue()


def test_script_saves_a_small_webp_with_the_prompt(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = FakeImageDb()
    monkeypatch.setattr(generate_images, "db", fake)
    monkeypatch.setattr(generate_images.time, "sleep", lambda seconds: None)
    monkeypatch.setattr(image_ai, "generate_image", lambda prompt: png_bytes())
    counts = generate_images.run(TEST_SHOP_ID, ["category", "product"], None, False, None, check=False)
    assert counts == {"added": 2, "failed": 0}
    first, second = fake.saved
    assert (first["kind"], first["source"], first["type"], first["size"]) == ("category", "ai", "image/webp", (600, 360))
    assert first["prompt"] == image_ai.build_prompt(image_ai.CATEGORY_SUBJECTS["Dal"])  # stored, so it can be drawn again
    assert second["prompt"] == image_ai.build_prompt(image_ai.PRODUCT_SUBJECTS["Toor dal"])


def test_script_counts_failures_and_respects_the_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = FakeImageDb()
    monkeypatch.setattr(generate_images, "db", fake)
    monkeypatch.setattr(generate_images.time, "sleep", lambda seconds: None)
    monkeypatch.setattr(image_ai, "generate_image", lambda prompt: (_ for _ in ()).throw(image_ai.AiImageError("no_image")))
    assert generate_images.run(TEST_SHOP_ID, ["category", "product"], None, False, None, check=False) == {"added": 0, "failed": 2}
    assert fake.saved == []
    monkeypatch.setattr(image_ai, "generate_image", lambda prompt: png_bytes())
    assert generate_images.run(TEST_SHOP_ID, ["category", "product"], None, False, 1, check=False) == {"added": 1, "failed": 0}


# ======================================================================
# Routes
# ======================================================================
def test_catalogue_carries_names_in_other_languages(monkeypatch: pytest.MonkeyPatch, anonymous_client) -> None:
    category = {"id": 1, "name": "Dal", "name_hi": "दाल", "name_mr": None, "emoji": "x", "sort_order": 1, "image_id": None, "image_source": None,
                "products": [{"id": 9, "category_id": 1, "name": "Toor dal", "name_hi": "तूर दाल", "name_mr": "तूर डाळ", "price": 140, "unit": "1 kg",
                              "is_available": True, "sort_order": 1, "image_id": 3, "image_source": "ai"}]}
    monkeypatch.setattr(shop_api.db, "get_catalogue", lambda shop_id: [category], raising=False)
    monkeypatch.setattr(shop_api.db, "get_shop_by_slug", lambda slug: dict(TEST_SHOP), raising=False)
    body = anonymous_client.get("/api/shops/test-kirana/catalogue").json()
    product = body["categories"][0]["products"][0]
    assert (product["name_hi"], product["name_mr"], product["image_id"]) == ("तूर दाल", "तूर डाळ", 3)
    assert body["categories"][0]["name_hi"] == "दाल" and body["categories"][0]["name_mr"] is None
    assert "emoji" not in body["categories"][0]  # emojis are no longer sent to the shop


class FakeEditDb:
    """Records the changes the admin routes make."""

    def __init__(self) -> None:
        self.product_changes: list[dict] = []
        self.category_changes: list[dict] = []

    def list_categories(self, shop_id):
        return [{"id": 1, "name": "Dal"}]

    def update_product(self, shop_id, product_id, changes):
        self.product_changes.append(changes)
        return {"id": product_id, "category_id": 1, "name": "Toor dal", **changes}

    def update_category(self, shop_id, category_id, changes):
        self.category_changes.append(changes)
        return {"id": category_id, "name": "Dal", **changes}


def test_admin_can_set_and_clear_translated_names(monkeypatch: pytest.MonkeyPatch, admin_client) -> None:
    fake = FakeEditDb()
    monkeypatch.setattr(shop_api, "db", fake)
    assert admin_client.patch("/api/admin/products/9", json={"name_hi": "  तूर दाल ", "name_mr": "तूर डाळ"}).status_code == 200
    assert fake.product_changes[-1] == {"name_hi": "तूर दाल", "name_mr": "तूर डाळ"}  # trimmed, nothing else touched
    admin_client.patch("/api/admin/products/9", json={"name_hi": ""})
    assert fake.product_changes[-1] == {"name_hi": None}  # an empty box clears the translation
    admin_client.patch("/api/admin/products/9", json={"price": 150})
    assert fake.product_changes[-1] == {"price": 150}  # other edits do not touch the names
    admin_client.patch("/api/admin/categories/1", json={"name": "Dal", "name_hi": "", "name_mr": "डाळ"})
    assert fake.category_changes[-1] == {"name": "Dal", "name_hi": None, "name_mr": "डाळ"}


class FakePhotoDb:
    """Keeps the pictures the AI route saves."""

    def __init__(self) -> None:
        self.saved: list[dict] = []

    def get_product(self, shop_id, product_id):
        return {"id": product_id, "name": "Toor dal"} if product_id == 9 else None

    def list_categories(self, shop_id):
        return [{"id": 1, "name": "Dal"}]

    def attach_image(self, shop_id, kind, item_id, data, content_type, width, height, source, photographer=None, source_url=None, prompt=None):
        self.saved.append({"kind": kind, "id": item_id, "source": source, "prompt": prompt})
        return 42


def test_generate_with_ai_route(monkeypatch: pytest.MonkeyPatch, admin_client) -> None:
    fake = FakePhotoDb()
    monkeypatch.setattr(shop_api, "db", fake)
    monkeypatch.setattr(image_ai, "generate_image", lambda prompt: png_bytes())
    response = admin_client.post("/api/admin/products/9/image/ai")
    assert response.status_code == 200 and response.json() == {"image_id": 42}
    assert fake.saved[0]["source"] == "ai" and "toor dal lentils" in fake.saved[0]["prompt"]
    assert admin_client.post("/api/admin/categories/1/image/ai").status_code == 200
    assert fake.saved[1]["kind"] == "category" and "yellow toor dal lentils" in fake.saved[1]["prompt"]
    assert admin_client.post("/api/admin/products/404/image/ai").status_code == 404


def test_generate_with_ai_route_explains_the_free_plan(monkeypatch: pytest.MonkeyPatch, admin_client) -> None:
    monkeypatch.setattr(shop_api, "db", FakePhotoDb())
    monkeypatch.setattr(image_ai, "generate_image", lambda prompt: (_ for _ in ()).throw(image_ai.AiImageError("no_quota")))
    response = admin_client.post("/api/admin/products/9/image/ai")
    assert response.status_code == 402 and response.json()["detail"] == "ai_no_quota"
    monkeypatch.setattr(image_ai, "generate_image", lambda prompt: (_ for _ in ()).throw(image_ai.AiImageError("rate_limited")))
    assert admin_client.post("/api/admin/products/9/image/ai").status_code == 429


def test_generate_with_ai_needs_login(anonymous_client) -> None:
    assert anonymous_client.post("/api/admin/products/9/image/ai").status_code == 401
    assert anonymous_client.post("/api/admin/categories/1/image/ai").status_code == 401


def test_new_columns_and_the_ai_source_are_added_safely() -> None:
    from app.database import TABLE_STATEMENTS

    text = "\n".join(TABLE_STATEMENTS)
    for column in ("name_hi", "name_mr"):
        assert f"ALTER TABLE products ADD COLUMN IF NOT EXISTS {column}" in text
        assert f"ALTER TABLE categories ADD COLUMN IF NOT EXISTS {column}" in text
    # product_images is created with its prompt column and the 'ai' source (older databases already have them)
    images_table = text[text.index("CREATE TABLE IF NOT EXISTS product_images"):]
    assert "prompt        TEXT" in images_table
    assert "CHECK (source IN ('pexels', 'upload', 'ai'))" in text
    assert "DROP TABLE" not in text and "DROP COLUMN" not in text and "RENAME" not in text.upper()
