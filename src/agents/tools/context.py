"""What one chat turn shares between the service, the tools and the buttons (ADR-032).

Tools and button actions write here what they did — reply blocks, touched leads, dropped claims,
guardrails that fired — and the service turns it into one ChatReply and one `agent_runs` row.
"""

import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import date

from sqlalchemy.orm import Session

from src.agents.chat.llm_json import LlmJson
from src.agents.chat.pii import mask
from src.db.models import ChatMessage

CLIP_CHARS = 300  # one value in a step's detail (proposal flow-detail)
CLIP_ITEMS = 16


def clip(value):
    """A step detail the UI may show: every string PII-masked and cut short, every list kept short."""
    if isinstance(value, str):
        value = mask(value)
        return value if len(value) <= CLIP_CHARS else value[: CLIP_CHARS - 1] + "…"
    if isinstance(value, dict):
        return {str(k): clip(v) for k, v in value.items()}
    if isinstance(value, list | tuple):
        kept = [clip(v) for v in value[:CLIP_ITEMS]]
        return kept + [f"… +{len(value) - CLIP_ITEMS}"] if len(value) > CLIP_ITEMS else kept
    if value is None or isinstance(value, bool | int | float):
        return value
    return clip(str(value))


@dataclass
class TurnContext:
    db: Session
    session_id: int
    message: ChatMessage  # the message the RAW belongs to
    text: str  # original text: stored as RAW
    masked: str  # PII-masked text with contacts replaced: what the LLM sees, what quotes are checked against
    today: date
    llm: LlmJson  # plain JSON calls inside tools (summary patch, answer about a lead)
    catalog: list[str]
    contacts: dict[str, str] = field(default_factory=dict)  # read by code from [..] (ADR-035)
    status: Callable[[str], None] = lambda _text: None  # streaming progress (ADR-037)
    step: Callable[[dict], None] = lambda _event: None  # one step of the flow, streamed (ADR-047)
    started: float = field(default_factory=time.monotonic)  # when the turn began: the turn's TTFT counts from here

    blocks: list[dict] = field(default_factory=list)
    written: set[int] = field(default_factory=set)
    lead_ids: list[int] = field(default_factory=list)
    can_undo: bool = False
    dropped: list[str] = field(default_factory=list)
    guardrails: list[str] = field(default_factory=list)
    tool_calls: list[dict] = field(default_factory=list)
    new_lead_patch: dict | None = None  # summary patch computed to check a new lead's need, reused on create
    model: str | None = None  # provider:model that answered this turn, part of the cache key (ADR-033)
    same_name: int | None = None  # find_leads found several leads by this name: the first id (golden C05)
    existing_raw: object | None = None  # backfill: the pending RAW to process instead of a new one (ADR-040)
    source: str = "chat"  # where the RAW comes from: "chat", or "image" for a reviewed screenshot (ADR-036, ADR-049)
    steps: list[dict] = field(default_factory=list)  # finished steps, in order (ADR-047)
    ttft_ms: int | None = None  # turn start → first token of the first AI call
    parent: int | None = None  # the agent round whose tool calls run now: a tool step's parent
    _open: list[int] = field(default_factory=list)  # ids of the steps running now, innermost last
    _next_id: int = 0

    def _new_id(self) -> int:
        self._next_id += 1
        return self._next_id

    def done(self, node: str, label: str, ms: int, ai: bool = False, **info) -> None:
        """A step that already finished (e.g. the input gate, run before the turn context exists)."""
        if "detail" in info:
            info["detail"] = clip(info["detail"])
        ids = {"id": self._new_id(), "parent_id": None}
        event = {"node": node, "label": label, "ai": ai, "state": "done", "ms": ms, **ids, **info}
        self.steps.append(event)
        self.step(event)

    @contextmanager
    def track(self, node: str, label: str, ai: bool = False, detail: dict | None = None) -> Iterator[dict]:
        """Time one step: a `start` event now, `done` (or `error`) with its ms after. Callers add info to the dict
        (`detail`: what the step read, decided and returned — clipped and PII-masked here)."""
        info: dict = {} if detail is None else {"detail": dict(detail)}  # known at start, e.g. a tool's arguments
        ids = {"id": self._new_id(), "parent_id": self._open[-1] if self._open else self.parent}
        start = {"node": node, "label": label, "ai": ai, "state": "start", **ids}
        self.step(start if detail is None else {**start, "detail": clip(detail)})
        self._open.append(ids["id"])
        began = time.monotonic()
        try:
            yield info
        except Exception:
            info["error"] = True
            raise
        finally:
            self._open.pop()
            ms = round((time.monotonic() - began) * 1000)
            state = "error" if info.pop("error", False) else "done"
            if "detail" in info:
                info["detail"] = clip(info["detail"])
            event = {"node": node, "label": label, "ai": ai, "state": state, "ms": ms, **ids, **info}
            self.steps.append(event)
            self.step(event)

    def touch(self, lead_id: int) -> None:
        if lead_id not in self.lead_ids:
            self.lead_ids.append(lead_id)
