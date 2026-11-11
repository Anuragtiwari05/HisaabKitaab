# api.py
# Job of this file: the FastAPI web server for the frontend.
# It exposes the chat, the approval step and the ledger data as JSON.
# Two kinds of routes:
#   - private routes (the shopkeeper's chat, khata, bills...): need the login cookie, and work
#     ONLY on the shop named inside that cookie (the shop_id is never taken from the request)
#   - public routes: /api/health, the owner login (owner_api.py) and the customer shops (shop_api.py)
# If the folder frontend/out exists (the built website), the same server
# also serves it at "/", so the whole app runs as ONE service. Any /s/<shop id> address
# gets the shop page, which then asks the API for that shop.

import json
import logging
import mimetypes
import os
from contextlib import asynccontextmanager
from datetime import date
from typing import AsyncIterator, Iterator, NoReturn

from fastapi import APIRouter, FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.formparsers import MultiPartParser
from starlette.responses import Response
from starlette.types import Scope

from app import auth
from app import database as db
from app import service
from app.bill_links import bill_link, make_bill_token, read_bill_token
from app.billing import build_bill
from app.config import BASE_DIR
from app.formatting import days_since, now_ist
from app.i18n import DEFAULT_LANGUAGE, clean_language
from app.images import MAX_UPLOAD_BYTES
from app.llm import is_rate_limit_error
from app.owner_api import owner_router
from app.shop_api import admin_shop_router, public_shop_router
from app.speech import MAX_AUDIO_BYTES, AudioRejected, SpeechError, Transcript, transcribe, validate_audio
from app.messages import bill_message
from app.shops import FIRST_SHOP_SLUG
from app.stats import build_daily_series, orders_per_day, summarize_customer, summarize_orders
from app.whatsapp import build_wa_link, normalize_phone

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

FRONTEND_DIR = BASE_DIR / "frontend" / "out"

# Some servers (the slim Docker image) do not know that .webp is an image, and would send the
# picture files as "application/octet-stream". Say it here, so every host answers image/webp.
mimetypes.add_type("image/webp", ".webp")

# Keep uploaded voice notes in memory. By default uploads over 1 MB are written
# to a temporary file on disk, and voice notes must never touch the disk.
MultiPartParser.spool_max_size = MAX_AUDIO_BYTES + 1024 * 1024


# ======================================================================
# Request shapes (what the frontend sends)
# ======================================================================
class ChatRequest(BaseModel):
    """A message from the shopkeeper in one conversation."""

    message: str = Field(min_length=1, max_length=2000)
    thread_id: str = Field(min_length=1, max_length=100)
    # Reply language: en (English), hi (Hindi) or mr (Marathi)
    language: str = DEFAULT_LANGUAGE


class Decision(BaseModel):
    """The shopkeeper's choice for one reminder."""

    reminder_id: int
    approved: bool


class DecisionRequest(BaseModel):
    """All decisions for the reminders that were waiting for approval."""

    thread_id: str = Field(min_length=1, max_length=100)
    decisions: list[Decision]
    language: str = DEFAULT_LANGUAGE


class PhoneRequest(BaseModel):
    """A new phone number for a customer."""

    phone: str


class AddressRequest(BaseModel):
    """A new address for a customer. An empty text clears it."""

    address: str = Field(max_length=300)


# ======================================================================
# App setup
# ======================================================================
@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """On start: create the tables and the checkpointer. On stop: close connections."""
    # Stops with a clear message if python -m app.migrate_multishop has not been run on an old database
    db.init_db()
    service.get_graph()
    logger.info("HisaabKitaab API is ready")
    yield
    service.close_graph()
    db.close_pool()


# The interactive docs (/docs, /openapi.json) are switched off: they would list every
# private route for anyone who asks
app = FastAPI(title="HisaabKitaab API", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)

# Lets the frontend dev server (port 3000) talk to this backend (port 8000)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    # The login cookie must travel with requests from the dev server
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Every shopkeeper route is added to this router. Each one takes  shop_id: auth.ShopId,
# which answers 401 without a valid login and is the ONLY source of the shop it works on.
admin = APIRouter()


def _raise_friendly(error: Exception, log_text: str, message: str) -> NoReturn:
    """Logs the real error, then raises a short message the shopkeeper can understand."""
    logger.exception(log_text)
    if is_rate_limit_error(error):
        raise HTTPException(status_code=429, detail="The AI is busy. Please wait 30 seconds and try again.")
    raise HTTPException(status_code=500, detail=message)


def _shop(shop_id: int) -> dict:
    """The shop details printed at the top of every bill (name, address, phone)."""
    shop = db.get_shop(shop_id)
    if shop is None:
        raise HTTPException(status_code=401, detail="Please log in.")
    return {"name": shop["name"], "address": shop["address"], "phone": shop["phone"]}


