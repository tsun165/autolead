"""Read side of the lead screen (US-01, US-02): one card per lead, loaded in batches."""

from collections import defaultdict
from datetime import date, datetime

from pydantic import BaseModel
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from src.agents.chat.summary import current as current_summary
from src.db.models import (
    CarModel,
    FieldHistory,
    Lead,
    LeadContact,
    LeadEvent,
    LeadInterestedModel,
    RawEntry,
    Score,
)
from src.db.signals import evidence_from, evidence_key
from src.scoring.reasons import reason_text

MAX_REASONS = 5


class Reason(BaseModel):
    text: str
    raw_entry_id: int | None
    quote: str | None
    source: str | None
    occurred_at: date | None


class ContactChannels(BaseModel):
    zalo: str | None
    messenger: str | None
    phone: str | None
    full_name: str | None = None  # PII, shown to the consultant, never to the LLM (ADR-041)


class LeadCard(BaseModel):
    id: int
    display_name: str | None
    salutation: str | None
    score: int | None
    tier: str | None
    tag: str | None
    hidden: bool = False
    pending_processing: bool = False  # a note waits for the backfill (ADR-040)
    contact: ContactChannels
    interested_models: list[str]
    last_contact_at: date | None
    summary_md: str | None
    reasons: list[Reason]


class RawEntryOut(BaseModel):
    id: int
    lead_id: int
    source: str
    text_original: str
    occurred_at: date | None
    recorded_at: datetime
    undone_at: datetime | None


def _by_lead(rows) -> dict[int, list]:
    grouped = defaultdict(list)
    for row in rows:
        grouped[row.lead_id].append(row)
    return grouped


def _cards(session: Session, leads: list[Lead]) -> list[LeadCard]:
    ids = [lead.id for lead in leads]
    if not ids:
        return []
    events = _by_lead(session.scalars(select(LeadEvent).where(LeadEvent.lead_id.in_(ids))))
    models = _by_lead(session.scalars(select(LeadInterestedModel).where(LeadInterestedModel.lead_id.in_(ids))))
    history = _by_lead(session.scalars(select(FieldHistory).where(FieldHistory.lead_id.in_(ids))))
    contacts = {c.lead_id: c for c in session.scalars(select(LeadContact).where(LeadContact.lead_id.in_(ids)))}
    latest: dict[int, Score] = {}
    for s in session.scalars(select(Score).where(Score.lead_id.in_(ids)).order_by(Score.computed_at, Score.id)):
        latest[s.lead_id] = s
    car_names = dict(session.execute(select(CarModel.id, CarModel.name)).all())
    pending = set(
        session.scalars(
            select(RawEntry.lead_id).where(
                RawEntry.lead_id.in_(ids),
                RawEntry.undone_at.is_(None),
                or_(RawEntry.pending.is_(True), RawEntry.summary_pending.is_(True)),
            )
        )
    )

    evidence = {i: evidence_from(events[i], models[i], history[i]) for i in ids}
    raw_ids = {e.raw_entry_id for ev in evidence.values() for e in ev.values() if e.raw_entry_id}
    raws = {r.id: r for r in session.scalars(select(RawEntry).where(RawEntry.id.in_(raw_ids)))} if raw_ids else {}

    cards = []
    for lead in leads:
        live = [e for e in events[lead.id] if e.undone_at is None]
        contact_dates = [e.occurred_at for e in live if e.type == "contact" and e.occurred_at]
        purchases = [e.occurred_at for e in live if e.type == "purchased" and e.occurred_at]
        c = contacts.get(lead.id)
        cards.append(
            LeadCard(
                id=lead.id,
                display_name=lead.display_name,
                salutation=lead.salutation,
                score=lead.current_score,
                tier=lead.current_tier,
                tag=f"Đã mua {max(purchases):%m/%Y}" if purchases else None,
                hidden=lead.hidden_at is not None,
                pending_processing=lead.id in pending,
                contact=ContactChannels(
                    zalo=c.zalo if c else None,
                    messenger=c.messenger if c else None,
                    phone=c.phone if c else None,
                    full_name=c.full_name if c else None,
                ),
                interested_models=[car_names[m.car_model_id] for m in models[lead.id] if m.removed_at is None],
                last_contact_at=max(contact_dates, default=None),
                summary_md=current_summary(lead.summary_md),  # live lines only (ADR-034)
                reasons=_reasons(latest.get(lead.id), evidence[lead.id], raws),
            )
        )
    return cards


def _reasons(latest: Score | None, evidence: dict, raws: dict[int, RawEntry]) -> list[Reason]:
    """Top positive contributions of the latest stored score, as words plus their RAW citation."""
    if latest is None or not latest.breakdown:
        return []
    positives = sorted((c for c in latest.breakdown["contributions"] if c["points"] > 0), key=lambda c: -c["points"])[
        :MAX_REASONS
    ]
    reasons = []
    for c in positives:
        ev = evidence.get(evidence_key(c["code"]))
        raw = raws.get(ev.raw_entry_id) if ev and ev.raw_entry_id else None
        reasons.append(
            Reason(
                text=reason_text(c["code"]),
                raw_entry_id=raw.id if raw else None,
                quote=ev.quote if ev else None,
                source=raw.source if raw else None,
                occurred_at=(raw.occurred_at or raw.recorded_at.date()) if raw else None,
            )
        )
    return reasons


def list_leads(session: Session, tier: str | None = None, q: str | None = None) -> list[LeadCard]:
    """Lead screen: active, not hidden, highest score first (US-01)."""
    query = select(Lead).where(Lead.status == "active", Lead.hidden_at.is_(None))
    if tier:
        query = query.where(Lead.current_tier == tier)
    if q and q.strip():
        term = q.strip().lstrip("#")
        conditions = [Lead.display_name.ilike(f"%{term}%")]
        if term.isdigit():
            conditions.append(Lead.id == int(term))
        query = query.where(or_(*conditions))
    query = query.order_by(Lead.current_score.desc().nulls_last(), Lead.id)
    return _cards(session, list(session.scalars(query)))


def get_lead_card(session: Session, lead_id: int) -> LeadCard | None:
    lead = session.get(Lead, lead_id)
    return _cards(session, [lead])[0] if lead else None


def get_raw_entry(session: Session, entry_id: int) -> RawEntryOut | None:
    raw = session.get(RawEntry, entry_id)
    return RawEntryOut.model_validate(raw, from_attributes=True) if raw else None
