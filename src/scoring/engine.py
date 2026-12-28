"""Rule-based lead scoring (ADR-006, ADR-019, ADR-022). Pure: no DB, no LLM calls."""

from datetime import date
from typing import Literal

from pydantic import BaseModel, Field

from src.scoring.barem import Barem

Tier = Literal["hot", "warm", "cold"]


class LeadSignals(BaseModel):
    """Current signal state of a lead; every field defaults to unknown (scores 0)."""

    finance: Literal["unknown", "insufficient", "enough_with_loan", "enough_cash"] = "unknown"
    co_decider: Literal["unknown", "self", "yes_not_involved", "yes_involved"] = "unknown"
    interested_model_count: int = Field(default=0, ge=0)
    expected_purchase_date: date | None = None
    test_drive_done: bool = False
    deposit_status: Literal["none", "placed", "cancelled"] = "none"  # from the latest deposit event
    consecutive_no_answer: int = Field(default=0, ge=0)
    last_contact_rejected: bool = False


class Contribution(BaseModel):
    code: str
    points: int


class ScoreResult(BaseModel):
    score: int
    tier: Tier
    rule_version: str
    contributions: list[Contribution]
    llm_adjustment: int
    flags: list[str]

    def top_reasons(self, n: int) -> list[Contribution]:
        positives = [c for c in self.contributions if c.points > 0]
        return sorted(positives, key=lambda c: -c.points)[:n]

    def top_barriers(self, n: int) -> list[Contribution]:
        negatives = [c for c in self.contributions if c.points < 0]
        return sorted(negatives, key=lambda c: c.points)[:n]


def _models_key(count: int) -> str:
    if count == 0:
        return "unknown"
    return "one" if count == 1 else "many"


def score(signals: LeadSignals, barem: Barem, today: date, llm_adjustment: int = 0) -> ScoreResult:
    fields = barem.fields
    items: list[tuple[str, int]] = [
        (f"finance.{signals.finance}", fields.finance[signals.finance]),
        (f"co_decider.{signals.co_decider}", fields.co_decider[signals.co_decider]),
    ]
    models_key = _models_key(signals.interested_model_count)
    items.append((f"interested_models.{models_key}", fields.interested_models[models_key]))

    if signals.test_drive_done:
        items.append(("milestones.test_drive_done", fields.milestones["test_drive_done"]))
    if signals.deposit_status == "placed":
        items.append(("milestones.deposit_placed", fields.milestones["deposit_placed"]))
    elif signals.deposit_status == "cancelled":
        items.append(("milestones.deposit_cancelled", fields.milestones["deposit_cancelled"]))

    no_answer = [r for r in fields.contact.no_answer_consecutive if signals.consecutive_no_answer >= r.min]
    if no_answer:
        items.append(("contact.no_answer_consecutive", max(no_answer, key=lambda r: r.min).points))
    if signals.last_contact_rejected:
        items.append(("contact.rejected", fields.contact.rejected))

    flags: list[str] = []
    if signals.expected_purchase_date is not None:
        days = (signals.expected_purchase_date - today).days
        if days < 0:
            flags.append("urgency.date_passed")
        else:
            rule = next((r for r in barem.urgency_days if days <= r.max), None)
            if rule is not None:
                items.append((f"urgency.within_{rule.max}_days", rule.points))

    contributions = [Contribution(code=code, points=pts) for code, pts in items if pts != 0]
    k = barem.llm_adjustment_k
    applied = max(-k, min(k, llm_adjustment))
    low, high = barem.score_range
    total = max(low, min(high, sum(c.points for c in contributions) + applied))

    if total >= barem.tiers.hot:
        tier: Tier = "hot"
    elif total >= barem.tiers.warm:
        tier = "warm"
    else:
        tier = "cold"

    return ScoreResult(
        score=total,
        tier=tier,
        rule_version=barem.version,
        contributions=contributions,
        llm_adjustment=applied,
        flags=flags,
    )
