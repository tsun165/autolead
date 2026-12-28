"""Loading the mock dealer file (ADR-045) with a fake LLM, against the local Postgres; skipped without DB.

Each test runs inside one outer transaction that is rolled back, so the seeded data stays as it was.
"""

from datetime import date
from pathlib import Path

import pytest
from sqlalchemy import select, update
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from src.db.leads import get_lead_card
from src.db.models import Import, ImportRow, Lead, LeadContact, LeadEvent, LeadInterestedModel, RawEntry
from src.db.session import engine
from src.imports import service
from src.services.llm import LLMUnavailableError

MOCK = (Path(__file__).resolve().parents[2] / "src" / "db" / "mock" / "import_khach_10.xlsx").read_bytes()
TODAY = date(2026, 10, 9)


@pytest.fixture
def db():
    try:
        connection = engine.connect()
    except OperationalError:
        pytest.skip("Postgres not reachable")
    outer = connection.begin()
    session = Session(bind=connection, join_transaction_mode="create_savepoint")
    yield session
    session.close()
    outer.rollback()
    connection.close()


class FakeLLM:
    """Extraction: a test drive from the notes for An, a trap from the status column for Vinh. Summary: nothing."""

    def __init__(self, down_at: str | None = None):
        self.down_at = down_at  # raise "every provider down" on the row whose text contains this

    def __call__(self, system: str, user: str) -> dict:
        if "Ghi chú mới:" in user:
            return {"add": [], "strike": []}
        if self.down_at and self.down_at in user:
            raise LLMUnavailableError("fpt: down")
        if "lái thử VF6 cùng vợ" in user:
            return {"test_drive_quote": "lái thử VF6", "test_drive_model": "VF 6",
                    "contact_outcome": "answered", "contact_quote": "Nghe máy"}  # fmt: skip
        if "xin rút cọc" in user:  # deposit then its cancellation, piled up in one note
            return {"deposit_quote": "đã cọc 20tr VF8", "deposit_model": "VF 8",
                    "deposit_cancelled_quote": "anh Đức xin rút cọc"}  # fmt: skip
        if "Khách doanh nghiệp" in user:
            return {"test_drive_quote": "Đã lái thử", "test_drive_model": "VF 9"}  # from "Trạng thái": must drop
        return {}


def _ready(db) -> Import:
    """Upload the mock file and answer every question the way a consultant would."""
    # The mock may already be loaded in the local DB: free its phones inside this (rolled back) transaction.
    db.execute(update(LeadContact).where(LeadContact.phone.like("09110000%")).values(phone=None))
    batch, _ = service.create(db, "import_khach_10.xlsx", MOCK)
    answers = {q["id"]: q["options"][0]["value"] for q in batch.questions}
    service.update(db, batch, answers, None)
    return batch


def _leads(db, batch) -> list[Lead]:
    ids = db.scalars(select(ImportRow.lead_id).where(ImportRow.import_id == batch.id, ImportRow.lead_id.isnot(None)))
    return [db.get(Lead, i) for i in ids]


def test_a_merged_row_adds_its_notes_to_the_existing_lead_and_undo_keeps_the_lead(db):  # ADR-045
    db.execute(update(LeadContact).where(LeadContact.phone.like("09110000%")).values(phone=None))
    known = Lead(display_name="Anh An Cũ", salutation="anh", status="active")
    db.add(known)
    db.flush()
    db.add(LeadContact(lead_id=known.id, phone="0911000001"))
    db.add(RawEntry(lead_id=known.id, source="chat", text_original="Khách mới anh An, hỏi VF 6", occurred_at=TODAY))
    db.flush()  # every real lead starts with the RAW that created it
    named_an = select(LeadContact).where(LeadContact.full_name == "Nguyễn Văn An")
    before = len(db.scalars(named_an).all())  # the mock may already be loaded in the local DB
    batch, _ = service.create(db, "import_khach_10.xlsx", MOCK)
    answers = {q["id"]: q["options"][0]["value"] for q in batch.questions}
    assert answers["dup:6"] == "merge"
    service.update(db, batch, answers, None)
    assert next(r for r in service.job(db, batch)["rows"] if r["row_no"] == 6)["state"] == "merge"

    service.start(db, batch)
    service.run(db, batch.id, TODAY, FakeLLM())
    job = service.job(db, batch)
    an = next(r for r in job["rows"] if r["row_no"] == 6)
    assert job["status"] == "done" and an["state"] == "done" and an["lead_id"] == known.id
    assert len(db.scalars(named_an).all()) == before  # no new lead for An
    assert db.get(Lead, known.id).display_name == "Anh An Cũ"  # name and contacts are never changed by a file
    assert db.get(LeadContact, known.id).zalo is None
    raw = db.scalars(select(RawEntry).where(RawEntry.lead_id == known.id, RawEntry.import_id.isnot(None))).one()
    assert (raw.source, raw.import_id) == ("spreadsheet", batch.id)
    drive = select(LeadEvent).where(LeadEvent.lead_id == known.id, LeadEvent.type == "test_drive")
    assert db.scalars(drive).one().undone_at is None

    service.undo(db, batch, TODAY)
    assert db.get(Lead, known.id).status == "active" and db.get(LeadContact, known.id).phone == "0911000001"
    assert db.scalars(drive).one().undone_at is not None


def test_commit_needs_every_question_answered(db):
    batch, _ = service.create(db, "import_khach_10.xlsx", MOCK)
    with pytest.raises(service.QuestionsOpenError):
        service.start(db, batch)


