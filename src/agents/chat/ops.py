"""Business operations shared by the ReAct tools and the chat buttons (ADR-032, ADR-035).

A tool decides *whether* to act (guardrails on what the LLM claims); these functions *act*: write,
rescore, patch the summary, and put a reply block on the turn. Buttons call them directly, with no
LLM in the loop except the summary patch of a new note.
"""

import logging
import re
import uuid
from datetime import UTC, date, datetime

from sqlalchemy import select

from src.agents.chat import fold, summary, writes
from src.agents.chat.claims import Claims
from src.agents.chat.replies import EVENT_LABEL, FIELD_LABEL, Change, notice, value_label, write_block
from src.agents.chat.resolve import label
from src.agents.tools.context import TurnContext
from src.config import get_settings
from src.db.leads import get_lead_card
from src.db.models import ChatAction, Lead, LeadContact, RawEntry

log = logging.getLogger(__name__)

YES = {"label": "Đồng ý", "value": "accept", "style": "primary"}
NO = {"label": "Huỷ", "value": "cancel", "style": "secondary"}


def new_action(ctx: TurnContext, kind: str, payload: dict) -> str:
    """A button waiting to be pressed; an older one for the same lead and kind expires."""
    lead_id = payload.get("lead_id")
    for old in ctx.db.scalars(
        select(ChatAction).where(
            ChatAction.session_id == ctx.session_id, ChatAction.kind == kind, ChatAction.status == "pending"
        )
    ):
        if lead_id is not None and old.payload.get("lead_id") == lead_id:
            old.status = "expired"
    action = ChatAction(id=uuid.uuid4().hex, session_id=ctx.session_id, kind=kind, payload=payload)
    ctx.db.add(action)
    ctx.db.flush()
    return action.id


def confirm(
    ctx: TurnContext, kind: str, payload: dict, title: str, details: list[dict], done: str, buttons=(YES, NO)
) -> None:
    """`done` replaces the question once "Đồng ý" is pressed; the UI only swaps the text."""
    action_id = new_action(ctx, kind, payload)
    ctx.blocks.append(
        {
            "kind": "confirm",
            "action_id": action_id,
            "title": title,
            "done": {"accept": done, "cancel": "Đã huỷ, giữ nguyên như cũ"},
            "details": details,
            "buttons": list(buttons),
        }
    )


def _contacts(ctx: TurnContext, lead: Lead) -> dict:
    row = ctx.db.get(LeadContact, lead.id)
    return {k: getattr(row, k) if row else None for k in ("phone", "zalo", "messenger")}


def choose(ctx: TurnContext, title: str, leads: list[Lead], payload: dict, allow_new: bool) -> None:
    """Pick which lead (same name, same contact, hidden lead): one card per candidate (ADR-035)."""
    options = []
    for lead in leads:
        buttons = [{"label": "Đúng khách này", "value": f"lead:{lead.id}", "style": "primary"}]
        if lead.hidden_at:
            buttons = [{"label": "Hiện lại khách này", "value": f"restore:{lead.id}", "style": "primary"}]
        options.append(
            {
                "value": f"lead:{lead.id}",
                "lead_id": lead.id,
                "label": label(ctx.db, lead),
                "contacts": _contacts(ctx, lead),
                "summary_md": summary.current(lead.summary_md),
                "hidden": lead.hidden_at is not None,
                "buttons": buttons,
            }
        )
    action_id = new_action(ctx, "pick_lead", {**payload, "candidates": [x.id for x in leads]})
    buttons = [{"label": "Khách khác", "value": "new", "style": "secondary"}] if allow_new else []
    buttons.append({"label": "Huỷ", "value": "cancel", "style": "secondary"})
    ctx.blocks.append(
        {"kind": "choose", "action_id": action_id, "title": title, "options": options, "buttons": buttons}
    )


# "Nhu cầu: chưa xác định" backed by "chưa nói cần xe gì" is the lack of a need, not a need (golden 17/10).
UNKNOWN_NEED = r"chưa (xác định|rõ|cụ thể|biết|có nhu cầu)|không (rõ|xác định|có nhu cầu)"
NO_NEED_QUOTE = UNKNOWN_NEED + r"|chưa (nói|nêu|hỏi|cho biết)|(xin|lấy) số"


