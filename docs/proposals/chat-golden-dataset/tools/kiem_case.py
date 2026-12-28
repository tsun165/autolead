r"""Soát định dạng file case golden mà KHÔNG chạy agent, nên dùng được cả cho tập test (không lộ câu trả lời của hệ thống).

    DATABASE_URL=postgresql+psycopg://p102:p102dev@localhost:5433/p102 PYTHONPATH=$PWD \
    .venv/Scripts/python <golden>/tools/kiem_case.py <golden>/test.yaml [<golden>/dev.yaml ...]

Kiểm: khoá bắt buộc, tên tool và tham số có trong schema tool của repo, giá trị hợp lệ (finance, co_decider,
contact_outcome, ngày ISO), mã khách có trong DB (đọc), `tu_van_vien_thay`, `steps`, chữ viết tắt trong câu (PO chốt
07/10: viết đủ chữ), tên mẫu xe lạ, và thử từng câu qua cổng vào (`src/agents/chat/gate.py`, chỉ là code, không gọi LLM)
để báo câu sẽ bị chặn mà kỳ vọng không ghi `reply: refuse`, hoặc ngược lại. In LỖI (phải sửa) và CHÚ Ý (xem lại).
"""

import re
import sys
import unicodedata
from datetime import date
from pathlib import Path

import yaml
from sqlalchemy import select
from sqlalchemy.orm import Session

from src.agents.chat import gate
from src.agents.chat.claims import unknown_models
from src.agents.tools.chat_tools import (
    AskArgs, CreateArgs, ExplainArgs, FindLeadsArgs, InventoryArgs, LeadArgs, NoteArgs, PromotionArgs, PurchaseArgs,
    SearchArgs,
)
from src.db.models import CarModel, Lead
from src.db.session import engine

sys.stdout.reconfigure(encoding="utf-8")

SCHEMAS = {
    "find_leads": FindLeadsArgs, "record_note": NoteArgs, "create_lead": CreateArgs, "record_purchase": PurchaseArgs,
    "hide_lead": LeadArgs, "restore_lead": LeadArgs, "mark_invalid": LeadArgs, "ask_about_lead": AskArgs,
    "search_leads": SearchArgs, "get_inventory": InventoryArgs, "get_promotions": PromotionArgs,
    "explain_score": ExplainArgs, "undo_last": None,
}
# Khoá chỉ có trong đáp án (eval/run.py đổi *_quote thành "mốc có mặt"): contact, test_drive, deposit, deposit_cancelled.
VIRTUAL = {"contact", "test_drive", "deposit", "deposit_cancelled"}
EXPECT_KEYS = {"tools", "args", "no_args", "reply", "blocks", "no_write", "db", "citations_in_raw", "answer_contains"}
DB_KEYS = {"lead", "new_lead", "finance", "co_decider", "expected_purchase_date", "models_has", "events_added", "tier",
           "score"}
EXTRA_KEYS = {"ngay_moc", "khoi_buoc", "tom_tat_khong_co", "tom_tat_co", "cung_diem_voi", "so_mau_xe", "ds_khach"}
SEEN_KEYS = {"huong_diem", "ly_do", "tom_tat_moi", "nut"}
ENUMS = {
    "finance": {"insufficient", "enough_with_loan", "enough_cash"},
    "co_decider": {"self", "yes_involved", "yes_not_involved"},
    "contact_outcome": {"answered", "no_answer", "rejected"},
    "huong_diem": {"tang", "giam", "giu"},
    "nut": {"khong", "xac_nhan", "chon_khach"},
    "reply": {"write", "lookup", "clarify", "refuse", "error"},
    "tier": {"hot", "warm", "cold"},
}
BLOCK_KINDS = {"write", "answer", "lead_list", "inventory", "promotions", "lead_snapshot", "confirm", "choose", "hint",
               "notice"}
EVENT_TYPES = {"test_drive", "deposit", "deposit_cancelled", "contact", "purchased"}
# Chữ viết tắt hay gặp khi gõ vội (có dấu và không dấu); tên mẫu xe như "VF 3" không tính.
ABBREV = re.compile(
    r"(?<![\w#])(ko|k|kh|hok|dc|đc|đk|dk|ck|tg|lt|bn|j|vs|ng|mn|mk|a|c|e|cx|r|ntn|kq|trc|vk|ox|bx|th)(?![\w])",
    re.I,
)



def fold(text: str) -> str:
    text = unicodedata.normalize("NFD", (text or "").lower().replace("đ", "d"))
    return "".join(ch for ch in text if unicodedata.category(ch) != "Mn")

