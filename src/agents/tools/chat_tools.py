"""Tools the ReAct chat agent may call (ADR-032).

Each tool is a thin shell: it checks what the LLM claims (guardrails in code — the lead must be
named in this message, quotes must be verbatim, a shared name makes the consultant pick) and then
calls src/agents/chat/ops.py, which acts and puts reply blocks on the turn. Tools return short text
for the LLM, wrapped in <data> by the service. `respond` ends the turn.
"""

import logging
import re
from typing import Literal

from langchain_core.tools import BaseTool, StructuredTool
from pydantic import BaseModel, Field
from sqlalchemy import select

from src.agents.chat import cache, fold, ops, reads, writes
from src.agents.chat.claims import Claims, LeadFilter, LeadRef, check_claims, model_name
from src.agents.chat.cues import CHECKS, NOT_YET
from src.agents.chat.replies import EVENT_LABEL, FIELD_LABEL, notice, value_label
from src.agents.chat.resolve import find_leads, label
from src.agents.tools.context import TurnContext
from src.config import get_settings
from src.db.catalog import list_promotions
from src.db.inventory import inventory_summary
from src.db.leads import get_lead_card
from src.db.models import CarModel, Lead, LeadContact, LeadInterestedModel, Score
from src.db.timeline import lead_timeline
from src.scoring.barem import load_barem
from src.scoring.explain import TOPICS, explain_contributions, explain_lead_topic, explain_topic

log = logging.getLogger(__name__)


Q = "Chuỗi con NGUYÊN VĂN của tin nhắn làm căn cứ"
# Hiding a lead only when the message asks for it ("ẩn", "xoá"; chat.md: "xoá" khách → ẩn).
HIDE_ASKED = r"(?<!\w)(ẩn|xoá|xóa)(?!\w)|khỏi danh sách"


class Facts(BaseModel):
    """Flat on purpose: gpt-oss-120b sends strings where a nested schema wants objects (live run, 04/10)."""

    finance: Literal["insufficient", "enough_with_loan", "enough_cash"] | None = Field(
        default=None,
        description="insufficient = chưa đủ tiền · enough_with_loan = đủ nếu vay · enough_cash = đủ tiền mặt",
    )
    finance_quote: str | None = Field(default=None, description=Q)
    co_decider: Literal["self", "yes_involved", "yes_not_involved"] | None = Field(
        default=None,
        description="self = tự quyết · yes_involved = người cùng quyết ĐÃ tham gia · yes_not_involved = CHƯA",
    )
    co_decider_quote: str | None = Field(default=None, description=Q)
    purchase_date: str | None = Field(
        default=None, description="Ngày dự kiến mua, ISO YYYY-MM-DD, chỉ khi cụm thời gian rõ"
    )
    purchase_date_quote: str | None = Field(default=None, description=Q)
    models: list[str] = Field(default=[], description='Tên mẫu xe khách quan tâm được nhắc trong tin, vd. ["VF 6"]')
    test_drive_quote: str | None = Field(default=None, description="Chỉ khi ĐÃ lái thử: " + Q)
    test_drive_model: str | None = None
    deposit_quote: str | None = Field(default=None, description="Chỉ khi ĐÃ đặt cọc: " + Q)
    deposit_model: str | None = None
    deposit_cancelled_quote: str | None = Field(default=None, description="Chỉ khi ĐÃ huỷ cọc: " + Q)
    contact_outcome: Literal["answered", "no_answer", "rejected"] | None = Field(
        default=None, description="Kết quả lần liên lạc vừa rồi"
    )
    contact_quote: str | None = Field(default=None, description=Q)

    def as_claims(self) -> dict:
        signals = [
            {"field": field, "value": value, "quote": quote or ""}
            for field, value, quote in (
                ("finance", self.finance, self.finance_quote),
                ("co_decider", self.co_decider, self.co_decider_quote),
                ("expected_purchase_date", self.purchase_date, self.purchase_date_quote),
            )
            if value
        ]
        events = [
            {"type": kind, "model": model, "quote": quote, "outcome": outcome}
            for kind, quote, model, outcome in (
                ("test_drive", self.test_drive_quote, self.test_drive_model, None),
                ("deposit", self.deposit_quote, self.deposit_model, None),
                ("deposit_cancelled", self.deposit_cancelled_quote, None, None),
                ("contact", self.contact_quote, None, self.contact_outcome),
            )
            if quote
        ]
        models = [{"name": name, "quote": ""} for name in self.models]
        return {"signals": signals, "models": models, "events": events}