def _no_need(item) -> bool:
    if not isinstance(item, dict) or item.get("section") != "Nhu cầu":
        return False
    return bool(fold.search(UNKNOWN_NEED, str(item.get("text") or ""))) or bool(
        fold.search(NO_NEED_QUOTE, str(item.get("quote") or ""))
    )


def has_need(ctx: TurnContext) -> bool:
    """A new lead needs a need (ADR-035): a "Nhu cầu" line the summary patch can back with a quote.
    Checked by code (US-03): a line that only says the need is unknown is dropped and does not count."""
    try:
        patch = summary.propose(None, ctx.masked, ctx.today, ctx.llm)
    except Exception:
        log.exception("summary patch failed while checking a new lead's need")
        return False
    patch = {**patch, "add": [x for x in patch.get("add") or [] if not _no_need(x)]}
    _, added, _ = summary.apply_patch(None, patch, ctx.masked, ctx.today, "chat")
    ctx.new_lead_patch = patch
    return any(x.startswith("[Nhu cầu]") for x in added)


def patch_summary(ctx: TurnContext, lead: Lead, raw: RawEntry) -> tuple[list[str], list[dict], str | None]:
    """(added lines, replaced old → new, note). A failed patch never blocks the write (ADR-040)."""
    try:
        if lead.summary_md is None and ctx.new_lead_patch is not None:
            patch = ctx.new_lead_patch
        else:
            patch = summary.propose(lead.summary_md, ctx.masked, ctx.today, ctx.llm)
    except Exception:
        log.exception("summary patch failed for lead %s", lead.id)
        raw.summary_pending = True
        return [], [], "Tóm tắt chưa cập nhật (lỗi AI), sẽ cập nhật lại sau; ghi chú đã lưu."
    banned: list[str] = []
    added, struck = writes.update_summary(ctx.db, lead, raw, ctx.masked, patch, banned)
    if banned:  # lines that would keep age, income, "bản mệnh" or distance (nfr.md, A2.9): dropped, counted
        ctx.guardrails.append("summary_banned")
    plain, replaced = summary.pairs(added, struck)
    return plain, replaced, None


def _on_day(p: dict, today: date) -> str:
    """ "trong ngày" for a milestone on the day of the note; "ngày 10/09" for one the note dates (chat.md, ADR-048)."""
    new = p.get("new") if isinstance(p.get("new"), dict) else {}
    day = date.fromisoformat(new["day"]) if new.get("day") else today
    return "trong ngày" if day == today else f"ngày {day:%d/%m}"


def _overwrite_rows(pending: list[dict], today: date) -> list[dict]:
    from src.agents.chat.replies import FIELD_LABEL

    return [
        {"label": "Mốc", "old": f"đã cọc {p['old']}", "new": "huỷ cọc"}
        if p["field"] == "deposit_cancelled"
        else {"label": "Mốc", "old": f"{p['old']} (đã ghi {_on_day(p, today)})", "new": "ghi thêm một lần"}
        if p["field"] == "event"
        else {
            "label": FIELD_LABEL[p["field"]],
            "old": value_label(p["field"], p["old"]),
            "new": value_label(p["field"], p["new"]),
        }
        for p in pending
    ]


def phone_owner(ctx: TurnContext, phone: str) -> Lead | None:
    row = ctx.db.scalars(select(LeadContact).where(LeadContact.phone == phone)).first()
    lead = ctx.db.get(Lead, row.lead_id) if row else None
    return lead if lead and lead.status != "invalid" else None


def _rename(ctx: TurnContext, lead: Lead, nickname: str) -> dict | None:
    """ "Tên gọi [chị Tuấn]" → a pending display_name change; needs the lead's code in the message (ADR-041)."""
    if not re.search(rf"(#|mã\s*(khách\s*)?)\s*{lead.id}(?!\d)", ctx.masked, re.I):
        ctx.blocks.append(notice("rename_needs_code", level="warn"))
        return None
    first, _, rest = nickname.partition(" ")
    if first.lower() in ("anh", "chị") and rest:
        new = f"{first.capitalize()} {rest}"
    else:
        new = f"{(lead.salutation or 'anh').capitalize()} {nickname}"
    if new == lead.display_name:
        return None
    return {"field": "display_name", "old": lead.display_name, "new": new, "quote": None}


