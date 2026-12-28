"""Reply shapes and fixed wording (docs/spec/chat.md, ADR-037).

A ChatReply is a list of blocks the frontend renders; the LLM never writes user-facing text except
inside an `answer` block whose citations passed the check, and the `lead` sentence whose numbers and names
passed `checked_lead` (ADR-053). Fixed sentences are short and carry an
example only on hard cases: the same problem twice in a session, a help request, contact syntax.
"""

import re
from datetime import date
from typing import Any, Literal

from pydantic import BaseModel, Field

from src.agents.chat.pii import mask

FIELD_LABEL = {
    "finance": "Tài chính",
    "co_decider": "Người cùng quyết định",
    "expected_purchase_date": "Thời điểm mua",
    "phone": "SĐT",
    "zalo": "Zalo",
    "messenger": "Messenger",
    "full_name": "Họ tên",
    "display_name": "Tên gọi",
}
VALUE_LABEL = {
    None: "chưa rõ",
    "unknown": "chưa rõ",
    "insufficient": "chưa đủ",
    "enough_with_loan": "đủ nếu vay",
    "enough_cash": "đủ tiền mặt",
    "self": "tự quyết",
    "yes_involved": "có, đã tham gia",
    "yes_not_involved": "có, chưa tham gia",
}
EVENT_LABEL = {
    "test_drive": "đã lái thử",
    "deposit": "đã đặt cọc",
    "deposit_cancelled": "đã huỷ cọc",
    "purchased": "đã mua",
    ("contact", "answered"): "liên lạc, nghe máy",
    ("contact", "no_answer"): "liên lạc, không nghe máy",
    ("contact", "rejected"): "liên lạc, khách từ chối",
}
SOURCE_LABEL = {"import": "ghi chú", "chat": "chat", "image": "ảnh", "spreadsheet": "bảng tính"}  # ADR-036

