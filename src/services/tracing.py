"""Langfuse tracing (ADR-033), following langfuse.com/docs/observability/best-practices.

- One chat turn = one trace, rooted at an `agent` observation; each tool call is a nested `tool`
  observation, a blocked input a `guardrail`; LLM calls become `generation`s through the LangChain
  callback (model + token usage captured). Turns of one chat session share `session_id`.
- Names are stable and verb-first; per-run values go in metadata.
- Everything sent passes through the PII mask (safety net: the LLM only sees masked text anyway).
- Off unless both keys are set; a tracing failure never breaks a chat turn (ADR-040).
"""

import logging
from contextlib import contextmanager

from src.agents.chat.pii import mask
from src.config import get_settings

log = logging.getLogger(__name__)
_client = None


def _mask(*, data, **_):
    if isinstance(data, str):
        return mask(data)
    if isinstance(data, dict):
        return {k: _mask(data=v) for k, v in data.items()}
    if isinstance(data, list | tuple):
        return [_mask(data=v) for v in data]
    return data


def client():
    """The Langfuse client, or None when tracing is off or the SDK is missing."""
    global _client
    settings = get_settings()
    if not (settings.langfuse_public_key and settings.langfuse_secret_key):
        return None
    if _client is None:
        try:
            from langfuse import Langfuse

            _client = Langfuse(
                public_key=settings.langfuse_public_key,
                secret_key=settings.langfuse_secret_key,
                base_url=settings.langfuse_base_url,
                environment=settings.app_env,
                mask=_mask,
            )
        except Exception:
            log.warning("Langfuse is configured but could not start; tracing off", exc_info=True)
            return None
    return _client


def callbacks() -> list:
    """LangChain callbacks for one LLM call (creates `generation` observations); empty when off."""
    if client() is None:
        return []
    try:
        from langfuse.langchain import CallbackHandler

        return [CallbackHandler(public_key=get_settings().langfuse_public_key)]
    except Exception:
        log.warning("Langfuse callback unavailable", exc_info=True)
        return []


class Span:
    """Handle on one observation; every method is a no-op when tracing is off."""

    def __init__(self, observation=None, trace_id: str | None = None):
        self._obs = observation
        self.trace_id = trace_id

    def output(self, value, **metadata) -> None:
        self._safe(lambda: self._obs.update(output=value, metadata=metadata or None))

    def warn(self, message: str) -> None:
        self._safe(lambda: self._obs.update(level="WARNING", status_message=message))

    def error(self, message: str) -> None:
        self._safe(lambda: self._obs.update(level="ERROR", status_message=message))

    def _safe(self, fn) -> None:
        if self._obs is None:
            return
        try:
            fn()
        except Exception:
            log.warning("Langfuse update failed", exc_info=True)


@contextmanager
def _observation(name: str, as_type: str, input_, metadata: dict | None, attributes: dict | None):
    lf = client()
    if lf is None:
        yield Span()
        return
    try:
        from langfuse import propagate_attributes

        obs_cm = lf.start_as_current_observation(name=name, as_type=as_type, input=input_, metadata=metadata)
        attrs_cm = propagate_attributes(**attributes) if attributes else None
        obs = obs_cm.__enter__()
        if attrs_cm:
            attrs_cm.__enter__()
        span = Span(obs, lf.get_current_trace_id())
    except Exception:
        log.warning("Langfuse observation %s could not start", name, exc_info=True)
        yield Span()
        return
    try:
        yield span
    finally:
        try:
            if attrs_cm:
                attrs_cm.__exit__(None, None, None)
            obs_cm.__exit__(None, None, None)
        except Exception:
            log.warning("Langfuse observation %s could not close", name, exc_info=True)


def turn(
    name: str,
    session_id: int | None,
    user_id: str | None,
    input_: str,
    version: str,
    tags: list[str],
    metadata: dict | None = None,
):
    """Root of one trace (as_type="agent"). Yields a Span; `trace_id` is None when tracing is off."""
    attributes = {
        "session_id": str(session_id) if session_id is not None else None,
        "user_id": user_id,
        "version": version,
        "tags": tags,
        "trace_name": name,
    }
    return _observation(name, "agent", input_, metadata, {k: v for k, v in attributes.items() if v is not None})


def step(name: str, as_type: str = "tool", input_=None, metadata: dict | None = None):
    """A nested observation inside the current trace: a tool call, a guardrail, a retrieval."""
    return _observation(name, as_type, input_, metadata, None)


def report(trace_id: str | None, reason: str | None) -> None:
    """The consultant's "Báo sai" on a reply, as a score on that turn's trace (ADR-039)."""
    lf = client()
    if lf is None or not trace_id:
        return
    try:
        lf.create_score(name="reported_wrong", value=1, data_type="BOOLEAN", trace_id=trace_id, comment=reason)
    except Exception:
        log.warning("Langfuse score failed", exc_info=True)


def turn_status(trace_id: str | None, value: str) -> None:
    """How a chat turn ended (ok, blocked, fallback, unfinished, failed), as a categorical score on its trace: the error
    rate of the whole system on one Langfuse dashboard."""
    lf = client()
    if lf is None or not trace_id:
        return
    try:
        lf.create_score(name="turn_status", value=value, data_type="CATEGORICAL", trace_id=trace_id)
    except Exception:
        log.warning("Langfuse score failed", exc_info=True)


def shutdown() -> None:
    """Flush pending events; called when the app stops."""
    if _client is not None:
        try:
            _client.shutdown()
        except Exception:
            log.warning("Langfuse shutdown failed", exc_info=True)
