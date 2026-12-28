"""Scoring persistence against the local Postgres; rolled back after each test, skipped without DB."""

from datetime import date

import pytest
from sqlalchemy import select
from sqlalchemy.exc import OperationalError

from src.db.models import Lead, Score
from src.db.scoring import rescore_lead
from src.db.session import SessionLocal

TODAY = date(2026, 10, 2)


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


def _scores(session, lead_id):
    return session.scalars(select(Score).where(Score.lead_id == lead_id)).all()


def test_rescore_stores_only_when_the_result_changes(session):
    lead = Lead(display_name="Anh Test", finance="enough_cash", co_decider="self")
    session.add(lead)
    session.flush()

    first = rescore_lead(session, lead.id, "test", TODAY)
    assert (lead.current_score, lead.current_tier) == (first.score, first.tier)
    assert len(_scores(session, lead.id)) == 1

    rescore_lead(session, lead.id, "test", TODAY)
    assert len(_scores(session, lead.id)) == 1  # nothing changed, nothing appended

    lead.finance = "insufficient"
    second = rescore_lead(session, lead.id, "test", TODAY)
    rows = _scores(session, lead.id)
    assert len(rows) == 2 and second.score < first.score
    assert rows[-1].rule_version == "v0" and rows[-1].breakdown["contributions"]
