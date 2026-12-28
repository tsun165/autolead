"""Delete agent audit rows older than 90 days (ADR-039). RAW and history are kept: they are the source of truth.

python -m src.db.retention
"""

from datetime import UTC, datetime, timedelta

from sqlalchemy import delete
from sqlalchemy.orm import Session

from src.db.models import AgentRun

KEEP_DAYS = 90


def purge(db: Session, now: datetime | None = None) -> int:
    cutoff = (now or datetime.now(UTC)) - timedelta(days=KEEP_DAYS)
    deleted = db.execute(delete(AgentRun).where(AgentRun.created_at < cutoff)).rowcount
    db.commit()
    return deleted


if __name__ == "__main__":
    from src.db.session import SessionLocal

    with SessionLocal() as session:
        print(f"Đã xoá {purge(session)} dòng agent_runs quá {KEEP_DAYS} ngày.")
