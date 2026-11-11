# owner_api.py
# Job of this file: the web routes of the shop OWNER accounts.
#   open to everyone:   sign up, the live "is this Shop ID free" check, login, logout,
#                       forgot password (with a recovery code), login status
#   only when logged in: the shop's settings, change password, new recovery codes
# The rules (Shop ID letters, passwords, recovery codes) are in shops.py, the SQL in database.py.
# Answers for a wrong form are JSON like {"detail": "<short code>", "field": "<box>"}, so the
# website can show the message in the owner's language.

import logging

import psycopg
from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from app import auth
from app import database as db
from app import shops

logger = logging.getLogger(__name__)

owner_router = APIRouter()

class SignupRequest(BaseModel):
    """The sign up form."""

    shop_id: str = Field(max_length=100)
    shop_name: str = Field(max_length=200)
    owner_name: str = Field(max_length=200)
    whatsapp_number: str = Field(max_length=40)
    password: str = Field(max_length=300)
    address: str | None = Field(default=None, max_length=500)
    phone: str | None = Field(default=None, max_length=60)


class LoginRequest(BaseModel):
    """Shop ID and password."""

    shop_id: str = Field(max_length=100)
    password: str = Field(min_length=1, max_length=300)


class RecoverRequest(BaseModel):
    """Forgot password: the Shop ID, one unused recovery code and the new password."""

    shop_id: str = Field(max_length=100)
    recovery_code: str = Field(min_length=1, max_length=60)
    new_password: str = Field(max_length=300)


class SettingsRequest(BaseModel):
    """The Settings page. Any box can be left out and then stays as it is."""

    name: str | None = Field(default=None, max_length=200)
    owner_name: str | None = Field(default=None, max_length=200)
    whatsapp_number: str | None = Field(default=None, max_length=40)
    address: str | None = Field(default=None, max_length=500)
    phone: str | None = Field(default=None, max_length=60)
    free_delivery_above: int | None = None
    overdue_days: int | None = None


class PasswordChangeRequest(BaseModel):
    """The current password and the new one."""

    current_password: str = Field(min_length=1, max_length=300)
    new_password: str = Field(max_length=300)


class PasswordOnlyRequest(BaseModel):
    """A request that needs the password again (making new recovery codes)."""

    password: str = Field(min_length=1, max_length=300)


def _error(status: int, detail: str, **extra: object) -> JSONResponse:
    """A JSON error: a short code in `detail`, and optionally the form `field`."""
    return JSONResponse(status_code=status, content={"detail": detail, **extra})


def _public_shop(shop: dict) -> dict:
    """The shop details the website may show to its owner (never the password hash)."""
    return {key: shop[key] for key in ("id", "slug", "name", "owner_name", "whatsapp_number", "address", "phone",
                                       "free_delivery_above", "overdue_days")}


def _invalid(error: shops.ShopInvalid) -> JSONResponse:
    """Turns a wrong form box into a 422 answer."""
    return _error(422, error.code, field=error.field)


# ======================================================================
# Sign up
# ======================================================================
@owner_router.get("/api/owner/check-id")
def check_shop_id(shop_id: str, request: Request) -> dict:
    """
    The live check next to the Shop ID box: {"available": true} or
    {"available": false, "reason": "taken" | "too_short" | "too_long" | "invalid" | "reserved"}.
    """
    if not auth.check_limiter.allow(auth.client_ip(request)):
        raise HTTPException(status_code=429, detail="too_many_tries")
    slug = shops.clean_slug(shop_id)
    problem = shops.slug_problem(slug)
    if problem:
        return {"available": False, "reason": problem}
    if db.slug_is_taken(slug):
        return {"available": False, "reason": "taken"}
    return {"available": True, "reason": None}


