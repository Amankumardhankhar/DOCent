"""Anonymous per-browser sessions.

There are no user accounts. Each browser gets an opaque random id in a
cookie, and every document, chunk and history row is tagged with it so one
visitor never sees another's uploads.

This is separation, not authentication: whoever holds the cookie holds the
session. Clearing cookies or switching browsers starts a fresh, empty one.
"""

import secrets
from starlette.middleware.base import BaseHTTPMiddleware
from fastapi import Request
from config import settings

COOKIE_NAME = "docent_session"
# Ten years, in seconds — the session should outlive the browser, not expire.
COOKIE_MAX_AGE = 10 * 365 * 24 * 60 * 60


def _new_session_id() -> str:
    return secrets.token_urlsafe(32)


def _cookie_policy() -> tuple[str, bool]:
    """SameSite and Secure, reconciled.

    Browsers reject `SameSite=None` unless `Secure` is also set, so honouring
    the samesite setting alone would silently drop the cookie entirely. Force
    Secure on in that case rather than fail closed at runtime.
    """
    samesite = settings.session_cookie_samesite.strip().lower()
    if samesite not in ("lax", "strict", "none"):
        samesite = "lax"
    secure = settings.session_cookie_secure or samesite == "none"
    return samesite, secure


class SessionMiddleware(BaseHTTPMiddleware):
    """Resolve the caller's session id before the route runs, and set the
    cookie on the way out.

    This is middleware rather than a dependency because streaming responses
    bypass FastAPI's response-mutation path, and the workflow endpoint streams.
    """

    async def dispatch(self, request: Request, call_next):
        existing = request.cookies.get(COOKIE_NAME)
        session_id = existing or _new_session_id()
        request.state.session_id = session_id

        response = await call_next(request)

        if not existing:
            samesite, secure = _cookie_policy()
            response.set_cookie(
                COOKIE_NAME,
                session_id,
                max_age=COOKIE_MAX_AGE,
                httponly=True,
                samesite=samesite,
                secure=secure,
                path="/",
            )
        return response


def get_session_id(request: Request) -> str:
    """FastAPI dependency: the caller's session id, set by the middleware."""
    return request.state.session_id
