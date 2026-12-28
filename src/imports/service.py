"""Import batches in the DB (ADR-045): create a preview, answer its questions, describe it as an `ImportJob`.

The preview is always rebuilt from the stored cells, so what the consultant sees is what will be loaded.
Loading (`run`) writes each row in its own transaction together with its `done` state, so a rerun after a
crash ("Nạp tiếp") never writes a row twice.
"""

import hashlib
import logging
from datetime import UTC, date, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from src.agents.chat import writes
from src.agents.chat.llm_json import LlmJson, call_llm_json
from src.db.models import CarModel, FieldHistory, Import, ImportRow, Lead, LeadContact, RawEntry
from src.imports import extract, mapping, preview, reader
from src.services.llm import LLMUnavailableError

log = logging.getLogger(__name__)


class ImportStateError(Exception):
    """The batch is not in a state that allows this call."""


class BadAnswerError(ValueError):
    pass


class QuestionsOpenError(Exception):
    pass


def _jsonable(value: object) -> object:
    if isinstance(value, datetime):
        value = value.date()
    return value.isoformat() if isinstance(value, date) else value


def _catalog(db: Session) -> list[str]:
    return list(db.scalars(select(CarModel.name)))


def _existing_phones(db: Session) -> dict[str, tuple[int, str]]:
    rows = db.execute(
        select(LeadContact.phone, Lead.id, Lead.display_name)
        .join(Lead, Lead.id == LeadContact.lead_id)
        .where(Lead.status != "invalid")
    )
    return {p: (lead_id, name) for p, lead_id, name in rows if p}


def _sheet(db: Session, batch: Import) -> reader.Sheet:
    rows = db.scalars(select(ImportRow).where(ImportRow.import_id == batch.id).order_by(ImportRow.row_no))
    return reader.Sheet(
        batch.header_row, [c["header"] for c in batch.columns], [(r.row_no, r.cells or {}) for r in rows]
    )


PREVIEW_STATES = ("ok", "merge", "duplicate", "invalid")
TO_LOAD = ("ok", "merge")


def _answers(batch: Import) -> dict[str, str]:
    return {q["id"]: q["answer"] for q in batch.questions if q.get("answer")}


def _overrides(batch: Import) -> dict[str, str]:
    return {c["header"]: c["override"] for c in batch.columns if c.get("override")}


def _seen_question(db: Session, batch: Import, answers: dict) -> list[dict]:
    earlier = db.scalars(
        select(Import)
        .where(
            Import.file_sha256 == batch.file_sha256,
            Import.id != batch.id,
            Import.status.in_(("done", "running", "failed")),
        )
        .order_by(Import.id.desc())
    ).first()
    if earlier is None:
        return []
    done = db.scalars(select(ImportRow.id).where(ImportRow.import_id == earlier.id, ImportRow.state == "done")).all()
    when = f"{earlier.created_at:%d/%m}" if earlier.created_at else "trước đây"
    text = f"File này đã nạp ngày {when} ({len(done)} khách)." if done else f"File này đã tải lên ngày {when}."
    qid = "file_seen"
    return [{"id": qid, "kind": "file_seen", "text": text, "answer": answers.get(qid),
             "options": [{"value": "continue", "label": "Vẫn nạp"}, {"value": "cancel", "label": "Huỷ"}]}]  # fmt: skip


def _rebuild(db: Session, batch: Import) -> preview.Preview:
    """Recompute columns, questions and row states from the stored cells, answers and column overrides."""
    answers, overrides = _answers(batch), _overrides(batch)
    result = preview.build(_sheet(db, batch), _catalog(db), _existing_phones(db), overrides, answers)
    batch.columns = [{**c, "override": overrides.get(c["header"])} for c in result.columns]
    batch.questions = _seen_question(db, batch, answers) + result.questions
    by_no = {r.row_no: r for r in result.rows}
    for row in db.scalars(select(ImportRow).where(ImportRow.import_id == batch.id)):
        if row.state in PREVIEW_STATES:
            row.state = by_no[row.row_no].state
            row.lead_id = by_no[row.row_no].merge_into  # a "merge" row keeps the lead it goes into
    return result


