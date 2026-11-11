# pexels.py
# Job of this file: talk to the Pexels API (free stock photos).
#   search_photos   find photos for a search word
#   get_photo       read one photo by its Pexels id (photographer, page, sizes)
#   download_photo  download the picture file of a photo
# API documentation: https://www.pexels.com/api/documentation/
#   - Endpoint:  GET https://api.pexels.com/v1/search?query=...&per_page=...
#   - The key goes in an "Authorization" header (just the key, no "Bearer").
#   - Each photo has: id, url (its Pexels page), photographer, photographer_url,
#     alt and src (original, large, medium, small, ... picture links).
#   - Default limit: 200 requests per hour and 20,000 per month.
# Licence: Pexels photos are free to use. Pexels asks apps to credit the
# photographer and link to Pexels, so we store the credit and show it.
# Only plain Python and `requests` here, no database.

import logging
from urllib.parse import urlparse

import requests

from app.config import PEXELS_API_KEY

logger = logging.getLogger(__name__)

API_URL = "https://api.pexels.com/v1"
IMAGE_HOST = "images.pexels.com"
TIMEOUT_SECONDS = 15
# A downloaded picture bigger than this is refused (the "large" size is about 100 to 400 KB)
MAX_DOWNLOAD_BYTES = 8 * 1024 * 1024


class PexelsNotConfigured(Exception):
    """PEXELS_API_KEY is empty, so Pexels cannot be used."""


class PexelsError(Exception):
    """Pexels did not give a usable answer. `code` is bad_key, rate_limited, not_found or unavailable."""

    def __init__(self, code: str) -> None:
        """Remembers the short reason."""
        super().__init__(code)
        self.code = code


def is_configured() -> bool:
    """True when a Pexels key is set."""
    return bool(PEXELS_API_KEY)


def _get(path: str, params: dict | None = None) -> dict:
    """
    Calls one Pexels API address and returns the JSON answer.
    Turns every problem into a PexelsError with a short code.
    """
    if not PEXELS_API_KEY:
        raise PexelsNotConfigured()
    try:
        response = requests.get(
            f"{API_URL}{path}", params=params, headers={"Authorization": PEXELS_API_KEY}, timeout=TIMEOUT_SECONDS
        )
    except requests.RequestException as error:
        logger.warning("Pexels request failed: %s", type(error).__name__)
        raise PexelsError("unavailable")
    if response.status_code in (401, 403):
        raise PexelsError("bad_key")
    if response.status_code == 429:
        raise PexelsError("rate_limited")
    if response.status_code == 404:
        raise PexelsError("not_found")
    if not response.ok:
        logger.warning("Pexels answered %s", response.status_code)
        raise PexelsError("unavailable")
    try:
        return response.json()
    except ValueError:
        raise PexelsError("unavailable")


def _simplify(photo: dict) -> dict:
    """Keeps only what we need from a Pexels photo: id, page, credit, alt text and picture links."""
    src = photo.get("src") or {}
    return {
        "id": photo["id"],
        "url": photo.get("url", ""),
        "photographer": photo.get("photographer", ""),
        "alt": photo.get("alt") or "",
        "width": photo.get("width"),
        "height": photo.get("height"),
        "thumb": src.get("medium") or src.get("small") or "",
        "large": src.get("large") or src.get("original") or "",
    }


def search_photos(query: str, per_page: int = 9, orientation: str | None = None) -> list[dict]:
    """
    Searches Pexels. Returns a list of simplified photos (see _simplify).
    `orientation` can be "square", "landscape" or "portrait" (or None for any).
    """
    params: dict = {"query": query, "per_page": max(1, min(per_page, 40))}
    if orientation:
        params["orientation"] = orientation
    body = _get("/search", params)
    return [_simplify(photo) for photo in body.get("photos", []) if "id" in photo]


def get_photo(photo_id: int) -> dict:
    """Reads one photo by its Pexels id (we never trust a picture address sent by the browser)."""
    return _simplify(_get(f"/photos/{int(photo_id)}"))


def download_photo(photo: dict) -> bytes:
    """
    Downloads the picture file of a simplified photo. The address must be on
    Pexels' own picture host, so this can never fetch some other website.
    """
    url = photo.get("large") or ""
    parsed = urlparse(url)
    if parsed.scheme != "https" or parsed.hostname != IMAGE_HOST:
        raise PexelsError("unavailable")
    try:
        response = requests.get(url, timeout=TIMEOUT_SECONDS, stream=True)
        if not response.ok:
            raise PexelsError("unavailable")
        data = response.raw.read(MAX_DOWNLOAD_BYTES + 1, decode_content=True)
    except requests.RequestException as error:
        logger.warning("Pexels download failed: %s", type(error).__name__)
        raise PexelsError("unavailable")
    if len(data) > MAX_DOWNLOAD_BYTES:
        raise PexelsError("unavailable")
    return data
