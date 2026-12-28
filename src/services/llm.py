"""LLM gateway (ADR-033): each role has a chain of providers, tried in order (ADR-040).

Roles: "agent" (tool calling), "json" (summary patch, answers about a lead), "judge" (eval only),
"import" (Excel rows in the background, ADR-045: its own timeout and token budget; empty chain = json's).
A chain is "provider:model,provider:model"; providers are OpenAI-compatible (FPT AI Factory, OpenAI).
Each provider gets one retry; three failures in a row open its circuit for a minute. Falling back
to a later provider is never silent: the result says `degraded` and a warning is logged.
"""

import logging
import time
from dataclasses import dataclass, field

from langchain_core.messages import BaseMessage, message_chunk_to_message
from langchain_openai import ChatOpenAI

from src.config import get_settings
from src.services import tracing

log = logging.getLogger(__name__)

ROLES = ("agent", "json", "judge", "import")
# Stable, verb-first generation names in traces (Langfuse best practices).
RUN_NAME = {"agent": "choose-next-tool", "json": "generate-json", "judge": "judge-answer", "import": "read-import-row"}
BREAKER_FAILS = 3
BREAKER_SECONDS = 60
_breaker: dict[str, tuple[int, float]] = {}  # spec -> (consecutive failures, open until)


class LLMUnavailableError(Exception):
    """Every provider of a role failed."""


@dataclass
class LLMResult:
    message: BaseMessage
    provider: str
    degraded: bool = False
    errors: list[str] = field(default_factory=list)
    ttft_ms: int = 0  # first streamed token of the answering call (ADR-047)
    ms: int = 0  # the answering call, start to last token


def _default_spec() -> str:
    s = get_settings()
    return f"fpt:{s.fpt_model}" if s.llm_provider == "fpt" else f"openai:{s.model_name}"


def chain(role: str) -> list[str]:
    s = get_settings()
    raw = getattr(s, f"llm_{role}_chain")
    if not raw:
        return [] if role == "judge" else chain("json") if role == "import" else [_default_spec()]
    return [x.strip() for x in raw.split(",") if x.strip()]


def build(spec: str, temperature: float | None = None, timeout: float | None = None) -> ChatOpenAI:
    s = get_settings()
    provider, _, model = spec.partition(":")
    common = {
        "temperature": s.llm_temperature if temperature is None else temperature,
        "timeout": timeout or s.llm_timeout_s,
        "max_retries": 0,  # retries are ours, per provider
    }
    if provider == "fpt":
        model = model or s.fpt_model
        key = s.fpt_model_keys.get(model, s.fpt_api_key)  # optional per-model key (ADR-046)
        return ChatOpenAI(model=model, api_key=key, base_url=s.fpt_base_url, **common)
    if provider == "openai":
        return ChatOpenAI(model=model or s.model_name, api_key=s.openai_api_key, **common)
    raise ValueError(f"unknown LLM provider {provider!r} in {spec!r}")


def get_llm() -> ChatOpenAI:
    """The first provider of the agent role (kept for callers that need a plain chat model)."""
    return build(chain("agent")[0])


def _open(spec: str) -> bool:
    fails, until = _breaker.get(spec, (0, 0.0))
    return fails >= BREAKER_FAILS and time.monotonic() < until


def _record(spec: str, ok: bool) -> None:
    if ok:
        _breaker.pop(spec, None)
        return
    fails = _breaker.get(spec, (0, 0.0))[0] + 1
    _breaker[spec] = (fails, time.monotonic() + BREAKER_SECONDS if fails >= BREAKER_FAILS else 0.0)


def _stream(bound, messages: list, config: dict) -> tuple[BaseMessage, float]:
    """The streamed chunks joined into one message (tool calls and usage included), and when the first one came."""
    total, first = None, None
    for chunk in bound.stream(messages, config=config):
        first = first or time.monotonic()
        total = chunk if total is None else total + chunk
    if total is None:
        raise RuntimeError("empty stream")
    return message_chunk_to_message(total), first


def invoke(role: str, messages: list, tools: list | None = None, max_tokens: int = 2000) -> LLMResult:
    """Call the role's chain at temperature 0. Raises LLMUnavailableError when every provider fails."""
    errors: list[str] = []
    specs = chain(role)
    timeout, extra = None, {}
    if role == "import":
        s = get_settings()
        timeout, max_tokens = s.llm_import_timeout_s, s.llm_import_max_tokens
        if not s.llm_import_thinking:
            extra = {"extra_body": {"chat_template_kwargs": {"thinking": False}}}
    for index, spec in enumerate(specs):
        if _open(spec):
            errors.append(f"{spec}: circuit open")
            continue
        # Streamed (ADR-047) so the first token is timed, here and by the Langfuse callback; usage still comes back.
        update = {"max_tokens": max_tokens, "stream_usage": True, **extra}
        model = build(spec, temperature=0, timeout=timeout).model_copy(update=update)
        bound = model.bind_tools(tools) if tools else model
        for _attempt in range(2):
            started = time.monotonic()
            try:
                message, ttft = _stream(bound, messages, {"callbacks": tracing.callbacks(), "run_name": RUN_NAME[role]})
            except Exception as error:
                errors.append(f"{spec}: {type(error).__name__}")
                log.warning("LLM %s (%s) failed: %s", role, spec, type(error).__name__)
                continue
            _record(spec, ok=True)
            if index > 0:
                log.warning("LLM %s fell back to %s after: %s", role, spec, errors)
            ms = round((time.monotonic() - started) * 1000)
            return LLMResult(message=message, provider=spec, degraded=index > 0, errors=errors,
                             ttft_ms=round((ttft - started) * 1000), ms=ms)  # fmt: skip
        _record(spec, ok=False)
    raise LLMUnavailableError("; ".join(errors) or f"no provider for role {role}")