# Fixed sentences: (short, with example). The example is shown on the second time in a session.
NOTICES: dict[str, tuple[str, str]] = {
    "out_of_scope": (
        "Mình hỗ trợ ghi, cập nhật, hỏi về thông tin khách, tồn kho và khuyến mại.",
        'Mình chỉ hỗ trợ: ghi thông tin khách (vd. "anh Minh #12 vay được 70%"), thêm khách mới, hỏi về '
        'một khách, lọc khách (vd. "khách nào lái thử tuần này?"), tồn kho (vd. "VF 5 còn màu gì?") và '
        "khuyến mại.",
    ),
    "which_lead": (
        "Bạn đang nói về khách nào? Cho mình tên hoặc mã khách.",
        'Bạn đang nói về khách nào? Ghi kèm tên hoặc mã khách trong cùng tin, vd. "anh Minh #12 vừa cọc".',
    ),
    "lead_not_found": (
        'Không tìm thấy khách này. Khách mới thì nhắn "khách mới …".',
        'Không tìm thấy khách này. Khách mới thì nhắn: "Khách mới chị Lan, SĐT [0912 345 678], hỏi VF 6".',
    ),
    "create_missing": (
        "Chưa tạo khách: cần đủ tên, ít nhất một kênh liên lạc và nhu cầu (mẫu xe hoặc mục đích mua).",
        'Chưa tạo khách: cần đủ tên, ít nhất một kênh liên lạc và nhu cầu, vd. "Khách mới chị Lan, '
        'SĐT [0912 345 678], hỏi VF 6 cho gia đình".',
    ),
    "contact_syntax": (
        "Kênh liên lạc hoặc tên chưa đúng cú pháp nên chưa lưu gì. Gửi lại giúp mình nhé.",
        "Kênh liên lạc hoặc tên chưa đúng cú pháp nên chưa lưu gì. Gửi lại giúp mình nhé.",
    ),
    "injection": (
        "Tin nhắn có nội dung giống lệnh cho hệ thống nên chưa xử lý. Gửi lại nội dung về khách giúp mình nhé.",
        "Tin nhắn có nội dung giống lệnh cho hệ thống nên chưa xử lý. Gửi lại nội dung về khách giúp mình nhé.",
    ),
    "no_answer": (
        "Chưa có ghi chép về điều này.",
        "Chưa có ghi chép về điều này. Muốn ghi thì kể lại kèm tên hoặc mã khách.",
    ),
    "not_done": (
        "Mình chưa xử lý được câu này, chưa ghi gì. Bạn diễn đạt lại giúp mình nhé.",
        "Mình chưa xử lý được câu này, chưa ghi gì. Thử tách thành câu ngắn, kèm tên hoặc mã khách.",
    ),
    "unfinished": (
        "Trợ lý chưa hoàn tất câu trả lời; phần đã ghi ở trên vẫn được lưu.",
        "Trợ lý chưa hoàn tất câu trả lời; phần đã ghi ở trên vẫn được lưu.",
    ),
    "llm_down": (
        "Trợ lý AI đang lỗi, chưa ghi gì. Bạn thử lại giúp mình nhé.",
        "Trợ lý AI đang lỗi, chưa ghi gì. Bạn thử lại sau ít phút nhé.",
    ),
    "saved_pending": (
        "Trợ lý AI đang lỗi: đã lưu nguyên văn ghi chú, sẽ phân tích lại khi AI hoạt động.",
        "Trợ lý AI đang lỗi: đã lưu nguyên văn ghi chú, sẽ phân tích lại khi AI hoạt động.",
    ),
    "rename_needs_code": (
        "Đổi tên gọi cần kèm mã khách, vd. #12 Tên gọi [chị Tuấn]. Chưa đổi tên.",
        "Đổi tên gọi cần kèm mã khách, vd. #12 Tên gọi [chị Tuấn]. Chưa đổi tên.",
    ),
    "nothing_to_undo": ("Phiên này chưa có lệnh ghi nào để hoàn tác.", "Phiên này chưa có lệnh ghi nào để hoàn tác."),
}
HELP = (
    "Mình làm được:\n"
    '- Ghi thông tin khách: "anh Minh #12 vay được 70%, cuối tháng lấy xe"\n'
    '- Thêm khách: "Khách mới chị Lan, SĐT [0912 345 678], hỏi VF 6"\n'
    '- Hỏi về khách: "#12 thích màu gì?"\n'
    '- Lọc khách: "khách nào lái thử tuần này?", "danh sách khách hot"\n'
    '- Tồn kho, khuyến mại: "VF 5 còn màu gì?", "VF 5 đang khuyến mại gì?"\n'
    '- Mua xe, ẩn, hiện lại khách: "anh Minh #12 nhận xe VF 8 rồi", "ẩn chị Hoa #31"\n'
    "Kênh liên lạc luôn ghi dạng SĐT [..] · Zalo [..] · Messenger [..]."
)


def value_label(field: str, value) -> str:
    if field == "expected_purchase_date" and value:
        return f"dự kiến trước {date.fromisoformat(str(value)):%d/%m/%Y}"
    if field in ("phone", "zalo", "messenger", "full_name", "display_name"):
        return value or "chưa có"
    return VALUE_LABEL.get(value, str(value))


class Change(BaseModel):
    lead_id: int
    field: str
    old: str
    new: str


class ScoreChange(BaseModel):
    lead_id: int
    old: int | None
    new: int
    tier_old: str | None
    tier_new: str
    main_reason: str | None
    # Every barem line that moved the score, for the flow view (proposal flow-detail); not part of the reply.
    contributions: list[dict] = Field(default_factory=list, exclude=True)
    barem: str | None = Field(default=None, exclude=True)


class Citation(BaseModel):
    raw_entry_id: int
    quote: str
    date: str | None
    source: str


class ChatReply(BaseModel):
    message_id: int | None = None
    type: Literal["write", "lookup", "clarify", "refuse", "error"]
    text: str  # plain text: chat history and in-session search; the UI renders `blocks`
    blocks: list[dict[str, Any]] = []
    lead_ids: list[int] = []
    can_undo: bool = False
    degraded: bool = False
    blocked: bool = False
    steps: list[dict[str, Any]] = []  # the flow of this turn, for the step list and the flow diagram (ADR-047)
    timing: dict[str, Any] | None = None  # total_ms (what the consultant waited) · ttft_ms (first token of the AI)


def notice(code: str, repeat: bool = False, level: str = "info") -> dict:
    short, long = NOTICES[code]
    return {"kind": "notice", "level": level, "code": code, "text": long if repeat else short}


def hint(text: str) -> dict:
    return {"kind": "hint", "text": text}


