# auth.py
# Job of this file: the shop owner login.
#   1. Create and check the signed session cookie. The cookie holds the shop_id of the
#      shop that logged in, so every private route knows WHICH shop it works for.
#      Nothing the browser sends can change that: routes never read a shop_id from the request.
#   2. FastAPI dependencies: require_shop gives the route its shop_id (or answers 401).
#   3. Small rate limiters for login, sign up, password recovery and orders.
# No database here. The cookie is signed with SESSION_SECRET, so nobody can
# forge it, and it is HTTP-only, so JavaScript on the page cannot read it.
# The passwords themselves are checked in shops.py (argon2).

import ipaddress
import time
from collections import defaultdict, deque
from typing import Annotated

from fastapi import Depends, HTTPException, Request, Response
from itsdangerous import BadSignature, URLSafeTimedSerializer

from app.config import SESSION_SECRET

COOKIE_NAME = "hk_owner"
SESSION_DAYS = 7
SESSION_SECONDS = SESSION_DAYS * 24 * 60 * 60

# The "salt" makes sure a token signed for another purpose can never be used here
_serializer = URLSafeTimedSerializer(SESSION_SECRET or "", salt="hisaabkitaab-owner-session")


# ======================================================================
# The session cookie
# ======================================================================
def make_session_token(shop_id: int) -> str:
    """Creates the signed text that goes into the login cookie. It names the shop."""
    return _serializer.dumps({"shop_id": int(shop_id)})


def read_session_token(token: str | None) -> int | None:
    """The shop_id inside a valid token (signed by us, less than 7 days old), else None."""
    if not token:
        return None
    try:
        data = _serializer.loads(token, max_age=SESSION_SECONDS)
    except BadSignature:  # also covers an expired token (SignatureExpired is a BadSignature)
        return None
    shop_id = data.get("shop_id") if isinstance(data, dict) else None
    return shop_id if isinstance(shop_id, int) and not isinstance(shop_id, bool) else None


def _use_secure_cookie(request: Request) -> bool:
    """
    The cookie is marked Secure (sent over https only) everywhere except on
    your own computer and your own home network, where plain http is all there
    is: http://localhost, and a phone on the same Wi-Fi opening something like
    http://192.168.1.5:8000. A real website always has a domain name, never a
    private address, so it stays Secure.
    """
    host = request.url.hostname or ""
    if host in ("localhost", "testserver"):
        return False
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        return True  # a domain name
    return not (address.is_loopback or address.is_private)


def set_login_cookie(request: Request, response: Response, shop_id: int) -> None:
    """Adds the login cookie of this shop to a response: HTTP-only, signed, 7 days."""
    response.set_cookie(
        COOKIE_NAME,
        make_session_token(shop_id),
        max_age=SESSION_SECONDS,
        httponly=True,
        secure=_use_secure_cookie(request),
        samesite="lax",
        path="/",
    )


def clear_login_cookie(response: Response) -> None:
    """Removes the login cookie (logout)."""
    response.delete_cookie(COOKIE_NAME, path="/")


def session_shop_id(request: Request) -> int | None:
    """The shop_id of the logged in owner, or None when this browser is not logged in."""
    return read_session_token(request.cookies.get(COOKIE_NAME))


def require_shop(request: Request) -> int:
    """
    FastAPI dependency for every private route: returns the shop_id from the login cookie,
    or answers 401. Use it as  shop_id: ShopId  in a route.
    """
    shop_id = session_shop_id(request)
    if shop_id is None:
        raise HTTPException(status_code=401, detail="Please log in.")
    return shop_id


# The type to write in a route: shop_id: ShopId
ShopId = Annotated[int, Depends(require_shop)]


# ======================================================================
# Rate limiting
# ======================================================================
class RateLimiter:
    """
    Allows at most `limit` hits per key (for example per IP address) in a
    sliding window of `window_seconds`. It lives in memory, so it resets when
    the server restarts, which is fine for stopping guessing and spam.
    """

    def __init__(self, limit: int, window_seconds: int) -> None:
        """Remembers the rule. `limit` hits are allowed every `window_seconds`."""
        self.limit = limit
        self.window_seconds = window_seconds
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def allow(self, key: str) -> bool:
        """Records a hit and returns True if it is allowed, False if the limit is used up."""
        now = time.monotonic()
        hits = self._hits[key]
        # Forget hits that are older than the window
        while hits and now - hits[0] > self.window_seconds:
            hits.popleft()
        if len(hits) >= self.limit:
            return False
        hits.append(now)
        # Do not let the dictionary grow forever when many different keys arrive
        if len(self._hits) > 5000:
            self._forget_idle_keys(now)
        return True

    def reset(self) -> None:
        """Forgets everything (used by tests)."""
        self._hits.clear()

    def _forget_idle_keys(self, now: float) -> None:
        """Drops keys whose hits are all outside the window."""
        for key in [k for k, hits in self._hits.items() if not hits or now - hits[-1] > self.window_seconds]:
            del self._hits[key]


def client_ip(request: Request) -> str:
    """
    The visitor's IP address. Behind Render's proxy the real address is the LAST
    entry of X-Forwarded-For (the proxy adds it; earlier entries could be faked).
    """
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[-1].strip()
    return request.client.host if request.client else "unknown"


# Login: 20 tries per 15 minutes from one IP address, and 10 per 15 minutes for one Shop ID
# (from everybody together), so guessing one shop's password from many addresses is stopped too.
login_ip_limiter = RateLimiter(limit=20, window_seconds=15 * 60)
login_shop_limiter = RateLimiter(limit=10, window_seconds=15 * 60)
# Forgot password: 10 tries per 15 minutes per IP address and 5 per Shop ID (recovery codes are guessable in theory)
recover_ip_limiter = RateLimiter(limit=10, window_seconds=15 * 60)
recover_shop_limiter = RateLimiter(limit=5, window_seconds=15 * 60)
# Sign up: 5 new shops per hour from one IP address
signup_limiter = RateLimiter(limit=5, window_seconds=60 * 60)
# The live "is this Shop ID free" check: 60 per minute from one IP address
check_limiter = RateLimiter(limit=60, window_seconds=60)
# Password change, new recovery codes: 10 tries per 15 minutes per shop
secret_change_limiter = RateLimiter(limit=10, window_seconds=15 * 60)

ALL_LIMITERS = (
    login_ip_limiter, login_shop_limiter, recover_ip_limiter, recover_shop_limiter,
    signup_limiter, check_limiter, secret_change_limiter,
)


def reset_limiters() -> None:
    """Forgets every login, sign up and recovery try (used by tests)."""
    for limiter in ALL_LIMITERS:
        limiter.reset()
