import pytest
from sqlalchemy import text
from sqlalchemy.exc import OperationalError

from src.db.push_remote import enable_rls
from src.db.session import engine


@pytest.fixture
def conn():
    try:
        connection = engine.connect()
    except OperationalError:
        pytest.skip("Postgres not reachable")
    outer = connection.begin()
    yield connection
    outer.rollback()
    connection.close()


def _without_rls(conn) -> set[str]:
    rows = conn.execute(text("select tablename from pg_tables where schemaname = 'public' and not rowsecurity"))
    return {r[0] for r in rows}


def test_enable_rls_turns_it_on_for_every_public_table_missing_it(conn):
    conn.execute(text("create table zz_rls_probe (id int)"))
    assert "zz_rls_probe" in _without_rls(conn)

    enabled = enable_rls(conn)

    assert "zz_rls_probe" in enabled
    assert _without_rls(conn) == set()
    assert enable_rls(conn) == []  # nothing left to do the second time
