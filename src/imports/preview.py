"""Turn a read sheet into the preview: columns, questions, and one checked row per customer (no DB, no LLM)."""

from dataclasses import dataclass, field

from src.imports import normalize
from src.imports.mapping import match
from src.imports.reader import Sheet

NEEDS = ("models", "payment", "expected_purchase", "status_text", "notes")  # "something about what they want"
RAW_FIELDS = ("models", "version_color", "payment", "expected_purchase", "status_text", "last_contact_date",
              "last_contact_result", "notes", "extra")  # fmt: skip


@dataclass
class Row:
    row_no: int
    cells: dict[str, object]
    state: str = "ok"  # ok · merge · duplicate · invalid
    name: str | None = None
    salutation: str | None = None
    contacts: dict[str, str] = field(default_factory=dict)  # phone · zalo · messenger
    province: str | None = None
    models: list[str] = field(default_factory=list)
    occurred_at: object = None  # date of "Ngày liên hệ gần nhất"
    raw_text: str = ""  # what goes into the RAW note: no name, no contact (ADR-045)
    warnings: list[str] = field(default_factory=list)
    reason: str | None = None  # why invalid / duplicate
    merge_into: int | None = None  # the existing lead a "merge" row adds its notes to (ADR-045, 11/10)

    def contact_label(self) -> str:
        if p := self.contacts.get("phone"):
            return f"SĐT ···{p[-3:]}"
        return "Zalo" if "zalo" in self.contacts else "Messenger" if "messenger" in self.contacts else ""


@dataclass
class Preview:
    columns: list[dict]
    questions: list[dict]
    rows: list[Row]


def _question(id_: str, kind: str, text: str, options: list[tuple[str, str]], answers: dict) -> dict:
    return {"id": id_, "kind": kind, "text": text, "answer": answers.get(id_),
            "options": [{"value": v, "label": label} for v, label in options]}  # fmt: skip


def build(
    sheet: Sheet,
    catalog: list[str],
    existing_phones: dict[str, tuple[int, str]],  # phone → (lead id, display name) of leads already in the DB
    mapping: dict[str, str] | None = None,
    answers: dict[str, str] | None = None,
) -> Preview:
    mapping, answers = mapping or {}, answers or {}
    columns, questions = [], []
    for header in sheet.headers:
        field_, matched = match(header)
        if not matched:
            qid = f"col:{header}"
            questions.append(_question(qid, "column", f"Cột “{header}” không khớp trường nào.",
                                       [("extra", "Đưa vào ghi chú"), ("skip", "Bỏ qua")], answers))  # fmt: skip
            field_ = answers.get(qid) or field_
        columns.append({"header": header, "field": mapping.get(header, field_), "matched": matched})
    by_field: dict[str, list[str]] = {}
    for c in columns:
        by_field.setdefault(c["field"], []).append(c["header"])

    # Vietnamese files write day first; a date that only reads month first (10/25/2026) makes us ask.
    date_headers = by_field.get("last_contact_date", [])
    if any(normalize.month_first_only(cells.get(h)) for _, cells in sheet.rows for h in date_headers):
        qid = f"date:{date_headers[0]}"
        questions.append(_question(qid, "date", f"Cột “{date_headers[0]}” ghi ngày theo kiểu nào?",
                                   [("dmy", "Ngày/tháng/năm"), ("mdy", "Tháng/ngày/năm")], answers))  # fmt: skip
    month_first = answers.get(f"date:{date_headers[0]}") == "mdy" if date_headers else False

    rows: list[Row] = []
    seen_phones: dict[str, int] = {}
    for row_no, cells in sheet.rows:
        row = Row(row_no=row_no, cells=cells)

        def get(f: str, cells: dict = cells) -> list[object]:
            return [cells[h] for h in by_field.get(f, []) if h in cells]

        if names := get("full_name"):
            row.name, warning = normalize.name(names[0])
            row.warnings += [warning] if warning else []
        for value in get("phone"):
            number, warning = normalize.phone(value)
            row.warnings += [warning] if warning else []
            if number:
                row.contacts["phone"] = number
        for f in ("zalo", "messenger"):
            for value in get(f):
                row.contacts[f] = normalize.text(value)
        for value in get("zalo_messenger"):
            found, warning = normalize.social(value)
            row.contacts.update(found)
            row.warnings += [warning] if warning else []
        if provinces := get("province"):
            row.province = normalize.text(provinces[0])
        for value in get("models"):
            found, warning = normalize.models(value, catalog)
            row.models += [m for m in found if m not in row.models]
            row.warnings += [warning] if warning else []
        if dates := get("last_contact_date"):
            row.occurred_at, warning = normalize.day(dates[0], month_first)
            row.warnings += [warning] if warning else []

        lines = []
        for c in columns:
            if c["field"] in RAW_FIELDS and c["header"] in cells:
                value = row.occurred_at if c["field"] == "last_contact_date" and row.occurred_at else cells[c["header"]]
                lines.append(f"{c['header']}: {normalize.text(value)}")
        row.raw_text = "\n".join(lines)

        notes = " ".join(normalize.text(v) for v in get("notes"))
        if row.name:
            row.salutation = normalize.salutation(row.name, notes)
            given = row.name.split()[-1]
            qid = f"name:{row_no}"
            if row.salutation is None:
                questions.append(_question(qid, "name", f"{row.name} gọi là?",
                                           [("anh", f"Anh {given}"), ("chị", f"Chị {given}")], answers))  # fmt: skip
                row.salutation = answers.get(qid)

        if not row.name:
            row.state, row.reason = "invalid", "Thiếu tên"
        elif not row.contacts:
            row.state, row.reason = "invalid", "Không có kênh liên lạc"
        elif not any(get(f) for f in NEEDS):
            row.state, row.reason = "invalid", "Không có thông tin nhu cầu"
        elif (phone := row.contacts.get("phone")) and phone in existing_phones:
            # The file may be the only copy of these notes: ask to merge them rather than drop them.
            lead_id, label = existing_phones[phone]
            qid = f"dup:{row_no}"
            text = f"Dòng {row_no} — {row.name} ({row.contact_label()}) trùng SĐT với {label} (#{lead_id})."
            questions.append(_question(qid, "duplicate", text,
                                       [("merge", "Gộp ghi chú vào khách này"), ("skip", "Bỏ qua")], answers))  # fmt: skip
            if answers.get(qid) == "merge":
                row.state, row.merge_into, row.reason = "merge", lead_id, f"Gộp vào #{lead_id}"
            else:
                row.state, row.reason = "duplicate", "Trùng SĐT với khách đã có — bỏ qua"
        elif phone and phone in seen_phones:
            row.state, row.reason = "duplicate", f"Trùng SĐT với dòng {seen_phones[phone]} — bỏ qua"
        if row.state == "ok" and (phone := row.contacts.get("phone")):  # only rows that will be loaded count
            seen_phones.setdefault(phone, row_no)
        rows.append(row)

    # Only ask about rows that will be loaded.
    loaded = {f"name:{r.row_no}" for r in rows if r.state == "ok"}
    questions = [q for q in questions if q["kind"] != "name" or q["id"] in loaded]
    return Preview(columns=columns, questions=questions, rows=rows)