def write_detail(
    lead: Lead, applied: list, contacts: list, confirm: int, created: bool = False, raw_id: int | None = None
) -> dict:
    """What a write step changed (proposal flow-detail). Contact values never leave: only that one was saved."""
    changes = [
        {"field": "Mốc", "old": c.old, "new": EVENT_LABEL.get(c.new, c.new)}
        if c.field == "event"
        else {"field": FIELD_LABEL.get(c.field, c.field), "old": c.old, "new": c.new}
        for c in applied
    ]
    changes += [
        {"field": FIELD_LABEL.get(c.field, c.field), "old": None, "new": "đã lưu (ẩn giá trị)"} for c in contacts
    ]
    return {
        "lead": f"{lead.display_name} (#{lead.id})",
        "created": created,
        "changes": changes,
        "confirm": confirm,
        "raw_id": raw_id,
    }


def score_detail(score) -> dict:
    return {
        "old": score.old,
        "new": score.new,
        "tier_old": score.tier_old,
        "tier_new": score.tier_new,
        "reason": score.main_reason,
        "barem": score.barem,
        "contributions": score.contributions,
    }


def summary_detail(added: list, replaced: list, note: str | None) -> dict:
    return {"added": added, "replaced": replaced, "note": note}


def note(ctx: TurnContext, lead: Lead, claims: Claims, raw: RawEntry | None = None) -> str:
    """Store the message for `lead` and apply it. Returns a short result for the LLM."""
    contacts = dict(ctx.contacts)
    rename = _rename(ctx, lead, contacts.pop("nickname")) if "nickname" in contacts else None
    extra = None
    if contacts.get("phone"):
        owner = phone_owner(ctx, contacts["phone"])
        if owner and owner.id != lead.id:
            contacts.pop("phone")
            extra = f"SĐT này đang thuộc {owner.display_name} (#{owner.id}) nên chưa ghi cho khách này."
    with ctx.track("write", "Ghi trường, mốc") as info:
        raw = raw or writes.new_raw(ctx.db, lead, ctx.message, ctx.text, ctx.today, source=ctx.source)
        applied, pending = writes.write_facts(ctx.db, lead, claims, raw, ctx.today)
        c_applied, c_pending = writes.write_contacts(ctx.db, lead, contacts, raw, raw.chat_message_id, ctx.today)
        info["detail"] = write_detail(lead, applied, c_applied, len(pending) + len(c_pending), raw_id=raw.id)
    score = None
    if applied:
        with ctx.track("score", "Chấm điểm theo barem") as info:
            score = writes.rescore(ctx.db, lead, ctx.today)
            info["detail"] = score_detail(score)
    with ctx.track("summary", "Vá tóm tắt", ai=True) as info:
        added, replaced, summary_note = patch_summary(ctx, lead, raw)
        info["detail"] = summary_detail(added, replaced, summary_note)
    notes = [x for x in (summary_note, extra, *claims.notes) if x]
    overwrite = pending + c_pending + ([rename] if rename else [])
    nothing_now = not applied and not c_applied and not added and not replaced
    if nothing_now and not overwrite:
        notes.append("Không có tín hiệu chấm điểm mới — đã lưu nguyên văn ghi chú.")
    if not (nothing_now and overwrite and not notes):  # only a pending change: the confirm block says it all
        ctx.blocks.append(
            write_block(
                lead.id,
                lead.display_name,
                "Đã cập nhật",
                applied + c_applied,
                score,
                added,
                replaced,
                " · ".join(notes) or None,
            )
        )
    if overwrite:
        payload = {"lead_id": lead.id, "raw_id": raw.id, "message_id": raw.chat_message_id, "changes": overwrite}
        cancels = [p["old"] for p in overwrite if p["field"] == "deposit_cancelled"]
        title = f"Đổi thông tin của {lead.display_name} (#{lead.id})?"
        if len(cancels) == len(overwrite):
            title = f"{lead.display_name} (#{lead.id}) huỷ cọc {cancels[0]}?"
        elif all(p["field"] == "event" for p in overwrite):
            title = f"{lead.display_name} (#{lead.id}) đã có mốc này {_on_day(overwrite[0], ctx.today)}, vẫn ghi thêm?"
        confirm(
            ctx,
            "overwrite",
            payload,
            title,
            _overwrite_rows(overwrite, ctx.today),
            f"Đã cập nhật {lead.display_name} (#{lead.id})",
        )
    ctx.written.add(lead.id)
    ctx.touch(lead.id)
    ctx.can_undo = ctx.can_undo or not (nothing_now and overwrite)  # undo appears once "Đồng ý" is pressed
    done = [f"{c.field}: {c.old} → {c.new}" for c in applied + c_applied]
    asked = " Đã hỏi xác nhận ghi đè." if overwrite else ""
    return f"Đã ghi cho #{lead.id}: {'; '.join(done) or 'chỉ lưu ghi chú'}.{asked}{score_note(score)}"


