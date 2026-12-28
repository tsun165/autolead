"""Find which lead a message is about — in code, never guessed by the LLM (chat.md)."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from src.agents.chat.claims import LeadRef
from src.db.models import CarModel, Lead, LeadContact, LeadInterestedModel


def find_leads(db: Session, ref: LeadRef) -> list[Lead]:
    """By code first, else by name (+ salutation). Invalid leads never match."""
    query = select(Lead).where(Lead.status != "invalid").order_by(Lead.id)
    if ref.code is not None:
        return list(db.scalars(query.where(Lead.id == ref.code)))
    if not ref.name:
        return []
    name = ref.name.strip()
    # display_name is "Anh Minh": match the last word(s) after the salutation.
    query = query.where(func.lower(Lead.display_name).like(f"% {name.lower()}"))
    if ref.salutation:
        query = query.where(Lead.salutation == ref.salutation)
    return list(db.scalars(query))


def lead_by_phone(db: Session, phone: str) -> Lead | None:
    contact = db.scalars(select(LeadContact).where(LeadContact.phone == phone)).first()
    return db.get(Lead, contact.lead_id) if contact else None


def label(db: Session, lead: Lead) -> str:
    """ "Anh Minh #12 · VF 8" — enough to tell two same-name leads apart."""
    models = db.scalars(
        select(CarModel.name)
        .join(LeadInterestedModel, LeadInterestedModel.car_model_id == CarModel.id)
        .where(LeadInterestedModel.lead_id == lead.id, LeadInterestedModel.removed_at.is_(None))
    ).all()
    tail = f" · {', '.join(models)}" if models else ""
    return f"{lead.display_name} #{lead.id}{tail}"
