# api.py
# Job of this file: the FastAPI web server for the frontend.
# It exposes the chat, the approval step and the ledger data as JSON.
# If the folder frontend/out exists (the built website), the same server
# also serves it at "/", so the whole app runs as ONE service.

import json
import logging
import os
from contextlib import asynccontextmanager
from datetime import date
from typing import AsyncIterator, Iterator, NoReturn

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.formparsers import MultiPartParser
from starlette.responses import Response
from starlette.types import Scope

from app import database as db
from app import service
from app.billing import build_bill
from app.config import BASE_DIR, OVERDUE_DAYS, SHOP_ADDRESS, SHOP_NAME, SHOP_PHONE
from app.formatting import days_since, now_ist
from app.i18n import DEFAULT_LANGUAGE
from app.llm import is_rate_limit_error
from app.speech import MAX_AUDIO_BYTES, AudioRejected, SpeechError, Transcript, transcribe, validate_audio
from app.stats import build_daily_series, summarize_customer
from app.whatsapp import normalize_phone

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

FRONTEND_DIR = BASE_DIR / "frontend" / "out"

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
    db.init_db()
    service.get_graph()
    logger.info("HisaabKitaab API is ready")
    yield
    service.close_graph()


app = FastAPI(title="HisaabKitaab API", lifespan=lifespan)

# Lets the frontend dev server (port 3000) talk to this backend (port 8000)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_methods=["*"],
    allow_headers=["*"],
)


def _raise_friendly(error: Exception, log_text: str, message: str) -> NoReturn:
    """Logs the real error, then raises a short message the shopkeeper can understand."""
    logger.exception(log_text)
    if is_rate_limit_error(error):
        raise HTTPException(status_code=429, detail="The AI is busy. Please wait 30 seconds and try again.")
    raise HTTPException(status_code=500, detail=message)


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


@app.post("/api/chat")
def chat(request: ChatRequest) -> dict:
    """Runs one shopkeeper message through the graph. May return drafts to approve."""
    try:
        return service.chat(request.message.strip(), request.thread_id, request.language)
    except Exception as error:
        _raise_friendly(error, "Chat failed", "Something went wrong. Please try again in a moment.")


@app.middleware("http")
async def reject_huge_voice_uploads(request: Request, call_next):  # type: ignore[no-untyped-def]
    """Refuses a voice upload that is far too big before reading it (saves memory)."""
    if request.url.path == "/api/voice":
        declared = int(request.headers.get("content-length") or 0)
        if declared > MAX_AUDIO_BYTES + 64 * 1024:
            return JSONResponse(status_code=413, content={"detail": "too_large"})
    return await call_next(request)


def _event(data: dict) -> str:
    """One line of the voice answer: a JSON object followed by a new line."""
    return json.dumps(data, ensure_ascii=False, default=str) + "\n"


def _voice_events(transcript: Transcript, thread_id: str, language: str) -> Iterator[str]:
    """
    The two steps of a voice note, sent as they finish:
      1. {"event": "transcript", ...} as soon as the words are known,
         so the website can show them and switch to "understanding".
      2. {"event": "result", ...} with the reply (and approval data) from the SAME
         graph that /api/chat uses, or {"event": "error", ...} if that step failed.
    """
    yield _event({"event": "transcript", "transcript": transcript.text, "provider": transcript.provider})
    try:
        result = service.chat(transcript.text, thread_id, language)
    except Exception as error:  # noqa: BLE001 - the website gets a short code, details go to the log
        logger.exception("Voice note failed after transcription")
        yield _event({"event": "error", "code": "busy" if is_rate_limit_error(error) else "server"})
        return
    yield _event({"event": "result", "transcript": transcript.text, "provider": transcript.provider, **result})


@app.post("/api/voice")
def voice(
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
    return StreamingResponse(_voice_events(transcript, thread_id, language), media_type="application/x-ndjson")


@app.post("/api/reminders/decision")
def reminder_decision(request: DecisionRequest) -> dict:
    """Resumes the paused graph with approve or reject for each reminder."""
    try:
        decisions = [decision.model_dump() for decision in request.decisions]
        return service.resume(request.thread_id, decisions, request.language)
    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error))
    except Exception as error:
        _raise_friendly(error, "Sending reminders failed", "Sending the reminders failed. Please try again.")


@app.get("/api/customers")
def list_customers() -> list[dict]:
    """All customers with balance, phone and last payment, biggest balance first."""
    return db.get_all_customers()