def create(db: Session, filename: str, data: bytes) -> tuple[Import, preview.Preview]:
    sheet = reader.read(filename, data)  # raises FileUnsupportedError / NoHeaderError / TooManyRowsError
    batch = Import(filename=filename, file_sha256=hashlib.sha256(data).hexdigest(), status="preview",
                   header_row=sheet.header_row, columns=[{"header": h} for h in sheet.headers], questions=[])  # fmt: skip
    db.add(batch)
    db.flush()
    for row_no, cells in sheet.rows:
        db.add(
            ImportRow(import_id=batch.id, row_no=row_no, state="ok", cells={k: _jsonable(v) for k, v in cells.items()})
        )
    db.flush()
    result = _rebuild(db, batch)
    db.commit()
    return batch, result


def update(
    db: Session, batch: Import, answers: dict[str, str] | None, columns: dict[str, str] | None
) -> preview.Preview:
    if batch.status != "preview":
        raise ImportStateError(batch.status)
    questions = {q["id"]: q for q in batch.questions}
    for qid, value in (answers or {}).items():
        if qid not in questions or value not in {o["value"] for o in questions[qid]["options"]}:
            raise BadAnswerError(qid)
    headers = {c["header"] for c in batch.columns}
    for header, field_ in (columns or {}).items():
        if header not in headers or field_ not in mapping.FIELDS:
            raise BadAnswerError(header)
    batch.questions = [{**q, "answer": (answers or {}).get(q["id"], q.get("answer"))} for q in batch.questions]
    batch.columns = [{**c, "override": (columns or {}).get(c["header"], c.get("override"))} for c in batch.columns]
    result = _rebuild(db, batch)
    db.commit()
    return result


def _parsed(db: Session, batch: Import) -> preview.Preview:
    """The rows as read, for a batch past the preview: states come from `import_rows`, so no duplicate check."""
    return preview.build(_sheet(db, batch), _catalog(db), {}, _overrides(batch), _answers(batch))


def job(db: Session, batch: Import, result: preview.Preview | None = None) -> dict:
    """The `ImportJob` of docs/api-contract.md."""
    if result is None:
        result = _rebuild(db, batch) if batch.status == "preview" else _parsed(db, batch)
    stored = {r.row_no: r for r in db.scalars(select(ImportRow).where(ImportRow.import_id == batch.id))}
    rows, tiers = [], {"hot": 0, "warm": 0, "cold": 0}
    for r in result.rows:
        s = stored[r.row_no]
        lead = db.get(Lead, s.lead_id) if s.lead_id else None
        score = (
            {"old": None, "new": lead.current_score, "tier": lead.current_tier} if lead and s.state == "done" else None
        )
        if score and score["tier"] in tiers:
            tiers[score["tier"]] += 1
        warnings = r.warnings + ([r.reason] if r.reason and s.state in ("merge", "duplicate", "invalid") else [])
        rows.append({"row_no": r.row_no, "state": s.state, "name": r.name, "contact": r.contact_label(),
                     "models": r.models, "warnings": warnings, "lead_id": s.lead_id, "score_change": score,
                     "error": s.error})  # fmt: skip
    counts = {k: sum(1 for r in rows if r["state"] == k) for k in (*PREVIEW_STATES, "done", "failed")}
    return {
        "import_id": batch.id,
        "filename": batch.filename,
        "status": batch.status,
        "header_row": batch.header_row,
        "columns": [{k: c[k] for k in ("header", "field", "matched")} for c in batch.columns],
        "rows": rows,
        "questions": batch.questions,
        "counts": {"total": len(rows), **counts},
        "tiers": tiers if batch.status == "done" else None,
        "error": batch.error,
    }


# --- loading -----------------------------------------------------------------


def start(db: Session, batch: Import) -> None:
    """`commit`: from the preview, or "Nạp tiếp" after a failure. The work itself runs in `run`."""
    if batch.status not in ("preview", "failed"):
        raise ImportStateError(batch.status)
    if any(q.get("answer") is None for q in batch.questions):
        raise QuestionsOpenError(batch.id)
    if any(q["id"] == "file_seen" and q.get("answer") == "cancel" for q in batch.questions):
        raise ImportStateError("cancelled")
    if batch.status == "preview":
        _rebuild(db, batch)  # last look at duplicates against the DB before anything is written
    batch.status, batch.error = "running", None
    db.commit()


