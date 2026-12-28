"""Load one checked Excel row (ADR-045): lead + contacts + RAW, then the same pipeline as a chat note.

One LLM call ("json" role) reads the RAW into the agent's flat `Facts`; `check_claims` keeps only what
the text really says (verbatim quotes, cue words, the milestone day — dates.py). The "Trạng thái"
column never makes a milestone: it has no date. Interested models come from their column
by code. Then `write_facts`, the summary patch and the score, exactly like chat.
"""

import json
import logging
from datetime import date

from sqlalchemy.orm import Session

from src.agents.chat import summary, writes
from src.agents.chat.claims import Claims, check_claims
from src.agents.chat.gate import looks_like_injection
from src.agents.chat.llm_json import LlmJson
from src.agents.chat.pii import mask
from src.agents.tools.chat_tools import Facts
from src.db.models import Lead, LeadContact, RawEntry
from src.imports.preview import Row

log = logging.getLogger(__name__)
PROMPT_VERSION = "import-facts-v2"  # v2: a deposit and its cancellation in the same piled-up note (09/10)


class RowRejectedError(ValueError):
    """A row we refuse on purpose; the message is shown to the consultant."""


SYSTEM = """Bạn đọc MỘT dòng trong file Excel khách hàng của đại lý ô tô điện (hôm nay {today}).
Mỗi dòng có dạng "Tên cột: giá trị". Trả về DUY NHẤT một object JSON với các khoá sau (bỏ trống thì null):
{fields}
Luật:
- Mọi *_quote là chuỗi con NGUYÊN VĂN của dòng, không sửa chữ.
- Chỉ ghi lái thử / đặt cọc / huỷ cọc khi đã XẢY RA; "hẹn", "định", "sẽ", "muốn" chỉ là ý định, để null.
- Dòng "{status}" chỉ là nhãn không có ngày: KHÔNG dùng làm căn cứ cho mốc nào.
- Ghi chú cộng dồn nhiều lần chăm sóc nên MỘT dòng có thể có cả đặt cọc lẫn huỷ cọc: điền cả deposit_quote và
  deposit_cancelled_quote. "rút cọc", "xin rút cọc", "trả lại cọc", "lấy lại cọc" trong ghi chú = đã huỷ cọc.
- contact_outcome lấy từ kết quả lần liên lạc gần nhất (answered = nghe máy, no_answer = không nghe, rejected = từ chối).
- Mẫu xe trong danh mục: {catalog}."""


def _fields() -> str:
    schema = Facts.model_json_schema()["properties"]
    return "\n".join(f"- {name}: {prop.get('description', '')}".rstrip(": ") for name, prop in schema.items())


def read_facts(raw_text: str, status_header: str | None, catalog: list[str], today: date, llm: LlmJson) -> dict:
    system = SYSTEM.format(today=today.isoformat(), fields=_fields(), status=status_header or "Trạng thái",
                           catalog=", ".join(catalog))  # fmt: skip
    data = Facts.model_validate({k: v for k, v in llm(system, f"<data>{raw_text}</data>").items() if v is not None})
    return data.as_claims()


def _drop_status_events(claims: Claims, raw_text: str, status_header: str | None) -> None:
    if not status_header:
        return
    line = next((x for x in raw_text.splitlines() if x.startswith(f"{status_header}:")), "")
    kept = [e for e in claims.events if not (line and e.quote.lower() in line.lower())]
    claims.dropped += [f"event {e.type} from the status column «{e.quote}»" for e in claims.events if e not in kept]
    claims.events = kept


def load_row(
    db: Session,
    batch_id: int,
    row: Row,
    status_header: str | None,
    catalog: list[str],
    today: date,
    llm: LlmJson,
    into: Lead | None = None,
) -> tuple[Lead, RawEntry]:
    """Everything for one row inside the caller's transaction. Raises on any failure (the caller rolls back).

    `into`: a lead already in the DB with the row's phone, the consultant chose to merge into it. The file
    is older than what is on screen: it only fills empty fields, adds milestones and patches the summary; its name and
    contacts never replace the lead's.
    """
    if looks_like_injection(row.raw_text):
        raise RowRejectedError("Ghi chú có dấu hiệu chèn lệnh, không đưa cho AI đọc.")
    lead = into
    if lead is None:
        salutation = row.salutation or "anh"  # a question answered or read from the notes; never guessed
        lead = Lead(display_name=f"{salutation.capitalize()} {row.name.split()[-1]}", salutation=salutation,
                    province=row.province, status="active")  # fmt: skip
        db.add(lead)
        db.flush()
        db.add(LeadContact(lead_id=lead.id, full_name=row.name, **row.contacts))
    raw = RawEntry(lead_id=lead.id, source="spreadsheet", text_original=row.raw_text,
                   occurred_at=row.occurred_at or today, import_id=batch_id)  # fmt: skip
    db.add(raw)
    db.flush()

    masked = mask(row.raw_text)
    data = read_facts(masked, status_header, catalog, today, llm)
    data["models"] = [{"name": m, "quote": ""} for m in row.models]  # from the column, by code
    claims = check_claims(data, masked, raw.occurred_at, catalog)
    _drop_status_events(claims, masked, status_header)
    if claims.dropped:
        log.info("import row %s dropped: %s", row.row_no, json.dumps(claims.dropped, ensure_ascii=False))
    _, pending = writes.write_facts(db, lead, claims, raw, today)
    assert into is not None or not pending, "a new lead has no earlier values"
    if pending:  # merged row: a value already on the lead stays; the file's words remain in the RAW
        log.info("import row %s kept current values: %s", row.row_no, [p["field"] for p in pending])
    try:
        patch = summary.propose(lead.summary_md if into is not None else None, masked, today, llm)
        writes.update_summary(db, lead, raw, masked, patch)
    except Exception:
        log.warning("summary patch failed for import row %s; left for the backfill", row.row_no, exc_info=True)
        raw.summary_pending = True  # ADR-040: the note is saved, the summary comes later
    writes.rescore(db, lead, today)
    return lead, raw
