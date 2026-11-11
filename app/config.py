# config.py
# Job of this file: read every setting from .env in ONE place.
# All other files import their settings from here.

import os
import re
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


# ---------- Shop settings ----------
SHOP_NAME = os.getenv("SHOP_NAME") or "Sharma Kirana Store"

# Optional details printed at the top of every bill (empty means: leave them out)
SHOP_ADDRESS = os.getenv("SHOP_ADDRESS") or None
SHOP_PHONE = os.getenv("SHOP_PHONE") or None

# .env stores everything as text, so convert to a number for date maths
OVERDUE_DAYS = int(os.getenv("OVERDUE_DAYS") or "30")


# ---------- Shopkeeper login (required) ----------
# One password protects every /admin page and API route. The session secret
# signs the login cookie, so nobody can forge it without knowing the secret.
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD")
SESSION_SECRET = os.getenv("SESSION_SECRET")


# ---------- Online shop (required) ----------
# The shop's own WhatsApp number. Customer orders open a chat with this number.
# Format: 91 followed by 10 digits starting with 6 to 9, e.g. 919876543210
SHOP_WHATSAPP_NUMBER = os.getenv("SHOP_WHATSAPP_NUMBER")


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


# ---------- Free delivery ----------
# Orders of at least this many rupees get free delivery. The shop banner, the cart and
# the checkout all read this one number. 0 switches the free delivery offer off.
FREE_DELIVERY_ABOVE = int(os.getenv("FREE_DELIVERY_ABOVE") or "99")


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

if not ADMIN_PASSWORD:
    raise RuntimeError("ADMIN_PASSWORD is missing. Choose a password and add it to the .env file.")

# A short secret is easy to guess, and then anyone could forge a login cookie
if not SESSION_SECRET or len(SESSION_SECRET) < 16:
    raise RuntimeError(
        "SESSION_SECRET is missing or too short (use at least 16 characters). "
        "Create one with: python -c \"import secrets; print(secrets.token_urlsafe(48))\""
    )

if not SHOP_WHATSAPP_NUMBER or not re.fullmatch(r"91[6-9]\d{9}", SHOP_WHATSAPP_NUMBER):
    raise RuntimeError(
        "SHOP_WHATSAPP_NUMBER is missing or wrong. Use 91 and 10 digits, e.g. 919876543210."
    )
