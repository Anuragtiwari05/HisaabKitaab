# auth.py
# Job of this file: the shopkeeper login.
#   1. Check the password (in a way that does not leak how close a guess was).
#   2. Create and check the signed session cookie (valid for 7 days).
#   3. A FastAPI dependency, require_admin, that answers 401 without a valid cookie.
#   4. A tiny rate limiter, used for the login route and the order route.
# No database here. The cookie is signed with SESSION_SECRET, so nobody can
# forge it, and it is HTTP-only, so JavaScript on the page cannot read it.

import secrets
import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request, Response
from itsdangerous import BadSignature, URLSafeTimedSerializer

from app.config import ADMIN_PASSWORD, SESSION_SECRET

COOKIE_NAME = "hk_admin"
SESSION_DAYS = 7
SESSION_SECONDS = SESSION_DAYS * 24 * 60 * 60

# The "salt" makes sure a token signed for another purpose can never be used here
_serializer = URLSafeTimedSerializer(SESSION_SECRET or "", salt="hisaabkitaab-admin-session")


# ======================================================================
# Password and cookie
# ======================================================================
def password_is_correct(candidate: str) -> bool:
    """
    Compares the typed password with ADMIN_PASSWORD. compare_digest takes the
    same time for a near miss and a total miss, so timing reveals nothing.
    We compare bytes because compare_digest only accepts plain ASCII text otherwise.
    """
    return secrets.compare_digest(candidate.encode("utf-8"), (ADMIN_PASSWORD or "").encode("utf-8"))


def make_session_token() -> str:
    """Creates the signed text that goes into the login cookie."""
    return _serializer.dumps({"admin": True})


def token_is_valid(token: str | None) -> bool:
    """True if the token was signed by us and is less than 7 days old."""
    if not token:
        return False
    try:
        data = _serializer.loads(token, max_age=SESSION_SECONDS)
    except BadSignature:  # also covers an expired token (SignatureExpired is a BadSignature)
        return False
    return isinstance(data, dict) and data.get("admin") is True


def _use_secure_cookie(request: Request) -> bool:
    """
    The cookie is marked Secure (sent over https only) everywhere except on
    your own computer, where http://localhost has no https.
    """
    return request.url.hostname not in ("localhost", "127.0.0.1", "::1", "testserver")


def set_login_cookie(request: Request, response: Response) -> None:
    """Adds the login cookie to a response: HTTP-only, signed, 7 days."""
    response.set_cookie(
        COOKIE_NAME,
        make_session_token(),
        max_age=SESSION_SECONDS,
        httponly=True,
        secure=_use_secure_cookie(request),
        samesite="lax",
        path="/",
    )


def clear_login_cookie(response: Response) -> None:
    """Removes the login cookie (logout)."""
    response.delete_cookie(COOKIE_NAME, path="/")


def require_admin(request: Request) -> None:
    """FastAPI dependency: lets the request through only with a valid login cookie."""
    if not token_is_valid(request.cookies.get(COOKIE_NAME)):
        raise HTTPException(status_code=401, detail="Please log in.")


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


# 10 password tries per 15 minutes for one IP address
login_limiter = RateLimiter(limit=10, window_seconds=15 * 60)