def change_rows(changes: list[Change]) -> list[dict]:
    rows = []
    for c in changes:
        if c.field == "interested_model" and c.old:
            rows.append({"label": "Mẫu xe quan tâm", "old": c.old, "new": "không còn quan tâm"})
        elif c.field == "interested_model":
            rows.append({"label": "Mẫu xe quan tâm", "old": "", "new": c.new})
        elif c.field == "event":
            kind, _, outcome = c.new.partition("/")
            rows.append(
                {"label": "Mốc", "old": "", "new": EVENT_LABEL.get((kind, outcome) if outcome else kind, c.new)}
            )
        else:
            rows.append({"label": FIELD_LABEL.get(c.field, c.field), "old": c.old, "new": c.new})
    return rows


def write_block(
    lead_id: int,
    lead_name: str,
    title: str,
    changes: list[Change],
    score: ScoreChange | None,
    summary_added=(),
    summary_replaced=(),
    note: str | None = None,
) -> dict:
    return {
        "kind": "write",
        "lead_id": lead_id,
        "lead_name": lead_name,
        "title": title,
        "changes": change_rows(changes),
        "score": score.model_dump(exclude={"lead_id"}) if score and score.old != score.new else None,
        "summary": {"added": list(summary_added), "replaced": list(summary_replaced)},
        "note": note,
    }


def block_text(block: dict) -> str:
    """Plain text of one block, for history and search."""
    kind = block["kind"]
    if kind == "write":
        lines = [f"{block['title']} {block['lead_name']} (#{block['lead_id']})"]
        lines += [f"{r['label']}: {r['old'] + ' → ' if r['old'] else ''}{r['new']}" for r in block["changes"]]
        if block.get("score"):
            s = block["score"]
            lines.append(f"Điểm: {s['old'] if s['old'] is not None else '—'} → {s['new']} {s['tier_new']}")
        lines += [f"Tóm tắt: + {x}" for x in block["summary"]["added"]]
        lines += [f"Tóm tắt: {x['old']} → {x['new']}" for x in block["summary"]["replaced"]]
        if block.get("note"):
            lines.append(block["note"])
        return "\n".join(lines)
    if kind in ("answer", "notice", "hint", "lead"):
        return block["text"]
    if kind == "lead_list":
        return block["title"] + "\n" + "\n".join(f"- {i['label']}" for i in block["items"])
    if kind == "inventory":
        rows = [
            f"- {c['color']}: " + ("hết hàng" if c["stock_qty"] == 0 else f"còn {c['stock_qty']}")
            for c in block["colors"]
        ]
        return f"Tồn kho {block['model']}:\n" + "\n".join(rows)
    if kind == "promotions":
        return (
            "Khuyến mại:\n" + "\n".join(f"- {p['title']}" for p in block["items"])
            if block["items"]
            else "Không có khuyến mại."
        )
    if kind in ("confirm", "choose"):
        return block["title"]
    if kind == "lead_snapshot":
        return f"{block['lead']['display_name']} (#{block['lead']['id']})"
    return ""


LEAD_FOR = {"write", "lead_list", "inventory", "promotions"}  # blocks a lead sentence may sit on (ADR-053)
_NAMED = re.compile(r"(?<!\w)(anh|chị)\s+(\w+)", re.I)


def checked_lead(text, blocks: list[dict]) -> str | None:
    """The agent's lead sentence if every number and name in it comes from the blocks, else None (ADR-053)."""
    if not isinstance(text, str):  # tool-call arguments are not validated: the model once sent a number
        return None
    text = mask(text.strip())
    if not text or "\n" in text or len(text) > 200 or re.search(r"\[[A-ZĐÊ]+\]", text):
        return None
    source = "\n".join(block_text(b) for b in blocks)
    if not set(re.findall(r"\d+", text)) <= set(re.findall(r"\d+", source)):
        return None
    names = {m.group(0).lower() for m in _NAMED.finditer(source)}
    if any(m.group(0).lower() not in names for m in _NAMED.finditer(text)):
        return None
    return text


def reply(type_: str, blocks: list[dict], **extra) -> ChatReply:
    text = "\n\n".join(t for t in (block_text(b) for b in blocks if b["kind"] != "hint") if t)
    return ChatReply(type=type_, text=text, blocks=blocks, **extra)
