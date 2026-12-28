"""Stable LLM results for identical inputs (ADR-033): same message → same facts → same score.

- facts: what the agent extracted for one lead from one message (the flat tool arguments), keyed by
  prompt version, model, barem version, lead and the masked text. The first reading is reused, so
  re-sending the same note can never move the score by itself.
- json: the plain JSON calls (summary patch, answers about a lead), keyed by the full prompt.

Undoing a message drops its entries: a consultant who corrects a misread note gets a fresh reading.
Changing the prompt, the model or the barem changes every key, so old readings are never reused.
"""

import hashlib
import logging
import re

from sqlalchemy import delete
from sqlalchemy.orm import Session

from src.config import get_settings
from src.db.models import LlmCache

PROMPT_VERSION = "agent-v7"  # v3 (ADR-048) no diacritics; v4 (ADR-050) pickup; v5 (ADR-052) model, no contact;
# v6 (golden D-DS-02) "nhận xe" is pickup, not a milestone; v7 (golden 17/10) retry nudges (help / stock), hide only when asked
log = logging.getLogger(__name__)


def make_key(*parts: object) -> str:
    return hashlib.sha256("\x1f".join(str(p) for p in parts).encode("utf-8")).hexdigest()


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").replace("\xa0", " ")).strip().lower()


def facts_key(model: str | None, tool: str, lead: object, masked: str) -> str:
    return make_key("facts", PROMPT_VERSION, model or "", get_settings().barem_version, tool, lead, _norm(masked))


def get(db: Session, key: str) -> dict | None:
    row = db.get(LlmCache, key)
    return row.value if row else None


def put(db: Session, key: str, kind: str, value: dict, message_id: int | None = None) -> None:
    if db.get(LlmCache, key) is None:
        db.add(LlmCache(key=key, kind=kind, value=value, chat_message_id=message_id))
        db.flush()


def forget_message(db: Session, message_id: int) -> None:
    """Undo of a message: its readings are no longer trusted."""
    db.execute(delete(LlmCache).where(LlmCache.chat_message_id == message_id))
