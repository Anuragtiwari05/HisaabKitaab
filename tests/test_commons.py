# test_commons.py
# Tests for the free picture search on Wikimedia Commons: which licences are accepted, which
# results are skipped, how the author text is cleaned, how a picture is chosen (with a fake
# internet and a fake picture check), and that credits and files are written.
# Nothing real is contacted and no real file is touched.

import io
import json
from pathlib import Path

import pytest
from PIL import Image

from app import commons_images as commons
from app.database import STARTER_CATALOGUE
from app.image_ai import PRODUCT_SUBJECTS


# ======================================================================
# Licences
# ======================================================================
@pytest.mark.parametrize("name", ["CC0", "CC0 1.0", "Public domain", "PD-self", "CC BY 2.0", "CC BY 4.0", "CC BY-SA 3.0", "CC BY-SA 4.0"])
def test_free_licences_are_accepted(name: str) -> None:
    assert commons.license_is_allowed(name)


@pytest.mark.parametrize(
    "name",
    ["CC BY-NC 4.0", "CC BY-NC-SA 3.0", "CC BY-ND 2.0", "CC BY-NC-ND 4.0", "GFDL", "Fair use", "All rights reserved", "", None],
)
def test_other_licences_are_refused(name: str | None) -> None:
    assert not commons.license_is_allowed(name)


def test_author_text_is_cleaned() -> None:
    assert commons.plain_text('<a href="//x">Jane &amp; Co</a>') == "Jane & Co"
    assert commons.plain_text("  Plain   Name ") == "Plain Name"
    assert commons.plain_text(None) == ""


# ======================================================================
# Search results (fake Commons answer)
# ======================================================================
def page(index: int, title: str, width: int = 4000, mime: str = "image/jpeg", licence: str = "CC BY-SA 4.0", artist: str = "<b>Asha</b>") -> dict:
    """One page of a Commons answer."""
    return {
        "index": index, "title": title,
        "imageinfo": [{
            "width": width, "height": 3000, "mime": mime, "thumburl": f"https://upload.wikimedia.org/t/{index}.jpg",
            "descriptionurl": f"https://commons.wikimedia.org/wiki/{title}",
            "extmetadata": {"LicenseShortName": {"value": licence}, "LicenseUrl": {"value": "https://creativecommons.org/x"}, "Artist": {"value": artist}},
        }],
    }


class FakeResponse:
    """Looks like a requests response."""

    def __init__(self, body: dict | None = None, content: bytes = b"") -> None:
        self._body = body or {}
        self.content = content

    def raise_for_status(self) -> None:
        return None

    def json(self) -> dict:
        return self._body


def fake_search(monkeypatch: pytest.MonkeyPatch, pages: list[dict]) -> dict:
    """Makes the search return these pages, and records what was asked."""
    sent: dict = {}

    def fake_get(url, params=None, headers=None, timeout=None):
        sent.update(url=url, params=params, headers=headers)
        return FakeResponse({"query": {"pages": {str(p["index"]): p for p in pages}}})

    monkeypatch.setattr(commons.requests, "get", fake_get)
    return sent


def test_search_keeps_only_usable_results(monkeypatch: pytest.MonkeyPatch) -> None:
    sent = fake_search(monkeypatch, [
        page(1, "File:Masoor dal logo.jpg"),                       # a logo
        page(2, "File:Masoor dal field.jpg"),                      # a field, not the food
        page(3, "File:Masoor dal small.jpg", width=300),           # too small
        page(4, "File:Masoor dal.svg", mime="image/svg+xml"),      # not a photo
        page(5, "File:Masoor dal NC.jpg", licence="CC BY-NC 4.0"), # not free enough
        page(6, "File:Masoor dal bowl.jpg"),                       # good
        page(7, "File:Red lentils.jpg", licence="CC0", artist="Fumikas"),  # good
    ])
    found = commons.search_candidates("masoor dal")
    assert [c["title"] for c in found] == ["File:Masoor dal bowl.jpg", "File:Red lentils.jpg"]
    assert found[1]["license"] == "CC0" and found[1]["author"] == "Fumikas"
    assert found[0]["author"] == "Asha" and found[0]["thumb_url"].endswith("/6.jpg")
    assert sent["url"] == "https://commons.wikimedia.org/w/api.php"
    assert "HisaabKitaab" in sent["headers"]["User-Agent"]  # Wikimedia wants a User-Agent that says who we are
    assert sent["params"]["iiurlwidth"] == 600 and sent["params"]["gsrnamespace"] == 6


