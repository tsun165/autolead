"""Login gate for /api (ADR-031): the bearer token must be a live Supabase Auth session.

Supabase checks the token (GET /auth/v1/user), so the backend holds no signing key. A valid
token is remembered for a minute to spare a round trip on every call. Off when SUPABASE_URL is
empty — local dev and tests run without login.

Returns the account id: rate limits and traces are per account (ADR-039); "local" when the gate is off.
"""

import time

import httpx
from fastapi import Header, HTTPException

from src.config import get_settings

TTL_SECONDS = 60
LOCAL_USER = "local"
_valid_until: dict[str, tuple[float, str]] = {}


def require_user(authorization: str | None = Header(default=None)) -> str:
    settings = get_settings()
    if not settings.supabase_url:
        return LOCAL_USER
    token = (authorization or "").removeprefix("Bearer ").strip()
    if not token:
        raise HTTPException(status_code=401, detail="Chưa đăng nhập")
    now = time.monotonic()
    cached = _valid_until.get(token)
    if cached and cached[0] > now:
        return cached[1]
    reply = httpx.get(
        f"{settings.supabase_url.rstrip('/')}/auth/v1/user",
        headers={"apikey": settings.supabase_publishable_key, "Authorization": f"Bearer {token}"},
        timeout=10,
    )
    if reply.status_code != 200:
        raise HTTPException(status_code=401, detail="Phiên đăng nhập không hợp lệ hoặc đã hết hạn")
    try:
        user_id = str(reply.json().get("id") or "user")
    except ValueError:
        user_id = "user"
    if len(_valid_until) > 1000:
        _valid_until.clear()
    _valid_until[token] = (now + TTL_SECONDS, user_id)
    return user_id