def test_load_creates_leads_with_contacts_raw_and_scores(db):
    batch = _ready(db)
    service.start(db, batch)
    service.run(db, batch.id, TODAY, FakeLLM())
    job = service.job(db, batch)
    assert job["status"] == "done"
    assert job["counts"]["done"] == 10 and job["counts"]["ok"] == 0
    assert sum(job["tiers"].values()) == 10

    an = next(r for r in job["rows"] if r["name"] == "Nguyễn Văn An")
    lead = db.get(Lead, an["lead_id"])
    assert lead.display_name == "Anh An" and lead.province == "Hà Nội"
    contact = db.get(LeadContact, lead.id)
    assert (contact.full_name, contact.phone, contact.zalo) == ("Nguyễn Văn An", "0911000001", "0911000001")
    raw = db.scalars(select(RawEntry).where(RawEntry.lead_id == lead.id)).one()
    assert (raw.source, raw.import_id, raw.occurred_at) == ("spreadsheet", batch.id, date(2026, 10, 8))
    assert "Nguyễn Văn An" not in raw.text_original and "0911000001" not in raw.text_original
    event = db.scalars(select(LeadEvent).where(LeadEvent.lead_id == lead.id, LeadEvent.type == "test_drive")).one()
    assert event.occurred_at == date(2026, 10, 8)  # "08/10: anh An lái thử VF6", read from the note
    assert an["score_change"]["new"] == lead.current_score


def test_models_come_from_their_column(db):
    batch = _ready(db)
    service.start(db, batch)
    service.run(db, batch.id, TODAY, FakeLLM())
    tu = next(r for r in service.job(db, batch)["rows"] if r["name"] == "Ngô Văn Tú")
    rows = db.scalars(select(LeadInterestedModel).where(LeadInterestedModel.lead_id == tu["lead_id"])).all()
    assert len(rows) == 2 and all(r.raw_entry_id for r in rows)


def test_status_column_never_makes_a_milestone(db):
    batch = _ready(db)
    service.start(db, batch)
    service.run(db, batch.id, TODAY, FakeLLM())
    vinh = next(r for r in service.job(db, batch)["rows"] if r["name"] == "Đỗ Quang Vinh")
    assert db.scalars(select(LeadEvent).where(LeadEvent.lead_id == vinh["lead_id"])).all() == []


def test_llm_outage_stops_then_resume_finishes_without_duplicates(db):
    batch = _ready(db)
    service.start(db, batch)
    service.run(db, batch.id, TODAY, FakeLLM(down_at="Hoàng Thu Hà".split()[-1] + " mua xe"))  # row 5 (chị Hà)
    job = service.job(db, batch)
    assert job["status"] == "failed" and "Nạp tiếp" in job["error"]
    assert (job["counts"]["done"], job["counts"]["ok"]) == (4, 6)

    service.start(db, batch)  # "Nạp tiếp"
    service.run(db, batch.id, TODAY, FakeLLM())
    assert service.job(db, batch)["counts"]["done"] == 10
    phones = db.scalars(select(LeadContact.phone).where(LeadContact.phone.like("09110000%"))).all()
    assert len(phones) == len(set(phones)) == 9  # Thắng has Messenger only


def test_running_again_after_done_writes_nothing(db):
    batch = _ready(db)
    service.start(db, batch)
    service.run(db, batch.id, TODAY, FakeLLM())
    before = len(db.scalars(select(RawEntry.id).where(RawEntry.import_id == batch.id)).all())
    with pytest.raises(service.ImportStateError):
        service.start(db, batch)
    service.run(db, batch.id, TODAY, FakeLLM())
    assert len(db.scalars(select(RawEntry.id).where(RawEntry.import_id == batch.id)).all()) == before


def test_restart_marks_running_batch_failed(db):
    batch = _ready(db)
    service.start(db, batch)
    assert service.fail_stale(db) >= 1
    assert db.get(Import, batch.id).status == "failed"


def test_undo_takes_the_whole_batch_off_the_list(db):
    batch = _ready(db)
    service.start(db, batch)
    service.run(db, batch.id, TODAY, FakeLLM())
    service.undo(db, batch, TODAY)
    assert batch.status == "undone"
    assert {lead.status for lead in _leads(db, batch)} == {"invalid"}
    raws = db.scalars(select(RawEntry).where(RawEntry.import_id == batch.id)).all()
    assert raws and all(r.undone_at for r in raws)
    events = db.scalars(select(LeadEvent).where(LeadEvent.raw_entry_id.in_([r.id for r in raws]))).all()
    assert all(e.undone_at for e in events)
    with pytest.raises(service.ImportStateError):
        service.undo(db, batch, TODAY)


def test_a_deposit_and_its_cancellation_in_one_note(db):
    batch = _ready(db)
    service.start(db, batch)
    service.run(db, batch.id, TODAY, FakeLLM())
    duc = next(r for r in service.job(db, batch)["rows"] if r["name"] == "Phạm Minh Đức")
    events = {e.type: e.occurred_at for e in db.scalars(select(LeadEvent).where(LeadEvent.lead_id == duc["lead_id"]))}
    assert events == {"deposit": date(2026, 9, 28), "deposit_cancelled": date(2026, 10, 4)}
    assert "Đã đặt cọc" not in [r.text for r in get_lead_card(db, duc["lead_id"]).reasons]


def test_after_undo_the_same_file_loads_again(db):
    first = _ready(db)
    service.start(db, first)
    service.run(db, first.id, TODAY, FakeLLM())
    service.undo(db, first, TODAY)

    second, _ = service.create(db, "import_khach_10.xlsx", MOCK)
    assert all(r.state == "ok" for r in db.scalars(select(ImportRow).where(ImportRow.import_id == second.id)))
    service.update(db, second, {q["id"]: q["options"][0]["value"] for q in second.questions}, None)
    service.start(db, second)
    service.run(db, second.id, TODAY, FakeLLM())
    assert service.job(db, second)["counts"]["done"] == 10