@owner_router.post("/api/owner/signup")
def signup(body: SignupRequest, request: Request) -> JSONResponse:
    """
    Creates a shop and logs its owner in. The answer holds the 8 recovery codes. They are
    shown ONCE: only hashes are stored, so nobody (not even us) can show them again.
    """
    if not auth.signup_limiter.allow(auth.client_ip(request)):
        return _error(429, "too_many_tries")

    slug = shops.clean_slug(body.shop_id)
    problem = shops.slug_problem(slug)
    if problem:
        return _error(422, problem, field="shop_id")
    try:
        profile = shops.check_profile(
            {
                "name": body.shop_name, "owner_name": body.owner_name, "whatsapp_number": body.whatsapp_number,
                "address": body.address, "phone": body.phone,
            }
        )
        password = shops.check_password(body.password)
    except shops.ShopInvalid as error:
        return _invalid(error)

    codes = shops.new_recovery_codes()
    try:
        shop = db.create_shop(
            slug, profile["name"], profile["owner_name"], profile["whatsapp_number"],
            shops.hash_secret(password), [shops.hash_recovery_code(code) for code in codes],
            address=profile["address"], phone=profile["phone"],
        )
    except psycopg.errors.UniqueViolation:
        # Somebody took this Shop ID a moment ago (the unique rule of the database decides)
        return _error(409, "taken", field="shop_id")

    response = JSONResponse({"shop": _public_shop(shop), "recovery_codes": codes})
    auth.set_login_cookie(request, response, shop["id"])
    return response


# ======================================================================
# Login, logout, forgot password
# ======================================================================
@owner_router.post("/api/owner/login")
def login(body: LoginRequest, request: Request) -> JSONResponse:
    """Checks Shop ID and password. Too many tries from one address or for one Shop ID get a 429."""
    slug = shops.clean_slug(body.shop_id)
    if not auth.login_ip_limiter.allow(auth.client_ip(request)) or not auth.login_shop_limiter.allow(slug):
        return _error(429, "too_many_tries")
    shop = db.get_shop_for_login(slug) if not shops.slug_problem(slug) else None
    if shop is None:
        shops.spend_check_time()  # same time as a real check, so the answer does not reveal which Shop IDs exist
        return _error(401, "wrong_credentials")
    if not shops.secret_matches(body.password, shop["password_hash"]):
        return _error(401, "wrong_credentials")
    response = JSONResponse({"shop": {"slug": shop["slug"], "name": shop["name"]}})
    auth.set_login_cookie(request, response, shop["id"])
    return response


@owner_router.post("/api/owner/logout")
def logout(response: Response) -> dict:
    """Removes the login cookie. Safe to call when not logged in."""
    auth.clear_login_cookie(response)
    return {"ok": True}


@owner_router.post("/api/owner/recover")
def recover(body: RecoverRequest, request: Request) -> JSONResponse:
    """
    Forgot password: one unused recovery code sets a new password and logs the owner in.
    A code works once. The rate limit is per address and per Shop ID.
    """
    slug = shops.clean_slug(body.shop_id)
    if not auth.recover_ip_limiter.allow(auth.client_ip(request)) or not auth.recover_shop_limiter.allow(slug):
        return _error(429, "too_many_tries")
    try:
        new_password = shops.check_password(body.new_password)
    except shops.ShopInvalid as error:
        return _invalid(error)

    shop = db.get_shop_by_slug(slug) if not shops.slug_problem(slug) else None
    if shop is None:
        shops.spend_check_time()
        return _error(401, "wrong_recovery")

    typed = shops.clean_code(body.recovery_code)
    matched_id = None
    for code in db.list_unused_recovery_codes(shop["id"]):
        if shops.secret_matches(typed, code["code_hash"]):
            matched_id = code["id"]
            break
    # use_recovery_code is one statement, so even two requests at once cannot use one code twice
    if matched_id is None or not db.use_recovery_code(shop["id"], matched_id):
        return _error(401, "wrong_recovery")

    db.set_password_hash(shop["id"], shops.hash_secret(new_password))
    response = JSONResponse({"ok": True, "codes_left": db.count_unused_recovery_codes(shop["id"])})
    auth.set_login_cookie(request, response, shop["id"])
    return response


