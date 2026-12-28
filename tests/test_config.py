from src.config import Settings


def test_database_url_gets_the_psycopg_driver():
    for url in ("postgres://u:p@h:5432/db", "postgresql://u:p@h:5432/db", "postgresql+psycopg://u:p@h:5432/db"):
        assert Settings(database_url=url).database_url == "postgresql+psycopg://u:p@h:5432/db"


def test_supabase_url_gets_the_psycopg_driver():
    assert Settings(supabase_database_url="postgres://u:p@h:5432/db").supabase_database_url.startswith(
        "postgresql+psycopg://"
    )
