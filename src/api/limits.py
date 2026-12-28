"""Cost locks for the chat, counted on the server per account (ADR-039).

In memory: right for one Render instance; move to the DB / Redis before running several.
"""

import threading
import time
from collections import deque

from src.api.errors import api_error
from src.config import get_settings

_hits: dict[str, deque] = {}
_lock = threading.Lock()


def check_rate(user: str) -> None:
    """Raise 429 when the account sent too many chat messages in the last minute / day."""
    settings = get_settings()
    now = time.time()
    with _lock:
        hits = _hits.setdefault(user, deque())
        while hits and hits[0] < now - 86_400:
            hits.popleft()
        last_minute = sum(1 for t in hits if t > now - 60)
        if last_minute >= settings.chat_per_minute or len(hits) >= settings.chat_per_day:
            raise api_error(
                429,
                "rate_limited",
                f"Gửi quá nhanh: tối đa {settings.chat_per_minute} tin/phút và {settings.chat_per_day} tin/ngày.",
            )
        hits.append(now)


def reset() -> None:
    with _lock:
        _hits.clear()
