"""Signal builder on in-memory ORM objects (no DB needed)."""

from datetime import date, datetime

from src.db.models import FieldHistory, Lead, LeadEvent, LeadInterestedModel
from src.db.signals import evidence_from, evidence_key, signals_from

T = datetime(2026, 10, 1)


def _ev(type_, day, outcome=None, undone=False):
    return LeadEvent(
        type=type_,
        contact_outcome=outcome,
        occurred_at=date(2026, 9, day),
        recorded_at=T,
        undone_at=T if undone else None,
    )


def test_empty_lead_is_all_unknown():
    s = signals_from(Lead(), [], [])
    assert (s.finance, s.co_decider, s.interested_model_count, s.deposit_status) == ("unknown", "unknown", 0, "none")


def test_latest_deposit_event_wins_regardless_of_input_order():
    s = signals_from(Lead(), [_ev("deposit_cancelled", 10), _ev("deposit", 5)], [])
    assert s.deposit_status == "cancelled"
    s = signals_from(Lead(), [_ev("deposit_cancelled", 10), _ev("deposit", 15)], [])
    assert s.deposit_status == "placed"


def test_no_answer_counts_since_last_answer():
    events = [
        _ev("contact", 1, "no_answer"),
        _ev("contact", 2, "answered"),
        _ev("contact", 3, "no_answer"),
        _ev("contact", 4, "no_answer"),
    ]
    s = signals_from(Lead(), events, [])
    assert s.consecutive_no_answer == 2
    assert not s.last_contact_rejected


def test_rejected_only_when_latest_contact():
    assert signals_from(Lead(), [_ev("contact", 5, "rejected")], []).last_contact_rejected
    assert not signals_from(
        Lead(), [_ev("contact", 5, "rejected"), _ev("contact", 6, "answered")], []
    ).last_contact_rejected


def test_undone_events_and_removed_models_are_ignored():
    models = [LeadInterestedModel(), LeadInterestedModel(removed_at=T)]
    s = signals_from(Lead(), [_ev("test_drive", 3, undone=True)], models)
    assert not s.test_drive_done
    assert s.interested_model_count == 1


def test_purchase_starts_new_cycle():
    events = [_ev("test_drive", 1), _ev("deposit", 2), _ev("purchased", 3), _ev("contact", 4, "no_answer")]
    s = signals_from(Lead(), events, [])
    assert not s.test_drive_done
    assert s.deposit_status == "none"
    assert s.consecutive_no_answer == 1


def test_evidence_takes_latest_live_history_and_current_cycle():
    history = [
        FieldHistory(id=1, field_name="finance", raw_entry_id=10, quote="vay 70%", changed_at=T),
        FieldHistory(id=2, field_name="finance", raw_entry_id=11, quote="trả thẳng", changed_at=T),
        FieldHistory(id=3, field_name="finance", raw_entry_id=12, quote="hoàn tác", changed_at=T, undone_at=T),
    ]
    old = _ev("test_drive", 1)
    old.raw_entry_id = 20
    new = _ev("test_drive", 5)
    new.raw_entry_id = 21
    purchase = _ev("purchased", 3)
    found = evidence_from([old, purchase, new], [], history)

    assert found[evidence_key("finance.enough_cash")].raw_entry_id == 11
    assert found[evidence_key("milestones.test_drive_done")].raw_entry_id == 21
    assert "deposit_placed" not in found