class FindLeadsArgs(BaseModel):
    name: str | None = Field(default=None, description="Tên gọi, không kèm anh/chị, vd. Minh")
    salutation: Literal["anh", "chị"] | None = None
    code: int | None = Field(default=None, description="Mã khách, vd. 12 cho #12")


class NoteArgs(Facts):
    lead_id: int


class CreateArgs(Facts):
    name: str = Field(description="Tên gọi của khách mới như trong tin nhắn, không kèm anh/chị")
    salutation: Literal["anh", "chị"] | None = Field(default=None, description="Xưng hô trong tin nhắn: anh / chị")


class LeadArgs(BaseModel):
    lead_id: int


class PurchaseArgs(BaseModel):
    lead_id: int
    model: str | None = Field(default=None, description="Mẫu xe đã mua, nếu tin nhắn nói")
    quote: str = Field(description="Chuỗi con nguyên văn nói khách đã mua / nhận xe")


class AskArgs(BaseModel):
    lead_id: int
    question: str


class SearchArgs(BaseModel):
    milestone: Literal["test_drive", "deposit", "deposit_cancelled", "contact"] | None = None
    since_days: int | None = Field(
        default=None,
        description="Mốc trong N ngày qua. Câu không nêu thời gian thì để trống (cọc: mọi cọc còn hiệu lực; mốc khác: 7 ngày)",
    )
    tier: Literal["hot", "warm", "cold"] | None = Field(
        default=None, description="Câu nhắc khách hot / warm / cold thì BẮT BUỘC điền"
    )
    pickup: Literal["today", "tomorrow", "this_week", "next_week"] | None = Field(
        default=None,
        description="Khách đã cọc hẹn lấy / nhận / giao xe: today, tomorrow, this_week, next_week (gạch dưới, "
        "không điền milestone)",
    )
    model: str | None = Field(
        default=None,
        description='Mẫu xe: có milestone / pickup → mốc của mẫu đó ("đặt cọc VF 5"); không → khách quan tâm mẫu đó',
    )
    no_contact_days: int | None = Field(default=None, description="Khách chưa được liên lạc trong N ngày qua")


class InventoryArgs(BaseModel):
    model: str | None = Field(default=None, description="Tên mẫu xe; bỏ trống để xem tổng mọi mẫu")
    color: str | None = None


class PromotionArgs(BaseModel):
    model: str | None = Field(default=None, description="Tên mẫu xe")
    lead_id: int | None = Field(default=None, description="Khuyến mại theo mẫu xe khách này quan tâm")


class RespondArgs(BaseModel):
    kind: Literal["write", "lookup", "clarify", "refuse", "help"]
    reason: Literal["which_lead", "lead_not_found", "create_missing", "out_of_scope", "none"] = "none"


class RespondLeadArgs(RespondArgs):
    lead: str | None = Field(
        default=None,
        description="kind=write / lookup có danh sách, tồn kho, khuyến mại: MỘT câu dẫn tiếng Việt ≤ 30 từ nói ý nghĩa "
        "cho tư vấn viên, không xưng hô, chỉ dùng số và tên có trong kết quả tool",
    )


