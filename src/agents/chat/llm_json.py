"""One LLM call that must return a JSON object (ADR-028, ADR-033).

FPT's gpt-oss-120b breaks under response_format, so we ask for JSON in the prompt, cut the object
out of the reply, and retry once with the parse error. Goes through the gateway's "json" role (or "import" for Excel rows).
"""

import json
import logging
import re
from collections.abc import Callable

from src.agents.chat import cache
from src.services import llm

LlmJson = Callable[[str, str], dict]
log = logging.getLogger(__name__)


def _extract(text: str) -> dict:
    match = re.search(r"\{.*\}", text or "", re.S)
    if not match:
        raise ValueError("no JSON object in the reply")
    value = json.loads(match.group(0))
    if not isinstance(value, dict):
        raise ValueError("JSON is not an object")
    return value


def call_llm_json(system: str, user: str, role: str = "json") -> dict:
    """Same prompt → same answer (ADR-033): cached in its own short session, never inside the chat turn."""
    from src.db.session import SessionLocal

    key = cache.make_key("json", llm.chain(role)[0], system, user)
    try:
        with SessionLocal() as db:
            hit = cache.get(db, key)
    except Exception:  # the cache is an optimisation; a DB hiccup must not break the call
        log.warning("llm cache read failed", exc_info=True)
        hit = None
    if hit is not None:
        return hit
    value = _call(system, user, role)
    try:
        with SessionLocal() as db:
            cache.put(db, key, "json", value)
            db.commit()
    except Exception:
        log.warning("llm cache write failed", exc_info=True)
    return value


def _call(system: str, user: str, role: str = "json") -> dict:
    messages = [("system", system), ("user", user)]
    reply = llm.invoke(role, messages).message.content
    try:
        return _extract(reply)
    except ValueError as error:
        messages += [("assistant", reply), ("user", f"JSON không hợp lệ ({error}). Trả lại đúng một object JSON.")]
        return _extract(llm.invoke(role, messages).message.content)
