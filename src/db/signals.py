"""Signal builder: DB rows -> LeadSignals for the scoring engine. Never reads summary_md."""

from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from src.db.models import FieldHistory, Lead, LeadEvent, LeadInterestedModel
from src.scoring.engine import LeadSignals

# Stored values of lead_events.type / contact_outcome.
EVENT_TYPES = ("test_drive", "deposit", "deposit_cancelled", "contact", "purchased")
CONTACT_OUTCOMES = ("answered", "no_answer", "rejected")


def _order(event: LeadEvent):
    # Order by when it happened; recorded_at breaks ties and covers a missing occurred_at. recorded_at is the
    # transaction start, so events written in one transaction (an Excel row) tie: id keeps the write order.
    return (event.occurred_at is None, event.occurred_at, event.recorded_at, event.id)


@dataclass(frozen=True)
class Evidence:
    """The RAW entry a signal rests on (ADR-011); shown behind the paperclip icon."""

    raw_entry_id: int | None
    quote: str | None


def current_cycle(events: list[LeadEvent]) -> list[LeadEvent]:
    """Live events in time order, from after the latest purchase."""
    live = sorted((e for e in events if e.undone_at is None), key=_order)
    # A purchase starts a new cycle: earlier milestones and contacts no longer count (US-05).
    purchases = [i for i, e in enumerate(live) if e.type == "purchased"]
    return live[purchases[-1] + 1 :] if purchases else live


def signals_from(lead: Lead, events: list[LeadEvent], models: list[LeadInterestedModel]) -> LeadSignals:
    live = current_cycle(events)

    deposits = [e for e in live if e.type in ("deposit", "deposit_cancelled")]
    deposit_status = "none"
    if deposits:
        deposit_status = "placed" if deposits[-1].type == "deposit" else "cancelled"

    contacts = [e for e in live if e.type == "contact"]
    no_answer = 0
    for e in reversed(contacts):
        if e.contact_outcome != "no_answer":
            break
        no_answer += 1

    return LeadSignals(
        finance=lead.finance or "unknown",
        co_decider=lead.co_decider or "unknown",
        interested_model_count=sum(1 for m in models if m.removed_at is None),
        expected_purchase_date=lead.expected_purchase_date,
        test_drive_done=any(e.type == "test_drive" for e in live),
        deposit_status=deposit_status,
        consecutive_no_answer=no_answer,
        last_contact_rejected=bool(contacts) and contacts[-1].contact_outcome == "rejected",
    )


def evidence_key(code: str) -> str:
    """Engine contribution code -> evidence key, e.g. "milestones.test_drive_done" -> "test_drive_done"."""
    group, _, detail = code.partition(".")
    return detail if group in ("milestones", "contact") else group


def evidence_from(
    events: list[LeadEvent], models: list[LeadInterestedModel], history: list[FieldHistory]
) -> dict[str, Evidence]:
    """Latest supporting RAW entry per evidence key (keys match evidence_key())."""
    found: dict[str, Evidence] = {}

    field_keys = {"finance": "finance", "co_decider": "co_decider", "expected_purchase_date": "urgency"}
    for row in sorted((h for h in history if h.undone_at is None), key=lambda h: (h.changed_at, h.id)):
        if row.field_name in field_keys:
            found[field_keys[row.field_name]] = Evidence(row.raw_entry_id, row.quote)

    active = [m for m in models if m.removed_at is None]
    if active:
        latest = max(active, key=lambda m: (m.added_at, m.id))
        found["interested_models"] = Evidence(latest.raw_entry_id, latest.quote)

    live = current_cycle(events)
    by_type = {"test_drive": "test_drive_done", "deposit": "deposit_placed", "deposit_cancelled": "deposit_cancelled"}
    for e in live:
        if e.type in by_type:
            found[by_type[e.type]] = Evidence(e.raw_entry_id, e.quote)
    contacts = [e for e in live if e.type == "contact"]
    if contacts:
        found["no_answer_consecutive"] = found["rejected"] = Evidence(contacts[-1].raw_entry_id, contacts[-1].quote)
    return found


def build_signals(session: Session, lead_id: int) -> LeadSignals:
    lead = session.get_one(Lead, lead_id)
    events = session.scalars(select(LeadEvent).where(LeadEvent.lead_id == lead_id)).all()
    models = session.scalars(select(LeadInterestedModel).where(LeadInterestedModel.lead_id == lead_id)).all()
    return signals_from(lead, list(events), list(models))