@app.get("/api/customers/{name}")
def customer_detail(name: str) -> dict:
    """
    One customer's full overview: contact details and balance (summary),
    totals, the day by day udhaar and payments (daily), and every
    transaction with the balance after it (history, newest first).
    """
    summary = db.get_customer_summary(name)
    if summary is None:
        raise HTTPException(status_code=404, detail="Customer not found.")
    overview = summarize_customer(db.get_history(summary["id"], limit=1000))
    return {
        "summary": summary,
        "totals": overview["totals"],
        "daily": overview["daily"],
        "history": overview["ledger"],
    }


@app.get("/api/customers/{customer_id}/bill")
def customer_bill(customer_id: int, start: date | None = None, end: date | None = None) -> dict:
    """
    A customer's bill: shop and customer details, bill number, the date range,
    the balance owed before the range, one purchase row per day, the payments,
    and the summary totals. Without dates it covers the full history.
    """
    if start and end and start > end:
        raise HTTPException(status_code=422, detail="The start date must not be after the end date.")
    data = db.get_bill_data(customer_id, start, end)  # one database connection for the whole bill
    if data is None:
        raise HTTPException(status_code=404, detail="Customer not found.")
    shop = {"name": SHOP_NAME, "address": SHOP_ADDRESS, "phone": SHOP_PHONE}
    return build_bill(shop, data["customer"], data["transactions"], data["previous_balance"], start, end, now_ist().date())


@app.get("/api/stats/daily")
def daily_stats(days: int = 14) -> dict:
    """Udhaar given, payments received and total outstanding for each of the last days."""
    days = max(7, min(days, 90))
    series = build_daily_series(db.get_daily_totals(), days, now_ist().date())
    return {"days": days, "series": series}


@app.get("/api/dues/top")
def top_dues(limit: int = 5) -> list[dict]:
    """The customers who owe the most."""
    return db.get_top_dues(max(1, min(limit, 50)))


@app.get("/api/overdue")
def overdue() -> list[dict]:
    """Customers who owe money and have not paid for OVERDUE_DAYS days."""
    return [_with_overdue_days(c) for c in db.get_overdue_customers(OVERDUE_DAYS)]


@app.get("/api/reminders")
def reminders() -> list[dict]:
    """Reminder history with status, newest first."""
    return db.list_reminders()


@app.put("/api/customers/{customer_id}/phone")
def update_customer_phone(customer_id: int, request: PhoneRequest) -> dict:
    """Saves a customer's phone number after checking it."""
    if db.get_customer_by_id(customer_id) is None:
        raise HTTPException(status_code=404, detail="Customer not found.")
    phone = normalize_phone(request.phone)
    if phone is None:
        raise HTTPException(
            status_code=422,
            detail="Invalid number. Use 10 digits starting with 6, 7, 8 or 9.",
        )
    db.update_phone(customer_id, phone)
    return {"id": customer_id, "phone": phone}


@app.put("/api/customers/{customer_id}/address")
def update_customer_address(customer_id: int, request: AddressRequest) -> dict:
    """Saves (or clears) a customer's address."""
    if db.get_customer_by_id(customer_id) is None:
        raise HTTPException(status_code=404, detail="Customer not found.")
    db.update_address(customer_id, request.address)
    saved = db.get_customer_by_id(customer_id)
    return {"id": customer_id, "address": saved["address"]}


# ======================================================================
# The website (must be added AFTER all /api routes)
# ======================================================================
class ExportedSiteFiles(StaticFiles):
    """
    Serves the exported website. Next.js asks for prefetch files named like
    "__next.khata.__PAGE__.txt", but the export may store them as
    "__next.khata/__PAGE__.txt". When the first name is missing we try the
    second one, so the browser gets no 404 errors while moving between pages.
    """

    async def get_response(self, path: str, scope: Scope) -> Response:
        """Normal lookup first, then the nested prefetch file name."""
        response = await super().get_response(path, scope)
        folder, name = os.path.split(path)  # works with / and \ (Windows)
        if response.status_code == 404 and name.startswith("__next.") and name.endswith(".txt"):
            parts = name.split(".")
            nested_path = os.path.join(folder, ".".join(parts[:-2]), ".".join(parts[-2:]))
            return await super().get_response(nested_path, scope)
        return response


if FRONTEND_DIR.exists():
    app.mount("/", ExportedSiteFiles(directory=FRONTEND_DIR, html=True), name="frontend")