def score_note(score) -> str:
    """Score change for the agent's lead sentence (ADR-053); empty when the setting is off or nothing moved."""
    if score is None or score.old == score.new or not get_settings().chat_lead_sentence:
        return ""
    old = f"{score.old} {score.tier_old}" if score.old is not None else "chưa có"
    reason = f"; lý do chính: {score.main_reason}" if score.main_reason else ""
    return f" Điểm {old} → {score.new} {score.tier_new}{reason}."


def create(ctx: TurnContext, claims: Claims) -> str:
    with ctx.track("write", "Ghi trường, mốc") as info:
        lead, raw, applied = writes.create_lead(
            ctx.db, claims, ctx.contacts, ctx.message, ctx.text, ctx.today, source=ctx.source
        )
        contacts = [Change(lead_id=lead.id, field=k, old="", new=v) for k, v in ctx.contacts.items()]
        info["detail"] = write_detail(lead, applied, contacts, 0, created=True, raw_id=raw.id)
    with ctx.track("score", "Chấm điểm theo barem") as info:
        score = writes.rescore(ctx.db, lead, ctx.today)
        info["detail"] = score_detail(score)
    with ctx.track("summary", "Vá tóm tắt", ai=True) as info:
        added, replaced, summary_note = patch_summary(ctx, lead, raw)
        info["detail"] = summary_detail(added, replaced, summary_note)
    contact_rows = [Change(lead_id=lead.id, field=k, old="", new=v) for k, v in ctx.contacts.items() if k != "nickname"]
    ctx.blocks.append(
        write_block(
            lead.id, lead.display_name, "Đã tạo khách", contact_rows + applied, score, added, replaced, summary_note
        )
    )
    ctx.written.add(lead.id)
    ctx.touch(lead.id)
    ctx.can_undo = True
    return f"Đã tạo khách #{lead.id} {lead.display_name}.{score_note(score)}"


def snapshot(ctx: TurnContext, lead: Lead) -> None:
    card = get_lead_card(ctx.db, lead.id)
    ctx.blocks.append({"kind": "lead_snapshot", "lead": card.model_dump(mode="json")})


def visibility(ctx: TurnContext, lead: Lead, op: str, message_id: int | None) -> None:
    raw = None
    change = writes.set_visibility(ctx.db, lead, op, raw, message_id, ctx.today)
    score = writes.rescore(ctx.db, lead, ctx.today) if op == "restore" else None
    title = {"hide": "Đã ẩn", "restore": "Đã hiện lại", "invalid": "Đã đánh dấu không hợp lệ"}[op]
    row = Change(
        lead_id=lead.id,
        field="visibility",
        old="",
        new={
            "hide": "ẩn khỏi danh sách (không xoá dữ liệu)",
            "restore": "hiện lại, giữ toàn bộ lịch sử",
            "invalid": "không hợp lệ",
        }[op],
    )
    block = write_block(lead.id, lead.display_name, title, [], score)
    block["changes"] = [{"label": "Trạng thái", "old": "", "new": row.new}]
    ctx.blocks.append(block)
    ctx.touch(lead.id)
    ctx.can_undo = True
    del change


def purchase(ctx: TurnContext, lead: Lead, model: str | None, quote: str, message_id: int) -> None:
    raw = ctx.db.scalars(
        select(RawEntry).where(RawEntry.chat_message_id == message_id, RawEntry.lead_id == lead.id)
    ).first() or writes.new_raw(ctx.db, lead, ctx.message, ctx.text, ctx.today, source=ctx.source)
    applied = writes.record_purchase(ctx.db, lead, model, raw, quote, ctx.today)
    line = writes.add_summary_line(ctx.db, lead, "Lịch sử mua", f"Đã mua {model or 'xe'}", raw, raw.chat_message_id)
    score = writes.rescore(ctx.db, lead, ctx.today)
    ctx.blocks.append(write_block(lead.id, lead.display_name, "Đã ghi mua xe", applied, score, [line]))
    ctx.touch(lead.id)
    ctx.can_undo = True


def now() -> datetime:
    return datetime.now(UTC)
