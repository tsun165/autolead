from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from src.config import get_settings

# Fail fast instead of hanging when the port accepts TCP but Postgres never answers.
engine = create_engine(get_settings().database_url, connect_args={"connect_timeout": 5})
SessionLocal = sessionmaker(bind=engine)


def get_session():
    """FastAPI dependency: one session per request."""
    with SessionLocal() as session:
        yield session
