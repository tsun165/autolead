"""Read side of the catalog screen (US-11): car models with colors, promotions."""

from datetime import date

from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from src.db.inventory import ModelStock, inventory_summary
from src.db.models import CarModel, Promotion, PromotionCarModel


class CarModelOut(ModelStock):
    price_from: int  # lowest color price (ADR-025)


class PromotionOut(BaseModel):
    id: int
    title: str
    body_text: str
    valid_from: date | None
    valid_to: date | None
    is_expired: bool
    applies_to: list[str]


def list_car_models(session: Session, name: str | None = None) -> list[CarModelOut]:
    return [
        CarModelOut(**m.model_dump(), price_from=min(c.price for c in m.colors))
        for m in inventory_summary(session, name)
    ]


def list_promotions(
    session: Session,
    today: date,
    q: str | None = None,
    car_model_id: int | None = None,
    include_expired: bool = False,
) -> list[PromotionOut]:
    """Active promotions by default; expired ones are hidden unless asked for (US-11)."""
    query = select(Promotion).order_by(Promotion.valid_to.desc().nulls_last(), Promotion.id)
    if q and q.strip():
        query = query.where(Promotion.title.ilike(f"%{q.strip()}%"))
    if car_model_id is not None:
        query = query.where(
            Promotion.id.in_(
                select(PromotionCarModel.promotion_id).where(PromotionCarModel.car_model_id == car_model_id)
            )
        )
    promotions = list(session.scalars(query))

    links = session.execute(
        select(PromotionCarModel.promotion_id, CarModel.name)
        .join(CarModel, CarModel.id == PromotionCarModel.car_model_id)
        .order_by(CarModel.name)
    ).all()
    applies: dict[int, list[str]] = {}
    for promotion_id, model_name in links:
        applies.setdefault(promotion_id, []).append(model_name)

    out = []
    for p in promotions:
        expired = p.valid_to is not None and p.valid_to < today
        if expired and not include_expired:
            continue
        out.append(
            PromotionOut(
                id=p.id,
                title=p.title,
                body_text=p.body_text,
                valid_from=p.valid_from,
                valid_to=p.valid_to,
                is_expired=expired,
                applies_to=applies.get(p.id, []),
            )
        )
    return out