class ExplainArgs(BaseModel):
    lead_id: int | None = Field(default=None, description="Khi hỏi về điểm / hạng của một khách cụ thể")
    topic: Literal["finance", "co_decider", "interested_models", "milestones", "contact", "urgency"] | None = Field(
        default=None,
        description="Khi hỏi về một quy tắc: finance (tài chính) · co_decider (người cùng quyết) · interested_models "
        "(mẫu xe quan tâm) · milestones (lái thử, cọc) · contact (liên lạc) · urgency (thời điểm mua). "
        "Câu hỏi nêu cả khách lẫn yếu tố thì truyền cả lead_id và topic trong MỘT lần gọi",
    )


class NoArgs(BaseModel):
    pass


def lead_ask(kind: str) -> str:
    """What a tool result tells the agent to end with; asks for the lead sentence when it is on (ADR-053)."""
    if get_settings().chat_lead_sentence:
        return f"gọi respond(kind={kind}, lead=MỘT câu ≤ 30 từ, chỉ nói điều có trong kết quả tool này)"
    return f"gọi respond(kind={kind})"


def lookup_end() -> str:
    """Off: lookup results stay as before (no ending); on: ask for the lead sentence (ADR-053)."""
    return f" Dừng, {lead_ask('lookup')}." if get_settings().chat_lead_sentence else ""


ALREADY = "ĐÃ GHI XONG ở lần gọi trước, KHÔNG gọi lại; gọi respond(kind=write) để kết thúc. Đã ghi cho"


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").replace("\xa0", " ")).strip().lower()


def kept_claims(claims: Claims) -> list[dict]:
    """The claims the citation check kept, each with the quote it stands on (proposal flow-detail)."""
    items = [
        {
            "kind": "Tín hiệu",
            "what": f"{FIELD_LABEL.get(s.field, s.field)}: {value_label(s.field, s.value)}",
            "quote": s.quote,
        }
        for s in claims.signals
    ]
    items += [{"kind": "Dòng xe", "what": m.name, "quote": m.quote} for m in claims.models]
    items += [{"kind": "Bỏ dòng xe", "what": m.name, "quote": m.quote} for m in claims.dropped_models]
    items += [
        {
            "kind": "Mốc",
            "what": " · ".join(
                x for x in (EVENT_LABEL.get(e.type, e.type), e.outcome, e.model, e.day and f"{e.day:%d/%m}") if x
            ),
            "quote": e.quote,
        }
        for e in claims.events
    ]
    return items


