"""Buttons in the chat (confirm / choose): no agent call, the backend acts directly (ADR-035).

The only LLM call a button can cause is the summary patch of a note written to the chosen lead.
"""

from datetime import UTC, date, datetime

from sqlalchemy.orm import Session

from src.agents.chat import ops, writes
from src.agents.chat.claims import Claims
from src.agents.chat.gate import check
from src.agents.chat.llm_json import LlmJson, call_llm_json
from src.agents.chat.replies import ChatReply, notice, reply, write_block
from src.agents.chat.service import _catalog
from src.agents.tools.context import TurnContext
from src.db.models import ChatAction, ChatMessage, Lead


class ActionResolvedError(Exception):
    """The action was already pressed or has expired (409)."""


def _context(db: Session, action: ChatAction, today: date, llm: LlmJson) -> TurnContext:
    message = db.get(ChatMessage, action.payload.get("message_id")) if action.payload.get("message_id") else None
    checked = check(message.text) if message else None
    return TurnContext(
        db=db,
        session_id=action.session_id,
        message=message,
        text=message.text if message else "",
        masked=checked.masked if checked else "",
        today=today,
        llm=llm,
        catalog=_catalog(db),
        contacts=checked.contacts if checked else {},
    )


def press(
    db: Session, session_id: int, action_id: str, choice: str, today: date, llm: LlmJson = call_llm_json
) -> ChatReply:
    action = db.get(ChatAction, action_id)
    if action is None or action.session_id != session_id:
        raise LookupError(action_id)
    if action.status != "pending":
        raise ActionResolvedError(action_id)
    action.status, action.choice, action.resolved_at = "done", choice, datetime.now(UTC)
    ctx = _context(db, action, today, llm)
    p = action.payload

    if choice == "cancel":
        out = reply("write", [_cancelled()])
    elif action.kind == "overwrite" and choice == "accept":
        lead = db.get_one(Lead, p["lead_id"])
        changes = writes.apply_pending(db, lead, p["changes"], p.get("raw_id"), p.get("message_id"), today)
        score = writes.rescore(db, lead, today) if any(c.field not in writes.CONTACT_FIELDS for c in changes) else None
        ctx.blocks.append(write_block(lead.id, lead.display_name, "Đã cập nhật", changes, score))
        ctx.touch(lead.id)
        ctx.can_undo = True
        out = None
    elif action.kind == "visibility" and choice == "accept":
        ops.visibility(ctx, db.get_one(Lead, p["lead_id"]), p["op"], p.get("message_id"))
        out = None
    elif action.kind == "purchase" and choice == "accept":
        ops.purchase(ctx, db.get_one(Lead, p["lead_id"]), p.get("model"), p["quote"], p["message_id"])
        out = None
    elif action.kind == "pick_lead":
        out = _pick(ctx, p, choice)
    else:
        raise ValueError(f"choice {choice!r} not valid for {action.kind}")

    if out is None:
        out = reply("write", ctx.blocks, lead_ids=ctx.lead_ids, can_undo=ctx.can_undo)
    db.add(ChatMessage(session_id=session_id, role="assistant", text=out.text, reply=out.model_dump(mode="json")))
    db.commit()
    return out


def _cancelled() -> dict:
    return {"kind": "notice", "level": "info", "code": "cancelled", "text": "Đã huỷ, giữ nguyên như cũ."}


def _pick(ctx: TurnContext, p: dict, choice: str) -> ChatReply | None:
    claims = Claims.model_validate(p["claims"]) if p.get("claims") else Claims()
    if choice == "new":
        if p.get("mode") != "create":
            raise ValueError("'new' is only for a new lead")
        owner = ops.phone_owner(ctx, ctx.contacts["phone"]) if ctx.contacts.get("phone") else None
        if owner:  # one phone, one lead (ADR-035): another person sharing it is saved by another channel
            return reply(
                "refuse",
                [
                    {
                        "kind": "notice",
                        "level": "warn",
                        "code": "phone_taken",
                        "text": f"SĐT này đã thuộc {owner.display_name} (#{owner.id}) nên chưa tạo khách mới. Nếu là "
                        "người khác dùng chung số, gửi lại tin tạo khách với Zalo [..] hoặc Messenger [..] thay cho SĐT.",
                    }
                ],
            )
        if not claims.models and not ops.has_need(ctx):
            return reply("refuse", [notice("create_missing")])
        ops.create(ctx, claims)
        return None
    kind, _, raw_id = choice.partition(":")
    if kind not in ("lead", "restore") or not raw_id.isdigit() or int(raw_id) not in p.get("candidates", []):
        raise ValueError(f"unknown choice {choice!r}")
    lead = ctx.db.get_one(Lead, int(raw_id))
    if kind == "restore" or lead.hidden_at:
        ops.visibility(ctx, lead, "restore", ctx.message.id if ctx.message else None)
    mode = p.get("mode")
    if mode in ("note", "create"):
        ops.note(ctx, lead, claims)
    if mode != "note":
        ops.snapshot(ctx, lead)  # the latest overview of the chosen lead, to add more (ADR-035)
    return None