def _public_base(request: Request) -> str:
    """
    The address of this website as the browser sees it, for example https://shop.example.com.
    The shopkeeper's browser tells us in the Origin header; otherwise we use the request itself
    (behind Render's proxy the real scheme is in X-Forwarded-Proto).
    """
    origin = request.headers.get("origin")
    if origin and origin.startswith(("http://", "https://")):
        return origin
    scheme = request.headers.get("x-forwarded-proto") or request.url.scheme
    return f"{scheme}://{request.headers.get('host') or request.url.netloc}"


def _with_overdue_days(customer: dict) -> dict:
    """Adds 'days_overdue' (days without payment) to a customer row."""
    return {**customer, "days_overdue": days_since(customer["last_payment"] or customer["first_credit"])}


# ======================================================================
# Endpoints
# ======================================================================
@app.get("/api/health")
def health() -> dict:
    """Used by the host (Render) to check that the service is alive."""
    return {"status": "ok"}


@admin.post("/api/chat")
def chat(request: ChatRequest, shop_id: auth.ShopId) -> dict:
    """Runs one shopkeeper message through the graph. May return drafts to approve."""
    try:
        return service.chat(shop_id, request.message.strip(), request.thread_id, request.language)
    except Exception as error:
        _raise_friendly(error, "Chat failed", "Something went wrong. Please try again in a moment.")


@app.middleware("http")
async def reject_huge_voice_uploads(request: Request, call_next):  # type: ignore[no-untyped-def]
    """
    Refuses a voice upload before reading it: first if nobody is logged in
    (the body would otherwise be read before the login check), then if it is far too big.
    """
    path = request.url.path
    is_voice = path == "/api/voice"
    # Photo uploads: /api/admin/products/12/image and /api/admin/categories/3/image
    is_photo = request.method == "POST" and path.startswith("/api/admin/") and path.endswith("/image")
    if is_voice or is_photo:
        if auth.session_shop_id(request) is None:
            return JSONResponse(status_code=401, content={"detail": "Please log in."})
        declared = int(request.headers.get("content-length") or 0)
        limit = MAX_AUDIO_BYTES if is_voice else MAX_UPLOAD_BYTES
        if declared > limit + 64 * 1024:
            return JSONResponse(status_code=413, content={"detail": "too_large"})
    return await call_next(request)


def _event(data: dict) -> str:
    """One line of the voice answer: a JSON object followed by a new line."""
    return json.dumps(data, ensure_ascii=False, default=str) + "\n"


def _voice_events(shop_id: int, transcript: Transcript, thread_id: str, language: str) -> Iterator[str]:
    """
    The two steps of a voice note, sent as they finish:
      1. {"event": "transcript", ...} as soon as the words are known,
         so the website can show them and switch to "understanding".
      2. {"event": "result", ...} with the reply (and approval data) from the SAME
         graph that /api/chat uses, or {"event": "error", ...} if that step failed.
    """
    yield _event({"event": "transcript", "transcript": transcript.text, "provider": transcript.provider})
    try:
        result = service.chat(shop_id, transcript.text, thread_id, language)
    except Exception as error:  # noqa: BLE001 - the website gets a short code, details go to the log
        logger.exception("Voice note failed after transcription")
        yield _event({"event": "error", "code": "busy" if is_rate_limit_error(error) else "server"})
        return
    yield _event({"event": "result", "transcript": transcript.text, "provider": transcript.provider, **result})


@admin.post("/api/voice")
def voice(
    shop_id: auth.ShopId,
    audio: UploadFile = File(...),
    thread_id: str = Form(..., min_length=1, max_length=100),
    language: str = Form(DEFAULT_LANGUAGE),
) -> StreamingResponse:
    """
    A spoken note instead of a typed message. The audio is checked, turned into text
    (Sarvam first, Gemini as the fallback) and sent through the same graph as /api/chat,
    in the same conversation (thread_id). Errors before the text is known are normal
    HTTP errors: 400 too short, 413 too big, 415 wrong type, 422 no speech,
    429 busy, 503 speech service unavailable.
    """
    data = audio.file.read(MAX_AUDIO_BYTES + 1)  # one byte more than allowed is enough to notice
    try:
        validate_audio(audio.content_type, len(data))
        transcript = transcribe(data, audio.content_type)
    except AudioRejected as error:
        raise HTTPException(status_code=error.status, detail=error.code)
    except SpeechError as error:
        status = {"no_speech": 422, "busy": 429}.get(error.code, 503)
        raise HTTPException(status_code=status, detail=error.code)
    return StreamingResponse(_voice_events(shop_id, transcript, thread_id, language), media_type="application/x-ndjson")


