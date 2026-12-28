"""Process notes left pending while the LLM was down (ADR-040).

- `pending`: the note was stored as RAW without extraction → run the agent on it, writing to the
  same RAW (the lead is the one whose code the note carried).
- `summary_pending`: the summary patch failed → patch again from that note.

Runs for up to 5 notes in the background when a chat session opens, or all of them by hand:
    python -m src.agents.chat.backfill
"""

import logging
from datetime import date

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from src.agents.chat import gate, ops
from src.agents.chat.llm_json import LlmJson, call_llm_json
from src.agents.chat.service import _agent_invoke, _catalog, _run
from src.agents.tools.context import TurnContext
from src.db.models import ChatMessage, Lead, RawEntry
from src.services.llm import LLMUnavailableError

log = logging.getLogger(__name__)


def run(db: Session, today: date, limit: int | None = None, llm: LlmJson = call_llm_json, invoke=None) -> int:
    """Returns how many notes were finished. Stops at the first LLM outage."""
    query = (
        select(RawEntry)
        .where(RawEntry.undone_at.is_(None), or_(RawEntry.pending.is_(True), RawEntry.summary_pending.is_(True)))
        .order_by(RawEntry.id)
    )
    done = 0
    for raw in db.scalars(query.limit(limit) if limit else query).all():
        lead = db.get(Lead, raw.lead_id)
        message = db.get(ChatMessage, raw.chat_message_id) if raw.chat_message_id else None
        checked = gate.check(raw.text_original)
        ctx = TurnContext(
            db=db,
            session_id=message.session_id if message else 0,
            message=message,
            text=raw.text_original,
            masked=checked.masked,
            # "hôm qua" in the note means the day before the note, not the day before now (A2.1).
            today=raw.occurred_at or today,
            llm=llm,
            catalog=_catalog(db),
            existing_raw=raw,
        )
        try:
            if raw.pending:
                prompt = f"(Ghi chú đã lưu cho khách #{lead.id} lúc AI lỗi, phân tích lại)\n{checked.masked}"
                run_info = {"provider": None, "degraded": False, "tokens": 0}
                _run(ctx, invoke or _agent_invoke, [], prompt, run_info)
                if lead.id not in ctx.written:  # the agent did not write it: at least patch the summary
                    ops.patch_summary(ctx, lead, raw)
                raw.pending = False
            else:
                raw.summary_pending = False
                ops.patch_summary(ctx, lead, raw)  # sets summary_pending again if it fails
        except LLMUnavailableError:
            db.rollback()
            log.warning("backfill stopped: LLM still down")
            break
        db.commit()
        done += 1
    return done


if __name__ == "__main__":
    from src.db.session import SessionLocal

    logging.basicConfig(level=logging.INFO)
    with SessionLocal() as session:
        print(f"Đã xử lý bù {run(session, date.today())} ghi chú.")
