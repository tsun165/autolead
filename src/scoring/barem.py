"""Load the versioned scoring barem from config/scoring/<version>.yaml (ADR-008, ADR-022)."""

from pathlib import Path

import yaml
from pydantic import BaseModel

BAREM_DIR = Path(__file__).resolve().parents[2] / "config" / "scoring"


class Tiers(BaseModel):
    hot: int
    warm: int


class MinRule(BaseModel):
    min: int
    points: int


class MaxRule(BaseModel):
    max: int
    points: int


class ContactRules(BaseModel):
    no_answer_consecutive: list[MinRule]
    rejected: int


class Fields(BaseModel):
    finance: dict[str, int]
    co_decider: dict[str, int]
    interested_models: dict[str, int]
    milestones: dict[str, int]
    contact: ContactRules


class Barem(BaseModel):
    version: str
    status: str
    score_range: tuple[int, int]
    llm_adjustment_k: int
    tiers: Tiers
    fields: Fields
    urgency_days: list[MaxRule]


def load_barem(version: str) -> Barem:
    raw = yaml.safe_load((BAREM_DIR / f"{version}.yaml").read_text(encoding="utf-8"))
    return Barem.model_validate(raw)