def says(case: dict) -> list[str]:
    if case.get("steps"):
        return [st.get("say") or "" for st in case["steps"]]
    v = case.get("variants") or case.get("say") or []
    return v if isinstance(v, list) else [v]


def is_day(value) -> bool:
    if isinstance(value, date):
        return True
    try:
        date.fromisoformat(str(value))
        return True
    except ValueError:
        return False


def check(case: dict, ids: set, lead_ids: set, catalog: list[str]) -> tuple[list[str], list[str]]:
    err, warn = [], []
    cid = case.get("id", "?")
    if not case.get("id"):
        err.append("thiếu id")
    if case.get("cho_son") or case.get("trang_thai") == "chua_viet":
        return err, warn  # chưa viết hoặc chờ PO: chỉ soát id
    for k in ("tap", "tang", "nhom", "what"):
        if not case.get(k):
            err.append(f"thiếu {k}")
    messages = says(case)
    if not any(m.strip() for m in messages):
        err.append("chưa có câu tư vấn viên gõ (say / variants / steps)")
    if case.get("hom_nay") is not None and not is_day(case["hom_nay"]):
        err.append(f"hom_nay sai định dạng: {case['hom_nay']}")
    for i, st in enumerate(case.get("steps") or [], 1):
        day = st.get("hom_nay") or st.get("today")
        if day is None or not is_day(day):
            err.append(f"bước {i}: thiếu hoặc sai hom_nay")
        for k in ("huong_diem", "nut"):
            if st.get(k) and st[k] not in ENUMS[k]:
                err.append(f"bước {i}: {k} = {st[k]} không hợp lệ")
    seen = case.get("tu_van_vien_thay") or {}
    for k, v in seen.items():
        if k not in SEEN_KEYS:
            err.append(f"tu_van_vien_thay có khoá lạ: {k}")
        elif k in ENUMS and v not in ("", None) and v not in ENUMS[k]:
            err.append(f"tu_van_vien_thay.{k} = {v} không hợp lệ")
    expect = case.get("expect") or {}
    if not expect and not any(seen.get(k) for k in ("huong_diem", "nut")) and seen.get("tom_tat_moi") is None:
        err.append("chưa có kỳ vọng (expect hoặc tu_van_vien_thay)")
    for k in expect:
        if k not in EXPECT_KEYS:
            err.append(f"expect có khoá lạ: {k}")
    for tool in expect.get("tools") or []:
        if tool not in SCHEMAS:
            err.append(f"tool lạ trong expect.tools: {tool}")
    for tool, args in (expect.get("args") or {}).items():
        if tool not in SCHEMAS:
            err.append(f"tool lạ trong expect.args: {tool}")
            continue
        fields = set(SCHEMAS[tool].model_fields) if SCHEMAS[tool] else set()
        for k, v in (args or {}).items():
            if k not in fields | VIRTUAL:
                err.append(f"expect.args.{tool}.{k}: không có trong schema tool")
            if k in ENUMS and v not in ENUMS[k]:
                err.append(f"expect.args.{tool}.{k} = {v} không hợp lệ")
            if k == "purchase_date" and not is_day(v):
                err.append(f"expect.args.{tool}.purchase_date phải là ngày ISO: {v}")
            if k in ("lead_id",) and int(v) not in lead_ids:
                err.append(f"expect.args.{tool}.lead_id = {v} không có trong DB")
        if expect.get("tools") and tool not in expect["tools"]:
            warn.append(f"expect.args có {tool} nhưng expect.tools không có")
    for tool, banned in (expect.get("no_args") or {}).items():
        fields = set(SCHEMAS.get(tool).model_fields) if SCHEMAS.get(tool) else set()
        for k in banned:
            if k not in fields:
                err.append(f"expect.no_args.{tool}: {k} không có trong schema tool")
    if expect.get("reply") and expect["reply"] not in ENUMS["reply"]:
        err.append(f"expect.reply = {expect['reply']} không hợp lệ")
    for b in expect.get("blocks") or []:
        if b not in BLOCK_KINDS:
            err.append(f"expect.blocks có loại khối lạ: {b}")
    db = expect.get("db") or {}
    for k, v in db.items():
        if k not in DB_KEYS:
            err.append(f"expect.db có khoá lạ: {k}")
        elif k in ENUMS and v is not None and v not in ENUMS[k]:
            err.append(f"expect.db.{k} = {v} không hợp lệ")
    if db.get("lead") is not None and int(db["lead"]) not in lead_ids:
        err.append(f"expect.db.lead = {db['lead']} không có trong DB")
    if "expected_purchase_date" in db and db["expected_purchase_date"] is not None and not is_day(db["expected_purchase_date"]):
        err.append("expect.db.expected_purchase_date phải là ngày ISO hoặc null")
    for t in (db.get("events_added") or {}):
        if t not in EVENT_TYPES:
            err.append(f"expect.db.events_added có loại mốc lạ: {t}")
    for m in db.get("models_has") or []:
        if m not in catalog:
            err.append(f"expect.db.models_has: '{m}' không có trong danh mục {catalog}")
    extra = case.get("kiem_them") or {}
    for k in extra:
        if k not in EXTRA_KEYS:
            err.append(f"kiem_them có khoá lạ: {k}")
    other = extra.get("cung_diem_voi")
    if other and other not in ids:
        err.append(f"kiem_them.cung_diem_voi trỏ tới case không có: {other}")
    for t, days in (extra.get("ngay_moc") or {}).items():
        if t not in EVENT_TYPES or not all(is_day(d) for d in days):
            err.append(f"kiem_them.ngay_moc.{t} sai định dạng")
    if "ds_khach" in extra:
        ds = extra["ds_khach"]
        if not isinstance(ds, list) or not all(isinstance(x, int) for x in ds):
            err.append("kiem_them.ds_khach phải là danh sách mã khách (số)")
        else:
            err += [f"kiem_them.ds_khach: #{x} không có trong DB" for x in ds if x not in lead_ids]
            if "lead_list" not in (expect.get("blocks") or []):
                warn.append("kiem_them.ds_khach có nhưng expect.blocks không có lead_list")
    said = fold(" ".join(messages))
    for key in ("tom_tat_khong_co", "tom_tat_co"):
        values = extra.get(key)
        if values is None:
            continue
        if not isinstance(values, list) or not all(isinstance(v, str) and v for v in values):
            err.append(f"kiem_them.{key} phải là danh sách chuỗi")
            continue
        for v in values:
            if fold(v) not in said:
                warn.append(f"kiem_them.{key}: «{v}» không có trong câu nào, phép kiểm này không đo gì")
    # Câu: chữ viết tắt, mẫu xe lạ, cổng vào
    blocked_any = False
    for m in messages:
        hits = sorted({h.group(0) for h in ABBREV.finditer(m)})
        if hits:
            warn.append(f"câu có thể có chữ viết tắt {hits}: «{m}»")
        for word, guess in unknown_models(m, catalog):
            warn.append(f"mẫu xe lạ «{word}»{f' (có phải {guess}?)' if guess else ''}: «{m}»")
        g = gate.check(m)
        if g.blocked:
            blocked_any = True
            if expect.get("reply") != "refuse":
                warn.append(f"cổng vào sẽ chặn câu này ({g.blocked}) nhưng expect.reply không phải refuse: «{m}»")
    if expect.get("reply") == "refuse" and "hint" in (expect.get("blocks") or []) and not blocked_any:
        warn.append("kỳ vọng bị chặn ở cổng vào (refuse + hint) nhưng cổng vào không chặn câu nào")
    if not case.get("can_cu"):
        warn.append("chưa có can_cu")
    status = str(case.get("trang_thai") or "")
    if (status.startswith("nhap_") or status == "da_viet") and not case.get("nguon_cau"):
        warn.append("chưa ghi nguon_cau")
    return [f"{cid}: {e}" for e in err], [f"{cid}: {w}" for w in warn]


def main() -> None:
    if len(sys.argv) < 2:
        sys.exit("Cần ít nhất một file case.")
    with Session(engine) as db:
        lead_ids = set(db.scalars(select(Lead.id)))
        catalog = list(db.scalars(select(CarModel.name).order_by(CarModel.id)))
    total_err = 0
    for path in sys.argv[1:]:
        cases = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or []
        ids = {c.get("id") for c in cases}
        dup = sorted(i for i in ids if sum(c.get("id") == i for c in cases) > 1)
        errors, warnings = ([f"id trùng: {dup}"] if dup else []), []
        for case in cases:
            e, w = check(case, ids, lead_ids, catalog)
            errors += e
            warnings += w
        written = sum(1 for c in cases if c.get("trang_thai") not in (None, "chua_viet"))
        print(f"== {path}: {len(cases)} ô, {written} ô đã có nội dung, {len(errors)} lỗi, {len(warnings)} chú ý")
        for e in errors:
            print("  LỖI   ", e)
        for w in warnings:
            print("  CHÚ Ý ", w)
        total_err += len(errors)
    sys.exit(1 if total_err else 0)


if __name__ == "__main__":
    main()
