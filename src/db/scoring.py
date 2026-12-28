"""Score a lead from DB rows and store the result (ADR-006, ADR-008). LLM ±k adjustment: not yet."""

from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from src.config import get_settings
from src.db.models import Lead, Score
from src.db.signals import build_signals
from src.scoring.barem import Barem, load_barem
from src.scoring.engine import ScoreResult, score


def active_barem() -> Barem:
    return load_barem(get_settings().barem_version)


def latest_score(session: Session, lead_id: int) -> Score | None:
    query = select(Score).where(Score.lead_id == lead_id).order_by(Score.computed_at.desc(), Score.id.desc())
    return session.scalars(query.limit(1)).first()


def rescore_lead(session: Session, lead_id: int, trigger: str, today: date, barem: Barem | None = None) -> ScoreResult:
    """Recompute, refresh the cache on `leads`, and append to `scores` only when the result changed.

    The caller owns the transaction (no commit here).
    """
    barem = barem or active_barem()
    result = score(build_signals(session, lead_id), barem, today)

    previous = latest_score(session, lead_id)
    changed = previous is None or (previous.score, previous.tier, previous.rule_version) != (
        result.score,
        result.tier,
        result.rule_version,
    )
    if changed:
        session.add(
            Score(
                lead_id=lead_id,
                score=result.score,
                tier=result.tier,
                rule_version=result.rule_version,
                breakdown={
                    "contributions": [c.model_dump() for c in result.contributions],
                    "flags": result.flags,
                },
                llm_adjustment=result.llm_adjustment,
                trigger=trigger,
            )
        )

    lead = session.get_one(Lead, lead_id)
    lead.current_score = result.score
    lead.current_tier = result.tier
    session.flush()
    return result


def rescore_all(session: Session, trigger: str, today: date) -> int:
    """Rescore every lead except `invalid` ones (US-10). Returns how many were scored."""
    barem = active_barem()
    lead_ids = session.scalars(select(Lead.id).where(Lead.status != "invalid")).all()
    for lead_id in lead_ids:
        rescore_lead(session, lead_id, trigger, today, barem)
    return len(lead_ids)
