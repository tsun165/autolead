"""Stock per model and color (ADR-024, ADR-025). Shared by the API and the chat agent's tool."""

from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from src.db.models import CarModel, CarModelColor, Color


class ColorStock(BaseModel):
    color: str
    hex: str | None
    price: int
    stock_qty: int


class ModelStock(BaseModel):
    car_model_id: int
    name: str
    total_qty: int
    colors: list[ColorStock]


def inventory_summary(session: Session, name: str | None = None) -> list[ModelStock]:
    """Every model with its colors, price and stock; sold-out colors (0) are kept."""
    query = (
        select(CarModel, CarModelColor, Color)
        .join(CarModelColor, CarModelColor.car_model_id == CarModel.id)
        .join(Color, Color.id == CarModelColor.color_id)
        .order_by(CarModel.name, Color.name)
    )
    if name:
        query = query.where(CarModel.name.ilike(f"%{name}%"))

    by_model: dict[int, ModelStock] = {}
    for model, variant, color in session.execute(query):
        entry = by_model.setdefault(
            model.id, ModelStock(car_model_id=model.id, name=model.name, total_qty=0, colors=[])
        )
        entry.colors.append(
            ColorStock(color=color.name, hex=color.hex, price=variant.price, stock_qty=variant.stock_qty)
        )
        entry.total_qty += variant.stock_qty
    return list(by_model.values())