def run(db: Session, import_id: int, today: date, llm: LlmJson | None = None) -> None:
    """Load every row still `ok`, one transaction each, then reconcile the batch."""
    llm = llm or (lambda system, user: call_llm_json(system, user, role="import"))  # every call of a row
    batch = db.get_one(Import, import_id)
    parsed = {r.row_no: r for r in _parsed(db, batch).rows}
    status_header = next((c["header"] for c in batch.columns if c["field"] == "status_text"), None)
    catalog = _catalog(db)
    pending = db.scalars(
        select(ImportRow.id)
        .where(ImportRow.import_id == import_id, ImportRow.state.in_(TO_LOAD))
        .order_by(ImportRow.row_no)
    ).all()
    stopped = None
    for row_id in pending:
        row = db.get_one(ImportRow, row_id)
        try:
            into = db.get_one(Lead, row.lead_id) if row.state == "merge" else None
            lead, raw = extract.load_row(db, import_id, parsed[row.row_no], status_header, catalog, today, llm, into)
            row.state, row.lead_id, row.raw_entry_id, row.error = "done", lead.id, raw.id, None
            db.commit()  # the lead, its RAW and the row's "done" land together
        except LLMUnavailableError:
            db.rollback()
            stopped = "AI đang lỗi, chưa nạp hết. Bấm “Nạp tiếp” để chạy nốt."
            break
        except Exception as error:
            db.rollback()
            log.warning("import %s row %s failed", import_id, row.row_no, exc_info=True)
            row = db.get_one(ImportRow, row_id)
            row.state, row.error = (
                "failed",
                str(error) if isinstance(error, extract.RowRejectedError) else "Lỗi khi nạp dòng này.",
            )
            db.commit()
    _reconcile(db, db.get_one(Import, import_id), stopped)


def _reconcile(db: Session, batch: Import, stopped: str | None) -> None:
    rows = db.scalars(select(ImportRow).where(ImportRow.import_id == batch.id)).all()
    broken = [r.row_no for r in rows if r.state == "done" and not (r.lead_id and r.raw_entry_id)]
    waiting = [r.row_no for r in rows if r.state in TO_LOAD]
    if stopped or broken or waiting:
        batch.status = "failed"
        batch.error = stopped or (f"Đối soát lệch ở dòng {broken[0]}." if broken else "Còn dòng chưa nạp.")
    else:
        batch.status, batch.finished_at = "done", datetime.now(UTC)
    db.commit()


def run_in_background(import_id: int, today: date) -> None:
    from src.db.session import SessionLocal

    with SessionLocal() as db:
        try:
            run(db, import_id, today)
        except Exception:
            log.exception("import %s crashed", import_id)
            db.rollback()
            batch = db.get(Import, import_id)
            if batch is not None and batch.status == "running":
                batch.status, batch.error = "failed", "Lỗi hệ thống giữa chừng. Bấm “Nạp tiếp” để chạy nốt."
                db.commit()


def fail_stale(db: Session) -> int:
    """At startup: a batch still `running` was cut by a restart; its finished rows are safe ("Nạp tiếp")."""
    stale = db.scalars(select(Import).where(Import.status == "running")).all()
    for batch in stale:
        batch.status, batch.error = "failed", "Server khởi động lại giữa chừng. Bấm “Nạp tiếp” để chạy nốt."
    db.commit()
    return len(stale)


def undo(db: Session, batch: Import, today: date) -> None:
    """Undo the whole batch: its RAW marked undone, every change they made reverted, its leads invalid."""
    if batch.status not in ("done", "failed"):
        raise ImportStateError(batch.status)
    raws = db.scalars(select(RawEntry).where(RawEntry.import_id == batch.id, RawEntry.undone_at.is_(None))).all()
    history = db.scalars(
        select(FieldHistory)
        .where(FieldHistory.raw_entry_id.in_([r.id for r in raws]), FieldHistory.undone_at.is_(None))
        .order_by(FieldHistory.id.desc())
    ).all()
    lead_ids = writes.undo_raws(db, raws, history, today)
    for lead_id in lead_ids:
        writes.rescore(db, db.get_one(Lead, lead_id), today)
    # "As if never loaded": free the unique phone of the leads this batch created, so the same file can be
    # loaded again. The original cell values stay in import_rows.cells.
    created = db.scalars(
        select(ImportRow.lead_id).where(ImportRow.import_id == batch.id, ImportRow.lead_id.isnot(None))
    )
    for lead_id in created:
        if db.get_one(Lead, lead_id).status == "invalid" and (contact := db.get(LeadContact, lead_id)):
            contact.phone = None
    batch.status, batch.undone_at = "undone", datetime.now(UTC)
    db.commit()
