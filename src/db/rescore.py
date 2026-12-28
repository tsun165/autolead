"""Rescore all leads with the active barem (US-10). Run: python -m src.db.rescore"""

from datetime import date

from src.config import get_settings
from src.db.scoring import rescore_all
from src.db.session import SessionLocal

if __name__ == "__main__":
    with SessionLocal() as session:
        count = rescore_all(session, trigger="barem_release", today=date.today())
        session.commit()
    print(f"Rescored {count} leads with barem {get_settings().barem_version}")