@admin.post("/api/reminders/decision")
def reminder_decision(request: DecisionRequest, shop_id: auth.ShopId) -> dict:
    """Resumes the paused graph with approve or reject for each reminder."""
    try:
        decisions = [decision.model_dump() for decision in request.decisions]
        return service.resume(shop_id, request.thread_id, decisions, request.language)
    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error))
    except Exception as error:
        _raise_friendly(error, "Sending reminders failed", "Sending the reminders failed. Please try again.")


@admin.get("/api/customers")
def list_customers(shop_id: auth.ShopId) -> list[dict]:
    """All customers with balance, phone and last payment, biggest balance first."""
    return db.get_all_customers(shop_id)


@admin.get("/api/customers/{name}")
def customer_detail(name: str, shop_id: auth.ShopId) -> dict:
    """
    One customer's full overview: contact details and balance (summary),
    totals, the day by day udhaar and payments (daily), and every
    transaction with the balance after it (history, newest first).
    """
    summary = db.get_customer_summary(shop_id, name)
    if summary is None:
        raise HTTPException(status_code=404, detail="Customer not found.")
    overview = summarize_customer(db.get_history(shop_id, summary["id"], limit=1000))
    return {
        "summary": summary,
        "totals": overview["totals"],
        "daily": overview["daily"],
        "history": overview["ledger"],
    }


@admin.get("/api/customers/{customer_id}/bill")
def customer_bill(
    customer_id: int,
    request: Request,
    shop_id: auth.ShopId,
    start: date | None = None,
    end: date | None = None,
    language: str = DEFAULT_LANGUAGE,
) -> dict:
    """
    A customer's bill: shop and customer details, bill number, the date range,
    the balance owed before the range, one purchase row per day, the payments,
    and the summary totals. Without dates it covers the full history.
    It also holds "share": the public read only link of this bill, the ready-made
    WhatsApp text (in `language`) and the wa.me link to the customer (None if the
    customer has no valid phone number).
    """
    if start and end and start > end:
        raise HTTPException(status_code=422, detail="The start date must not be after the end date.")
    data = db.get_bill_data(shop_id, customer_id, start, end)  # one database connection for the whole bill
    if data is None:
        raise HTTPException(status_code=404, detail="Customer not found.")
    today = now_ist().date()
    bill = build_bill(_shop(shop_id), data["customer"], data["transactions"], data["previous_balance"], start, end, today)

    # The public link shows exactly this bill: this customer and these dates
    token = make_bill_token(shop_id, customer_id, start, end or today, today)
    link = bill_link(_public_base(request), token)
    text = bill_message(bill, link, clean_language(language))
    phone = normalize_phone(data["customer"]["phone"])
    bill["share"] = {"url": link, "text": text, "whatsapp_url": build_wa_link(phone, text) if phone else None}
    return bill


@app.get("/api/public/bill")
def public_bill(token: str) -> dict:
    """
    The read only bill behind the "View full bill" link. Open to everyone who has the
    link is the key: a signed token for ONE shop, ONE customer and
    ONE date range, valid for 30 days. It can show nothing else.
    """
    claims = read_bill_token(token)
    if claims is None:
        raise HTTPException(status_code=404, detail="This bill link is not valid or has expired.")
    shop_id = claims["shop_id"]
    if shop_id is None:
        # A link sent before the multi shop change: those bills all belong to the first shop
        first_shop = db.get_shop_by_slug(FIRST_SHOP_SLUG)
        shop_id = first_shop["id"] if first_shop else None
    data = db.get_bill_data(shop_id, claims["customer_id"], claims["start"], claims["end"]) if shop_id else None
    if data is None:
        raise HTTPException(status_code=404, detail="This bill link is not valid or has expired.")
    return build_bill(
        _shop(shop_id), data["customer"], data["transactions"], data["previous_balance"],
        claims["start"], claims["end"], claims["bill_date"],
    )


@admin.get("/api/stats/daily")
def daily_stats(shop_id: auth.ShopId, days: int = 14) -> dict:
    """Udhaar given, payments received and total outstanding for each of the last days."""
    days = max(7, min(days, 90))
    series = build_daily_series(db.get_daily_totals(shop_id), days, now_ist().date())
    return {"days": days, "series": series}


@admin.get("/api/admin/stats/orders")
def orders_stats(shop_id: auth.ShopId, days: int = 14) -> dict:
    """
    Orders per day (how many and their value, by Indian date, cancelled ones left out)
    for the last days, plus the stat cards: orders in the range, total value, average
    value and how many new orders are waiting.
    """
    days = max(7, min(days, 90))
    series = orders_per_day(db.get_recent_order_totals(shop_id, 120), days, now_ist().date())
    new_orders = db.count_orders_by_status(shop_id).get("new", 0)
    return {"days": days, "series": series, "summary": summarize_orders(series, new_orders)}


