# test_static_images.py
# Tests for the pictures that live as files in the website's images folder:
# the file names, the lookup, the 13 category pictures that ship with the project,
# and that the shop catalogue hands the file address to the website.

import io
from pathlib import Path

import pytest
from PIL import Image

from app import shop_api, static_images
from app.config import BASE_DIR
from app.database import STARTER_CATALOGUE
from app.static_images import slugify, static_image_url
from tests.conftest import TEST_SHOP

CATEGORY_FOLDER = BASE_DIR / "frontend" / "public" / "images" / "categories"


@pytest.mark.parametrize(
    ("name", "slug"),
    [("Rice", "rice"), ("Chips and namkeen", "chips-and-namkeen"), ("Soaps and cleaning", "soaps-and-cleaning"),
     ("  Atta & Flour!  ", "atta-flour"), ("Sona Masoori rice", "sona-masoori-rice"), ("", ""), ("!!!", "")],
)
def test_slugify(name: str, slug: str) -> None:
    assert slugify(name) == slug


def test_lookup_finds_only_existing_files(tmp_path: Path) -> None:
    (tmp_path / "categories").mkdir()
    (tmp_path / "products").mkdir()
    (tmp_path / "categories" / "rice.webp").write_bytes(b"x")
    (tmp_path / "products" / "toor-dal.webp").write_bytes(b"x")
    assert static_image_url("category", "Rice", tmp_path) == "/images/categories/rice.webp"
    assert static_image_url("product", "Toor dal", tmp_path) == "/images/products/toor-dal.webp"
    assert static_image_url("category", "Dal", tmp_path) is None  # no such file
    assert static_image_url("product", "Rice", tmp_path) is None  # a category file is not a product file
    assert static_image_url("category", "", tmp_path) is None


def test_the_name_cannot_point_outside_the_images_folder(tmp_path: Path) -> None:
    (tmp_path / "secret.webp").write_bytes(b"x")
    assert static_image_url("category", "../secret", tmp_path) is None  # dots and slashes are removed by slugify
    assert slugify("../../etc/passwd") == "etc-passwd"


def test_every_starter_category_has_a_picture_file() -> None:
    for category, _emoji, _items in STARTER_CATALOGUE:
        assert (CATEGORY_FOLDER / f"{slugify(category)}.webp").is_file(), category


def test_the_shipped_pictures_are_small_webp_files() -> None:
    files = sorted(CATEGORY_FOLDER.glob("*.webp"))
    assert len(files) >= 13
    for path in files:
        data = path.read_bytes()
        assert len(data) < 120 * 1024, path.name
        picture = Image.open(io.BytesIO(data))
        assert picture.format == "WEBP" and max(picture.size) <= 600, path.name


def test_the_sources_are_written_down() -> None:
    text = (CATEGORY_FOLDER.parent / "SOURCES.txt").read_text(encoding="utf-8")
    for category, _emoji, _items in STARTER_CATALOGUE:
        assert f"{slugify(category)}.webp" in text


def test_catalogue_gives_the_file_address(monkeypatch: pytest.MonkeyPatch, anonymous_client, tmp_path: Path) -> None:
    (tmp_path / "categories").mkdir()
    (tmp_path / "categories" / "dal.webp").write_bytes(b"x")
    monkeypatch.setattr(static_images, "IMAGES_DIR", tmp_path)
    category = {"id": 1, "name": "Dal", "name_hi": None, "name_mr": None, "emoji": "", "sort_order": 1, "image_id": None, "image_source": None,
                "products": [{"id": 9, "category_id": 1, "name": "Toor dal", "name_hi": None, "name_mr": None, "price": 140, "unit": "1 kg",
                              "is_available": True, "sort_order": 1, "image_id": None, "image_source": None}]}
    monkeypatch.setattr(shop_api.db, "get_catalogue", lambda shop_id: [category], raising=False)
    monkeypatch.setattr(shop_api.db, "get_shop_by_slug", lambda slug: dict(TEST_SHOP), raising=False)
    body = anonymous_client.get("/api/shops/test-kirana/catalogue").json()
    assert body["categories"][0]["static_image_url"] == "/images/categories/dal.webp"
    assert body["categories"][0]["products"][0]["static_image_url"] is None  # no product file
