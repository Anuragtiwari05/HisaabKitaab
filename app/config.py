# config.py
# Job of this file: read every setting from .env in ONE place.
# All other files import their settings from here.

import os
from pathlib import Path

from dotenv import load_dotenv

# The project folder (hisaab-kitaab). This file is inside app/,
# so we go up two levels: config.py -> app -> hisaab-kitaab
BASE_DIR = Path(__file__).resolve().parent.parent

# Read the .env file from the project folder into the environment.
# encoding="utf-8-sig" ignores the invisible BOM character that
# Windows PowerShell adds at the start of the file
load_dotenv(BASE_DIR / ".env", encoding="utf-8-sig")


# ---------- AI model ----------
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
# "or" also uses the default when the value is set but empty (as on some hosts)
CHAT_MODEL = os.getenv("CHAT_MODEL") or "gemini-3.5-flash-lite"


# ---------- Login cookie and bill link secret (required) ----------
# This secret signs the shop owners' login cookie and the public bill links, so nobody can
# forge them without knowing it. Shop settings (name, WhatsApp number, free delivery...) and
# every shop's own password are NOT here any more: they live in the "shops" table.
SESSION_SECRET = os.getenv("SESSION_SECRET")


def legacy_shop_settings() -> dict:
    """
    The one-shop settings that used to live in .env (SHOP_NAME, SHOP_WHATSAPP_NUMBER, ...).
    Only the one-time migration (python -m app.migrate_multishop) reads them, to create the
    first shop from them. Nothing else in the app uses these values any more.
    """
    return {
        "name": os.getenv("SHOP_NAME") or "Sharma Kirana Store",
        "whatsapp_number": os.getenv("SHOP_WHATSAPP_NUMBER") or "",
        "address": os.getenv("SHOP_ADDRESS") or None,
        "phone": os.getenv("SHOP_PHONE") or None,
        "free_delivery_above": int(os.getenv("FREE_DELIVERY_ABOVE") or "99"),
        "overdue_days": int(os.getenv("OVERDUE_DAYS") or "30"),
        "password": os.getenv("ADMIN_PASSWORD") or "",
    }


# ---------- Database (Neon PostgreSQL) ----------
# The full connection string from Neon's Connect button, e.g.
# postgresql://user:password@ep-xxx.aws.neon.tech/neondb?sslmode=require
DATABASE_URL = os.getenv("DATABASE_URL")


# ---------- WhatsApp Cloud API ----------
# "or None" turns an empty value into None, so we can easily check
# later whether WhatsApp sending is set up or not
WHATSAPP_TOKEN = os.getenv("WHATSAPP_TOKEN") or None
WHATSAPP_PHONE_NUMBER_ID = os.getenv("WHATSAPP_PHONE_NUMBER_ID") or None

# Business-initiated messages must use a template approved by Meta.
# These two say which template to use and in which language (e.g. "en", "hi").
# Both are optional: without a template name we fall back to wa.me links.
WHATSAPP_TEMPLATE_NAME = os.getenv("WHATSAPP_TEMPLATE_NAME") or None
WHATSAPP_TEMPLATE_LANG = os.getenv("WHATSAPP_TEMPLATE_LANG") or None


# ---------- Voice input (optional) ----------
# Sarvam AI turns the shopkeeper's voice note into text (made for Indian languages).
# Without a key, or if Sarvam fails, Gemini transcribes the audio instead.
SARVAM_API_KEY = os.getenv("SARVAM_API_KEY") or None


# ---------- AI product pictures (optional) ----------
# The Gemini image model that draws category and product pictures (python -m app.generate_images).
# It uses the same GEMINI_API_KEY. Image models are paid: the free Gemini plan allows none.
IMAGE_MODEL = os.getenv("IMAGE_MODEL") or "gemini-nano-banana-2.1"


# ---------- Product photos (optional) ----------
# Pexels (free stock photos) is used to find product and category photos.
# Without a key, products show a letter tile and photos can still be uploaded.
PEXELS_API_KEY = os.getenv("PEXELS_API_KEY") or None


# ---------- Langfuse tracing (optional) ----------
# Tracing is switched on only when BOTH keys are present.
# The Langfuse library reads the keys and host from the environment itself.
LANGFUSE_ENABLED = bool(
    os.getenv("LANGFUSE_PUBLIC_KEY") and os.getenv("LANGFUSE_SECRET_KEY")
)


# ---------- Fail fast ----------
# Without these, nothing works (or the private pages would be unprotected),
# so stop right away with a clear message
if not GEMINI_API_KEY:
    raise RuntimeError("GEMINI_API_KEY is missing. Add it to the .env file.")

if not DATABASE_URL:
    raise RuntimeError("DATABASE_URL is missing. Copy it from Neon's Connect button into .env.")

# A short secret is easy to guess, and then anyone could forge a login cookie
if not SESSION_SECRET or len(SESSION_SECRET) < 16:
    raise RuntimeError(
        "SESSION_SECRET is missing or too short (use at least 16 characters). "
        "Create one with: python -c \"import secrets; print(secrets.token_urlsafe(48))\""
    )