@owner_router.get("/api/admin/status")
def login_status(request: Request) -> dict:
    """Open to everyone: says whether this browser is logged in, and as which shop (pages use it to skip the login)."""
    shop_id = auth.session_shop_id(request)
    shop = db.get_shop(shop_id) if shop_id is not None else None
    if shop is None:
        return {"logged_in": False, "shop": None}
    return {"logged_in": True, "shop": {"slug": shop["slug"], "name": shop["name"]}}


# ======================================================================
# Settings (only for the logged in owner, and only of THEIR shop)
# ======================================================================
@owner_router.get("/api/admin/session")
def session(shop_id: auth.ShopId) -> dict:
    """The website asks this to know if the shopkeeper is logged in (401 means no)."""
    shop = db.get_shop(shop_id)
    if shop is None:
        raise HTTPException(status_code=401, detail="Please log in.")
    return {"ok": True, "shop": {"slug": shop["slug"], "name": shop["name"]}}


@owner_router.get("/api/admin/shop")
def get_settings(shop_id: auth.ShopId) -> dict:
    """The shop's settings, and how many recovery codes are still unused."""
    shop = db.get_shop(shop_id)
    if shop is None:
        raise HTTPException(status_code=401, detail="Please log in.")
    return {**_public_shop(shop), "recovery_codes_left": db.count_unused_recovery_codes(shop_id)}


@owner_router.patch("/api/admin/shop")
def save_settings(body: SettingsRequest, shop_id: auth.ShopId) -> JSONResponse:
    """Saves the boxes that were sent. The Shop ID itself can never be changed (links and QR codes depend on it)."""
    values = body.model_dump(exclude_unset=True)
    # A box that is sent as null means "leave it", except the optional address and phone, where it clears them
    values = {key: value for key, value in values.items() if value is not None or key in ("address", "phone")}
    try:
        clean = shops.check_profile(values)
    except shops.ShopInvalid as error:
        return _invalid(error)
    shop = db.update_shop(shop_id, clean)
    if shop is None:
        raise HTTPException(status_code=401, detail="Please log in.")
    return JSONResponse({**_public_shop(shop), "recovery_codes_left": db.count_unused_recovery_codes(shop_id)})


@owner_router.post("/api/admin/password")
def change_password(body: PasswordChangeRequest, shop_id: auth.ShopId) -> JSONResponse:
    """Changes the password. The current password must be right."""
    if not auth.secret_change_limiter.allow(f"shop:{shop_id}"):
        return _error(429, "too_many_tries")
    try:
        new_password = shops.check_password(body.new_password)
    except shops.ShopInvalid as error:
        return _invalid(error)
    stored = db.get_password_hash(shop_id)
    if stored is None or not shops.secret_matches(body.current_password, stored):
        return _error(401, "wrong_password", field="current_password")
    db.set_password_hash(shop_id, shops.hash_secret(new_password))
    return JSONResponse({"ok": True})


@owner_router.post("/api/admin/recovery-codes")
def new_recovery_codes(body: PasswordOnlyRequest, shop_id: auth.ShopId) -> JSONResponse:
    """
    Makes 8 new recovery codes (the old ones stop working) and shows them once.
    The password is asked again, because whoever holds these codes can take over the shop.
    """
    if not auth.secret_change_limiter.allow(f"shop:{shop_id}"):
        return _error(429, "too_many_tries")
    stored = db.get_password_hash(shop_id)
    if stored is None or not shops.secret_matches(body.password, stored):
        return _error(401, "wrong_password", field="password")
    codes = shops.new_recovery_codes()
    db.replace_recovery_codes(shop_id, [shops.hash_recovery_code(code) for code in codes])
    return JSONResponse({"recovery_codes": codes})