def build_tools(ctx: TurnContext) -> list[BaseTool]:
    db, today = ctx.db, ctx.today

    def named(lead: Lead) -> bool:
        text = _norm(ctx.masked)
        if re.search(rf"(#|mã\s*(khách\s*)?)\s*{lead.id}(?!\d)", text):
            return True
        name = (lead.display_name or "").split(" ", 1)[-1]
        # "anh Viet" typed without diacritics still names Anh Việt (A2.7); a note with them keeps them ("định").
        return bool(name) and bool(fold.search(rf"(?<!\w){re.escape(name)}(?!\w)", text))

    def guard(lead_id: int, claims: Claims | None = None, mode: str = "note") -> tuple[Lead | None, str | None]:
        """The lead must be named in THIS message (code or name), never taken from earlier turns."""
        lead = db.get(Lead, lead_id)
        if lead is None or lead.status == "invalid":
            ctx.blocks.append(notice("lead_not_found"))
            return None, f"Không có khách #{lead_id}. Dừng, respond(kind=clarify)."
        if not named(lead):
            ctx.guardrails.append("lead_not_named")
            return None, (
                f"Khách #{lead.id} không được nêu tên hay mã trong tin nhắn này. KHÔNG làm gì; "
                "respond(kind=clarify, reason=which_lead)."
            )
        code_given = re.search(rf"(#|mã\s*(khách\s*)?)\s*{lead.id}(?!\d)", _norm(ctx.masked))
        if not code_given:
            same = find_leads(db, LeadRef(name=(lead.display_name or "").split(" ", 1)[-1]))
            if len(same) > 1:
                ctx.guardrails.append("same_name")
                payload = {
                    "mode": mode,
                    "claims": claims.model_dump(mode="json") if claims else None,
                    "message_id": ctx.message.id,
                }
                ops.choose(
                    ctx, f"Có {len(same)} khách tên {lead.display_name}, bạn muốn nói khách nào?", same, payload, False
                )
                return None, "Trùng tên: đã hiện nút cho tư vấn viên chọn. Dừng, respond(kind=clarify)."
        return lead, None

    def checked(lead: dict, facts: dict) -> Claims:
        data = {"lead": lead, **Facts.model_validate(facts).as_claims()}
        with ctx.track("check", "Kiểm trích dẫn") as info:
            claims = check_claims(data, ctx.masked, today, ctx.catalog)
            kept = {"signals": len(claims.signals), "models": len(claims.models), "events": len(claims.events)}
            info["detail"] = {"kept": kept, "items": kept_claims(claims), "dropped": claims.dropped}
        ctx.dropped += claims.dropped
        return claims

    def find_leads_tool(name: str | None = None, salutation: str | None = None, code: int | None = None) -> str:
        found = find_leads(db, LeadRef(name=name, salutation=salutation, code=code))
        if not found:
            return "Không tìm thấy khách nào."
        listed = "\n".join(f"#{x.id}: {label(db, x)}{' (đang ẩn)' if x.hidden_at else ''}" for x in found)
        if len(found) > 1 and code is None:  # the tool's guard shows the pick buttons and keeps the message (eval C05)
            ctx.same_name = found[0].id
            listed += (
                f"\nTrùng tên, KHÔNG tự chọn và KHÔNG hỏi bằng respond: gọi tiếp tool định dùng với lead_id={found[0].id}"
                " — hệ thống tự hiện nút cho tư vấn viên chọn đúng khách."
            )
        return listed

    def stable(tool: str, lead: object, facts: dict) -> dict:
        """The first reading of this message for this lead wins (ADR-033): same note → same score."""
        key = cache.facts_key(ctx.model, tool, lead, ctx.masked)
        first = cache.get(db, key)
        if first is not None:
            if first != facts:
                ctx.guardrails.append("facts_from_cache")
            return first
        cache.put(db, key, "facts", facts, ctx.message.id if ctx.message else None)
        return facts

    def record_note(lead_id: int, **facts) -> str:
        claims = checked({}, stable("record_note", lead_id, facts))
        lead, problem = guard(lead_id, claims)
        if problem:
            return problem
        if lead.id in ctx.written:
            return f"{ALREADY} khách #{lead.id}."
        if lead.hidden_at:
            payload = {"mode": "note", "claims": claims.model_dump(mode="json"), "message_id": ctx.message.id}
            ops.choose(ctx, f"{lead.display_name} (#{lead.id}) đang bị ẩn. Hiện lại và ghi?", [lead], payload, False)
            return "Khách đang ẩn: đã hỏi tư vấn viên có hiện lại không. Dừng, respond(kind=clarify)."
        raw = ctx.existing_raw if ctx.existing_raw is not None and ctx.existing_raw.lead_id == lead.id else None
        result = ops.note(ctx, lead, claims, raw=raw)
        dropped = f" Bỏ claim không khớp: {'; '.join(claims.dropped)}." if claims.dropped else ""
        return f"{result}{dropped} XONG — không gọi lại record_note; {lead_ask('write')}."

    def duplicates(name: str | None, salutation: str | None) -> list[Lead]:
        """Existing leads that look like the new one: phone → Zalo / Messenger → same name (ADR-035)."""
        found: list[Lead] = []
        for field in ("phone", "zalo", "messenger"):
            value = ctx.contacts.get(field)
            if value:
                for row in db.scalars(select(LeadContact).where(getattr(LeadContact, field) == value)):
                    lead = db.get(Lead, row.lead_id)
                    if lead and lead.status != "invalid" and lead not in found:
                        found.append(lead)
        if not found and name:
            found = [x for x in find_leads(db, LeadRef(name=name, salutation=salutation)) if x.status != "invalid"]
        return found

    def create_lead(name: str, salutation: str | None = None, **facts) -> str:
        """US-03: a name from the message, a contact in [..], a need (model or purpose)."""
        if ctx.written:
            return f"{ALREADY} khách mới."
        claims = checked({"name": name, "salutation": salutation}, stable("create_lead", name, facts))
        channels = {k: v for k, v in ctx.contacts.items() if k in writes.CHANNELS}
        if not claims.lead.name or not channels:
            ctx.guardrails.append("create_missing")
            missing = [x for x, ok in (("tên", claims.lead.name), ("kênh liên lạc", channels)) if not ok]
            ctx.blocks.append(notice("create_missing"))
            return f"KHÔNG tạo: thiếu {', '.join(missing)}. Dừng, respond(kind=clarify, reason=create_missing)."
        same = duplicates(claims.lead.name, claims.lead.salutation)
        if same:
            ctx.guardrails.append("duplicate")
            payload = {"mode": "create", "claims": claims.model_dump(mode="json"), "message_id": ctx.message.id}
            ops.choose(ctx, "Khách này có thể đã có trong hệ thống. Có phải một trong số này?", same, payload, True)
            return "Có thể trùng khách: đã hiện thẻ đối chiếu cho tư vấn viên chọn. Dừng, respond(kind=clarify)."
        if not claims.models and not ops.has_need(ctx):
            ctx.guardrails.append("create_missing")
            ctx.blocks.append(notice("create_missing"))
            return "KHÔNG tạo: thiếu nhu cầu (mẫu xe hoặc mục đích mua). Dừng, respond(kind=clarify, reason=create_missing)."
        return f"{ops.create(ctx, claims)} XONG — không gọi lại create_lead; {lead_ask('write')}."

    def confirm_lead_op(lead_id: int, op: str) -> str:
        if op == "hide" and not fold.search(HIDE_ASKED, ctx.masked):
            ctx.guardrails.append("hide_not_asked")  # "đừng gọi làm phiền nữa" is a refusal, not "ẩn" (golden 17/10)
            return (
                "Tin không bảo ẩn / xoá khách: KHÔNG ẩn. Tin kể kết quả liên lạc (khách từ chối, dặn đừng gọi nữa) "
                "→ record_note với contact_outcome=rejected."
            )
        lead = db.get(Lead, lead_id)
        if lead is None:
            ctx.blocks.append(notice("lead_not_found"))
            return "Không có khách này."
        if not named(lead):
            ctx.guardrails.append("lead_not_named")
            return "Khách không được nêu trong tin nhắn. KHÔNG làm gì; respond(kind=clarify, reason=which_lead)."
        titles = {
            "hide": f"Ẩn {lead.display_name} (#{lead.id}) khỏi danh sách? Dữ liệu vẫn giữ nguyên, không xoá.",
            "restore": f"Hiện lại {lead.display_name} (#{lead.id})? Giữ toàn bộ lịch sử.",
            "invalid": f"Đánh dấu {lead.display_name} (#{lead.id}) là không hợp lệ (trùng / rác)?",
        }
        done = {
            "hide": f"Đã ẩn {lead.display_name} (#{lead.id})",
            "restore": f"Đã hiện lại {lead.display_name} (#{lead.id})",
            "invalid": f"Đã đánh dấu {lead.display_name} (#{lead.id}) không hợp lệ",
        }
        payload = {"lead_id": lead.id, "op": op, "message_id": ctx.message.id}
        ops.confirm(ctx, "visibility", payload, titles[op], [], done[op])
        ctx.touch(lead.id)
        return "Đã hiện nút xác nhận. Dừng, respond(kind=clarify)."

    def record_purchase(lead_id: int, quote: str, model: str | None = None) -> str:
        lead, problem = guard(lead_id, mode="purchase")
        if problem:
            return problem
        span = fold.find(quote, ctx.masked)
        quote = ctx.masked[span[0] : span[1]] if span else quote  # the note's own spelling (A2.7)
        ok = span is not None and fold.search(CHECKS[("purchased", None)], quote)
        if not ok or fold.search(NOT_YET, quote):
            ctx.dropped.append(f"purchase «{quote}»")
            return "Trích dẫn không cho thấy khách ĐÃ mua / nhận xe. KHÔNG ghi."
        name = model_name(model, ctx.catalog) if model else None
        payload = {"lead_id": lead.id, "model": name, "quote": quote, "message_id": ctx.message.id}
        details = [{"label": "Mốc", "old": "", "new": f"đã mua {name or 'xe'}"}]
        ops.confirm(
            ctx,
            "purchase",
            payload,
            f"Ghi {lead.display_name} (#{lead.id}) đã mua xe?",
            details,
            f"Đã ghi {lead.display_name} (#{lead.id}) đã mua xe",
        )
        ctx.touch(lead.id)
        return "Đã hiện nút xác nhận. Dừng, respond(kind=clarify)."

    def ask_about_lead(lead_id: int, question: str) -> str:
        lead, problem = guard(lead_id, mode="ask")
        if problem:
            return problem
        ctx.touch(lead.id)
        try:
            with ctx.track("answer", "Đọc ghi chú, trả lời", ai=True) as info:
                answer, citations = reads.answer_about_lead(db, lead, question, ctx.llm)
                quotes = [f"[{c.date} · {c.source}] {c.quote}" for c in citations]
                info["detail"] = {"question": question, "answer": answer, "citations": quotes}
        except Exception:
            log.exception("answer about lead %s failed", lead.id)
            ctx.blocks.append(reads.latest_notes_block(db, lead))
            return "Lỗi AI khi trả lời: đã hiện 3 ghi chú gần nhất. Dừng, respond(kind=lookup)."
        if not answer:
            ctx.blocks.append(notice("no_answer"))
            return "Chưa có ghi chép. Dừng, respond(kind=lookup)."
        ctx.blocks.append(
            {
                "kind": "answer",
                "text": f"{lead.display_name} (#{lead.id}): {answer}",
                "citations": [c.model_dump() for c in citations],
            }
        )
        return f"Đã trả lời từ {len(citations)} trích dẫn."

    def search_leads(
        milestone: str | None = None,
        since_days: int | None = None,
        tier: str | None = None,
        pickup: str | None = None,
        model: str | None = None,
        no_contact_days: int | None = None,
    ) -> str:
        name = model_name(model, ctx.catalog) if model else None
        if model and not name:
            ctx.blocks.append(
                {
                    "kind": "notice",
                    "level": "info",
                    "code": "model_not_found",
                    "text": f'Không tìm thấy mẫu "{model}" trong danh mục ({", ".join(ctx.catalog)}).',
                }
            )
            return "Không có mẫu này."
        f = LeadFilter(
            milestone=milestone,
            since_days=since_days,
            tier=tier,
            pickup=pickup,
            model=name,
            no_contact_days=no_contact_days,
        )
        what, leads = reads.filter_leads(db, f, today)
        items = [{"lead_id": x.id, "label": label(db, x), "tier": x.current_tier} for x in leads[:30]]
        title = f"{len(leads)} khách {what}" if leads else f"Không có khách nào {what}."
        ctx.blocks.append({"kind": "lead_list", "title": title, "items": items})
        return f"{len(leads)} khách.{lookup_end()}"

    def get_inventory(model: str | None = None, color: str | None = None) -> str:
        if not model:
            totals = ", ".join(f"{m.name}: {m.total_qty}" for m in inventory_summary(db))
            ctx.blocks.append({"kind": "answer", "text": f"Tồn kho theo mẫu — {totals}.", "citations": []})
            return f"Đã liệt kê tổng.{lookup_end()}"
        name = model_name(model, ctx.catalog) or model
        stock = inventory_summary(db, name)
        if not stock:
            ctx.blocks.append(
                {
                    "kind": "notice",
                    "level": "info",
                    "code": "model_not_found",
                    "text": f'Không tìm thấy mẫu "{model}" trong danh mục ({", ".join(ctx.catalog)}).',
                }
            )
            return "Không có mẫu này."
        m = stock[0]
        colors = [c for c in m.colors if not color or _norm(color) in _norm(c.color)]
        if color and not colors:
            ctx.blocks.append(
                {
                    "kind": "notice",
                    "level": "info",
                    "code": "color_not_offered",
                    "text": f"{m.name} không có màu {color} (các màu có: {', '.join(c.color for c in m.colors)}).",
                }
            )
            return "Mẫu không có màu này."
        ctx.blocks.append(
            {
                "kind": "inventory",
                "model": m.name,
                "colors": [
                    {"color": c.color, "hex": c.hex, "price": c.price, "stock_qty": c.stock_qty} for c in colors
                ],
            }
        )
        return f"Đã liệt kê {len(colors)} màu.{lookup_end()}"

    def get_promotions(model: str | None = None, lead_id: int | None = None) -> str:
        names: list[str] = []
        if lead_id is not None:
            lead, problem = guard(lead_id, mode="ask")
            if problem:
                return problem
            names = list(
                db.scalars(
                    select(CarModel.name)
                    .join(LeadInterestedModel, LeadInterestedModel.car_model_id == CarModel.id)
                    .where(LeadInterestedModel.lead_id == lead.id, LeadInterestedModel.removed_at.is_(None))
                )
            )
        elif model:
            names = [model_name(model, ctx.catalog) or model]
        ids = {name: db.scalars(select(CarModel.id).where(CarModel.name == name)).first() for name in names}
        promos = (
            list_promotions(db, today)
            if not names
            else [p for car_id in ids.values() if car_id for p in list_promotions(db, today, car_model_id=car_id)]
        )
        seen, items = set(), []
        for p in promos:
            if p.id not in seen:
                seen.add(p.id)
                item = p.model_dump(mode="json")
                item["models"] = item.pop("applies_to")
                items.append(item)
        ctx.blocks.append({"kind": "promotions", "items": items})
        return f"{len(items)} khuyến mại.{lookup_end()}"

    def explain_score(lead_id: int | None = None, topic: str | None = None) -> str:
        """Why a score / a rule, in words only (ADR-014): never points, weights or the barem version."""
        barem = load_barem(get_settings().barem_version)
        parts = []
        if lead_id is not None:
            lead, problem = guard(lead_id, mode="ask")
            if problem:
                return problem
            ctx.touch(lead.id)
            latest = db.scalars(
                select(Score).where(Score.lead_id == lead.id).order_by(Score.computed_at.desc(), Score.id.desc())
            ).first()
            contributions = (latest.breakdown or {}).get("contributions", []) if latest else []
            tier = lead.current_tier or "chưa chấm"
            if topic:  # one lead, one group: a short sentence about this lead only
                models = get_lead_card(db, lead.id).interested_models
                text = explain_lead_topic(barem, topic, contributions, models)
                parts.append(f"**{lead.display_name} (#{lead.id})** {text} Hạng hiện tại: **{tier}**.")
            else:
                top = explain_contributions(contributions)
                lines = [f"**{lead.display_name} (#{lead.id})** đang ở hạng {tier}."]
                lines.append(f"- Yếu tố thay đổi điểm nhiều nhất: {', '.join(top)}" if top else "- Chưa có yếu tố nào.")
                change = next((x for x in lead_timeline(db, lead.id) if x.kind == "tier"), None)
                if change:
                    lines.append(f"- Đổi hạng gần nhất ({change.at:%d/%m}): {change.title.removeprefix('Hạng: ')}")
                parts.append("\n".join(lines))
        elif topic:
            parts.append(explain_topic(barem, topic))
        if not parts:
            parts = [explain_topic(barem, t) for t in TOPICS]
        ctx.blocks.append({"kind": "answer", "text": "\n\n".join(parts), "citations": []})
        return "Đã giải thích bằng lời. Dừng, respond(kind=lookup)."

    def undo_last() -> str:
        from src.agents.chat import service  # the service imports this module

        reply = service.undo_last(db, ctx.session_id, today, commit=False)
        ctx.blocks += reply.blocks
        ctx.lead_ids += [i for i in reply.lead_ids if i not in ctx.lead_ids]
        return reply.text

    def respond(kind: str, reason: str = "none", lead: str | None = None) -> str:
        return "ok"

    def tool(func, name: str, schema: type[BaseModel], description: str) -> BaseTool:
        return StructuredTool.from_function(func=func, name=name, description=description, args_schema=schema)

    return [
        tool(find_leads_tool, "find_leads", FindLeadsArgs, "Tìm khách theo tên gọi hoặc mã; trả về mã và nhãn."),
        tool(
            record_note,
            "record_note",
            NoteArgs,
            "Ghi tin nhắn này cho MỘT khách đã có: lưu nguyên văn, tín hiệu, mẫu xe quan tâm, mốc ĐÃ xảy ra, kênh "
            "liên lạc ([SĐT]/[ZALO]/[MESSENGER] do hệ thống tự đọc), chấm lại điểm. Gọi kể cả khi không có tín hiệu.",
        ),
        tool(create_lead, "create_lead", CreateArgs, "Tạo khách mới — CHỈ khi tin nhắn nói rõ là khách mới."),
        tool(record_purchase, "record_purchase", PurchaseArgs, "Khách ĐÃ mua / nhận xe (hỏi xác nhận bằng nút)."),
        tool(
            lambda lead_id: confirm_lead_op(lead_id, "hide"),
            "hide_lead",
            LeadArgs,
            "Ẩn khách khỏi danh sách khi tư vấn viên muốn 'xoá' (không xoá dữ liệu; hỏi xác nhận).",
        ),
        tool(
            lambda lead_id: confirm_lead_op(lead_id, "restore"),
            "restore_lead",
            LeadArgs,
            "Hiện lại khách đang ẩn (hỏi xác nhận).",
        ),
        tool(
            lambda lead_id: confirm_lead_op(lead_id, "invalid"),
            "mark_invalid",
            LeadArgs,
            "Đánh dấu khách không hợp lệ: trùng hoặc rác (hỏi xác nhận).",
        ),
        tool(ask_about_lead, "ask_about_lead", AskArgs, "Trả lời câu hỏi về một khách từ các ghi chép đã lưu."),
        tool(
            search_leads,
            "search_leads",
            SearchArgs,
            "Lọc khách theo mốc trong N ngày qua, hạng, mẫu xe, số ngày chưa liên lạc, hoặc khách đã cọc theo ngày hẹn lấy xe.",
        ),
        tool(get_inventory, "get_inventory", InventoryArgs, "Tồn kho, giá theo màu của một mẫu xe, hoặc tổng mọi mẫu."),
        tool(get_promotions, "get_promotions", PromotionArgs, "Khuyến mại còn hiệu lực theo mẫu xe hoặc theo khách."),
        tool(
            explain_score,
            "explain_score",
            ExplainArgs,
            "Giải thích bằng lời vì sao một khách có điểm / hạng như vậy, hoặc vì sao một yếu tố làm tăng / giảm điểm "
            "(vd. 'vì sao quan tâm thêm VF Wild lại bị trừ điểm', 'sao anh Minh tụt hạng'). Không bao giờ nêu con số.",
        ),
        tool(undo_last, "undo_last", NoArgs, "Hoàn tác lệnh ghi gần nhất trong phiên chat."),
        tool(
            respond,
            "respond",
            RespondLeadArgs if get_settings().chat_lead_sentence else RespondArgs,
            "LUÔN gọi cuối cùng để kết thúc lượt. kind: write (đã ghi) · lookup (đã tra) · clarify (cần tư vấn viên "
            "trả lời / bấm nút) · refuse (ngoài phạm vi, reason=out_of_scope) · help (tư vấn viên hỏi làm được gì).",
        ),
    ]