def test_results_keep_the_commons_order(monkeypatch: pytest.MonkeyPatch) -> None:
    fake_search(monkeypatch, [page(3, "File:C.jpg"), page(1, "File:A.jpg"), page(2, "File:B.jpg")])
    assert [c["title"] for c in commons.search_candidates("x")] == ["File:A.jpg", "File:B.jpg", "File:C.jpg"]


def test_no_results(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(commons.requests, "get", lambda *a, **k: FakeResponse({}))
    assert commons.search_candidates("zzz") == []


# ======================================================================
# Choosing a picture
# ======================================================================
def candidate(title: str) -> dict:
    return {"title": title, "thumb_url": f"https://u/{title}", "width": 1000, "height": 800, "license": "CC BY-SA 4.0",
            "license_url": "https://cc", "author": "Asha", "page_url": f"https://c/{title}"}


@pytest.fixture
def no_waiting(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(commons.time, "sleep", lambda seconds: None)


def test_first_picture_that_passes_the_check_is_used(monkeypatch: pytest.MonkeyPatch, no_waiting) -> None:
    monkeypatch.setattr(commons, "search_candidates", lambda query: [candidate("File:a.jpg"), candidate("File:b.jpg"), candidate("File:c.jpg")])
    monkeypatch.setattr(commons, "download", lambda url: url.encode())
    verdicts = {"https://u/File:a.jpg": False, "https://u/File:b.jpg": True}
    monkeypatch.setattr(commons, "picture_fits", lambda picture, subject: verdicts[picture.decode()])
    found, picture, checked = commons.choose_picture("Toor dal")
    assert found["title"] == "File:b.jpg" and picture == b"https://u/File:b.jpg" and checked is True


def test_the_check_asks_about_the_right_product(monkeypatch: pytest.MonkeyPatch, no_waiting) -> None:
    asked = []
    monkeypatch.setattr(commons, "search_candidates", lambda query: [candidate("File:a.jpg")])
    monkeypatch.setattr(commons, "download", lambda url: b"x")
    monkeypatch.setattr(commons, "picture_fits", lambda picture, subject: asked.append(subject) or True)
    commons.choose_picture("Toor dal")
    assert asked == [PRODUCT_SUBJECTS["Toor dal"]]


def test_next_search_phrase_is_tried_when_nothing_passes(monkeypatch: pytest.MonkeyPatch, no_waiting) -> None:
    searches = []

    def fake_search_candidates(query: str) -> list[dict]:
        searches.append(query)
        return [candidate("File:bad.jpg")] if query == commons.SEARCH_TERMS["Toor dal"][0] else [candidate("File:good.jpg")]

    monkeypatch.setattr(commons, "search_candidates", fake_search_candidates)
    monkeypatch.setattr(commons, "download", lambda url: url.encode())
    monkeypatch.setattr(commons, "picture_fits", lambda picture, subject: b"good" in picture)
    found, _picture, _checked = commons.choose_picture("Toor dal")
    assert found["title"] == "File:good.jpg" and searches == commons.SEARCH_TERMS["Toor dal"][:2]


def test_the_same_picture_is_not_checked_twice(monkeypatch: pytest.MonkeyPatch, no_waiting) -> None:
    checked = []
    monkeypatch.setattr(commons, "search_candidates", lambda query: [candidate("File:same.jpg")])
    monkeypatch.setattr(commons, "download", lambda url: b"x")
    monkeypatch.setattr(commons, "picture_fits", lambda picture, subject: checked.append(1) or False)
    assert commons.choose_picture("Toor dal") is None
    assert len(checked) == 1  # three phrases found the same file, it was judged once


def test_a_picture_is_kept_unchecked_when_the_check_cannot_run(monkeypatch: pytest.MonkeyPatch, no_waiting) -> None:
    monkeypatch.setattr(commons, "search_candidates", lambda query: [candidate("File:a.jpg")])
    monkeypatch.setattr(commons, "download", lambda url: b"x")
    monkeypatch.setattr(commons, "picture_fits", lambda picture, subject: None)
    _found, _picture, checked = commons.choose_picture("Toor dal")
    assert checked is False


def test_nothing_found(monkeypatch: pytest.MonkeyPatch, no_waiting) -> None:
    monkeypatch.setattr(commons, "search_candidates", lambda query: [])
    assert commons.choose_picture("Toor dal") is None


def test_every_starter_product_has_search_phrases() -> None:
    for _category, _emoji, items in STARTER_CATALOGUE:
        for name, _price, _unit in items:
            assert commons.SEARCH_TERMS.get(name), name
            assert name in PRODUCT_SUBJECTS


# ======================================================================
# Saving files and credits
# ======================================================================
def real_picture() -> bytes:
    output = io.BytesIO()
    Image.new("RGB", (1200, 800), (200, 150, 40)).save(output, format="JPEG")
    return output.getvalue()


@pytest.fixture
def folders(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    """Points the script at a temporary folder, so no real file is written."""
    public = tmp_path / "public" / "images"
    built = tmp_path / "out" / "images"
    (tmp_path / "out").mkdir()
    monkeypatch.setattr(commons, "PUBLIC_DIR", public)
    monkeypatch.setattr(commons, "BUILT_DIR", built)
    monkeypatch.setattr(commons, "CREDITS_FILE", public / "credits.json")
    return tmp_path


def test_picture_is_saved_as_a_small_webp_in_both_folders(folders: Path) -> None:
    name = commons.save_picture("Toor dal", real_picture())
    assert name == "toor-dal.webp"
    for root in ("public", "out"):
        data = (folders / root / "images" / "products" / name).read_bytes()
        picture = Image.open(io.BytesIO(data))
        assert picture.format == "WEBP" and picture.size == (600, 400) and len(data) < 120 * 1024


def test_credit_is_recorded_and_replaced(folders: Path) -> None:
    commons.add_credit("toor-dal.webp", "Toor dal", candidate("File:Tur Dal.JPG"), True)
    commons.add_credit("besan.webp", "Besan", candidate("File:Besan.jpg"), False)
    commons.add_credit("toor-dal.webp", "Toor dal", {**candidate("File:Other.jpg"), "author": "Ravi"}, True)  # replaced, not doubled
    saved = json.loads((folders / "public" / "images" / "credits.json").read_text(encoding="utf-8"))["commons"]
    assert [entry["product"] for entry in saved] == ["Besan", "Toor dal"]
    toor = saved[1]
    assert toor["file"] == "/images/products/toor-dal.webp" and toor["author"] == "Ravi"
    assert toor["license"] == "CC BY-SA 4.0" and toor["source_url"].startswith("https://c/") and toor["title"] == "Other.jpg"


def test_run_skips_existing_pictures_and_counts(monkeypatch: pytest.MonkeyPatch, folders: Path, no_waiting) -> None:
    (folders / "public" / "images" / "products").mkdir(parents=True)
    (folders / "public" / "images" / "products" / "toor-dal.webp").write_bytes(b"x")
    monkeypatch.setattr(commons, "product_names", lambda only, shop_id=None: ["Toor dal", "Besan", "Maida"])
    monkeypatch.setattr(commons, "choose_picture", lambda name, check=True: (candidate(f"File:{name}.jpg"), real_picture(), True) if name == "Besan" else None)
    counts = commons.run(None, False, None, True)
    assert counts == {"added": 1, "skipped": 1, "failed": 1}
    assert (folders / "public" / "images" / "products" / "besan.webp").is_file()


def test_run_with_a_limit(monkeypatch: pytest.MonkeyPatch, folders: Path, no_waiting) -> None:
    monkeypatch.setattr(commons, "product_names", lambda only, shop_id=None: ["A", "B", "C"])
    monkeypatch.setattr(commons, "choose_picture", lambda name, check=True: (candidate(f"File:{name}.jpg"), real_picture(), True))
    assert commons.run(None, False, 2, True)["added"] == 2
