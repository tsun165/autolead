"""Round-trip against the local Postgres (docker compose up -d db; alembic upgrade head).

Skipped when the database is unreachable, e.g. in CI.
"""

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, OperationalError

from src.db.models import Import, ImportRow, Lead, LeadContact, LeadEvent, RawEntry
from src.db.session import SessionLocal


@pytest.fixture
def session():
    s = SessionLocal()
    try:
        s.connection()
    except OperationalError:
        pytest.skip("Postgres not reachable")
    yield s
    s.rollback()
    s.close()


def test_lead_with_raw_and_event_roundtrip(session):
    lead = Lead(display_name="Anh Nam", salutation="anh")
    session.add(lead)
    session.flush()
    session.add(LeadContact(lead_id=lead.id, phone="0900000000"))
    raw = RawEntry(lead_id=lead.id, source="chat", text_original="Anh Nam đã lái thử hôm qua")
    session.add(raw)
    session.flush()
    session.add(LeadEvent(lead_id=lead.id, type="lái thử", raw_entry_id=raw.id, quote="đã lái thử"))
    session.flush()

    event = session.scalars(select(LeadEvent).where(LeadEvent.lead_id == lead.id)).one()
    assert event.raw_entry_id == raw.id
    assert event.recorded_at is not None
    assert lead.status == "active"


def _import(session) -> Import:
    batch = Import(filename="khach.xlsx", file_sha256="ab" * 32, header_row=5, columns=[], questions=[])
    session.add(batch)
    session.flush()
    return batch


def test_import_rows_link_lead_and_raw(session):
    batch = _import(session)
    lead = Lead(display_name="Anh An", salutation="anh")
    session.add(lead)
    session.flush()
    raw = RawEntry(lead_id=lead.id, source="spreadsheet", text_original="Ghi chú: lái thử", import_id=batch.id)
    session.add(raw)
    session.flush()
    session.add(ImportRow(import_id=batch.id, row_no=6, cells={"Họ và tên": "Nguyễn Văn An"}, state="done",
                          lead_id=lead.id, raw_entry_id=raw.id))  # fmt: skip
    session.flush()

    row = session.scalars(select(ImportRow).where(ImportRow.import_id == batch.id)).one()
    assert (row.lead_id, row.raw_entry_id) == (lead.id, raw.id)
    assert batch.status == "preview"
    assert session.scalars(select(RawEntry).where(RawEntry.import_id == batch.id)).one().id == raw.id


def test_import_row_number_is_unique_per_import(session):
    batch = _import(session)
    session.add_all(
        [ImportRow(import_id=batch.id, row_no=6, state="ok"), ImportRow(import_id=batch.id, row_no=6, state="ok")]
    )
    with pytest.raises(IntegrityError):
        session.flush()
