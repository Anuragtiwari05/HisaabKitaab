# api.py
# Job of this file: the FastAPI web server for the frontend.
# It exposes the chat, the approval step and the ledger data as JSON.
# If the folder frontend/out exists (the built website), the same server
# also serves it at "/", so the whole app runs as ONE service.

import logging
import os
from contextlib import asynccontextmanager
from typing import AsyncIterator, NoReturn

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.responses import Response
from starlette.types import Scope

from app import database as db
from app import service
from app.config import BASE_DIR, OVERDUE_DAYS
from app.formatting import days_since
from app.llm import is_rate_limit_error
from app.whatsapp import normalize_phone

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

FRONTEND_DIR = BASE_DIR / "frontend" / "out"


# ======================================================================
# Request shapes (what the frontend sends)
# ======================================================================
class ChatRequest(BaseModel):
    """A message from the shopkeeper in one conversation."""

    message: str = Field(min_length=1, max_length=2000)
    thread_id: str = Field(min_length=1, max_length=100)


class Decision(BaseModel):
    """The shopkeeper's choice for one reminder."""

    reminder_id: int
    approved: bool


class DecisionRequest(BaseModel):
    """All decisions for the reminders that were waiting for approval."""

    thread_id: str = Field(min_length=1, max_length=100)
    decisions: list[Decision]


class PhoneRequest(BaseModel):
    """A new phone number for a customer."""

    phone: str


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
        raise HTTPException(status_code=429, detail="AI abhi busy hai. 30 second ruk kar dobara try kijiye.")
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
        return service.chat(request.message.strip(), request.thread_id)
    except Exception as error:
        _raise_friendly(error, "Chat failed", "Kuch gadbad ho gayi. Thodi der baad dobara try kijiye.")


@app.post("/api/reminders/decision")
def reminder_decision(request: DecisionRequest) -> dict:
    """Resumes the paused graph with approve or reject for each reminder."""
    try:
        decisions = [decision.model_dump() for decision in request.decisions]
        return service.resume(request.thread_id, decisions)
    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error))
    except Exception as error:
        _raise_friendly(error, "Sending reminders failed", "Reminders bhejne mein dikkat aayi. Dobara try kijiye.")


@app.get("/api/customers")
def list_customers() -> list[dict]:
    """All customers with balance, phone and last payment, biggest balance first."""
    return db.get_all_customers()


@app.get("/api/customers/{name}")
def customer_detail(name: str) -> dict:
    """One customer's summary and latest transactions."""
    summary = db.get_customer_summary(name)
    if summary is None:
        raise HTTPException(status_code=404, detail="Customer nahi mila.")
    return {"summary": summary, "history": db.get_history(summary["id"], limit=50)}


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
        raise HTTPException(status_code=404, detail="Customer nahi mila.")
    phone = normalize_phone(request.phone)
    if phone is None:
        raise HTTPException(
            status_code=422,
            detail="Number sahi nahi hai. 10 digit ka number likhiye jo 6, 7, 8 ya 9 se shuru ho.",
        )
    db.update_phone(customer_id, phone)
    return {"id": customer_id, "phone": phone}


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