@admin.get("/api/dues/top")
def top_dues(shop_id: auth.ShopId, limit: int = 5) -> list[dict]:
    """The customers who owe the most."""
    return db.get_top_dues(shop_id, max(1, min(limit, 50)))


@admin.get("/api/overdue")
def overdue(shop_id: auth.ShopId) -> list[dict]:
    """Customers who owe money and have not paid for the shop's overdue_days (a setting)."""
    shop = db.get_shop(shop_id)
    if shop is None:
        raise HTTPException(status_code=401, detail="Please log in.")
    return [_with_overdue_days(c) for c in db.get_overdue_customers(shop_id, shop["overdue_days"])]


@admin.get("/api/reminders")
def reminders(shop_id: auth.ShopId) -> list[dict]:
    """Reminder history with status, newest first."""
    return db.list_reminders(shop_id)


@admin.put("/api/customers/{customer_id}/phone")
def update_customer_phone(customer_id: int, request: PhoneRequest, shop_id: auth.ShopId) -> dict:
    """Saves a customer's phone number after checking it."""
    if db.get_customer_by_id(shop_id, customer_id) is None:
        raise HTTPException(status_code=404, detail="Customer not found.")
    phone = normalize_phone(request.phone)
    if phone is None:
        raise HTTPException(
            status_code=422,
            detail="Invalid number. Use 10 digits starting with 6, 7, 8 or 9.",
        )
    db.update_phone(shop_id, customer_id, phone)
    return {"id": customer_id, "phone": phone}


@admin.put("/api/customers/{customer_id}/address")
def update_customer_address(customer_id: int, request: AddressRequest, shop_id: auth.ShopId) -> dict:
    """Saves (or clears) a customer's address."""
    if db.get_customer_by_id(shop_id, customer_id) is None:
        raise HTTPException(status_code=404, detail="Customer not found.")
    db.update_address(shop_id, customer_id, request.address)
    saved = db.get_customer_by_id(shop_id, customer_id)
    return {"id": customer_id, "address": saved["address"]}


# ======================================================================
# Add the routers (must happen BEFORE the website is mounted below)
# ======================================================================
app.include_router(owner_router)
app.include_router(admin)
app.include_router(public_shop_router)
app.include_router(admin_shop_router)


# ======================================================================
# The website (must be added AFTER all /api routes)
# ======================================================================
@app.get("/s/{slug}", include_in_schema=False)
@app.get("/s/{slug}/", include_in_schema=False)
def shop_page(slug: str) -> Response:
    """
    Every /s/<shop id> address is the same page (the customer shop). It reads the Shop ID from
    the address and asks the API for that shop, and shows its own "Shop not found" page when
    there is none. So this route needs no database and works for any Shop ID.
    """
    page = FRONTEND_DIR / "s" / "index.html"
    if not page.exists():
        raise HTTPException(status_code=404, detail="The website has not been built.")
    return FileResponse(page, media_type="text/html", headers={"Cache-Control": "no-cache"})


class ExportedSiteFiles(StaticFiles):
    """
    Serves the exported website. Next.js asks for prefetch files named like
    "__next.khata.__PAGE__.txt" or "__next.admin.login.__PAGE__.txt", but the
    export stores them in folders: "__next.khata/__PAGE__.txt" and
    "__next.admin/login/__PAGE__.txt". When the first name is missing we try
    the folder version, so the browser gets no 404 errors while moving between pages.
    """

    async def get_response(self, path: str, scope: Scope) -> Response:
        """Normal lookup first, then the folder version of the prefetch file name."""
        # Files next to a shop page: /s/<shop id>/__next.s.__PAGE__.txt is the file of /s/
        # (the Shop ID is only in the address, there is no folder for it)
        pieces = path.replace("\\", "/").split("/")
        if len(pieces) >= 3 and pieces[0] == "s" and pieces[2].startswith("__next"):
            path = "/".join(["s", *pieces[2:]])
        response = await super().get_response(path, scope)
        folder, name = os.path.split(path)  # works with / and \ (Windows)
        if response.status_code == 404 and name.startswith("__next.") and name.endswith(".txt"):
            parts = name.split(".")  # e.g. ["__next", "admin", "login", "__PAGE__", "txt"]
            nested_path = os.path.join(folder, ".".join(parts[:2]), *parts[2:-2], ".".join(parts[-2:]))
            return await super().get_response(nested_path, scope)
        return response


if FRONTEND_DIR.exists():
    app.mount("/", ExportedSiteFiles(directory=FRONTEND_DIR, html=True), name="frontend")
