"""Push schema + mock data to the deploy DB (ADR-029). Run only on purpose.

The target URL is SUPABASE_DATABASE_URL, read from .env through src.config and never printed.

    python -m src.db.push_remote --check     # read-only: connect and show what is there
    python -m src.db.push_remote --migrate   # alembic upgrade head + RLS on new tables, KEEPS the data
    python -m src.db.push_remote --yes       # alembic upgrade head + seed (WIPES the target tables)
"""

import os
import subprocess
import sys

from sqlalchemy import create_engine, inspect, text

from src.config import get_settings


def _url() -> str:
    url = get_settings().supabase_database_url
    if not url:
        sys.exit("SUPABASE_DATABASE_URL is empty in .env — nothing to do.")
    return url


def check(url: str) -> None:
    engine = create_engine(url)
    with engine.connect() as conn:
        print("server:", conn.execute(text("show server_version")).scalar())
        tables = sorted(inspect(conn).get_table_names())
        print("tables:", len(tables))
        for name in tables:
            print(f"  {name}: {conn.execute(text(f'select count(*) from {name}')).scalar()}")
    engine.dispose()


def push(url: str) -> None:
    env = {**os.environ, "DATABASE_URL": url}  # env beats .env in pydantic-settings
    subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], env=env, check=True)
    subprocess.run([sys.executable, "-m", "src.db.seed"], env=env, check=True)


def enable_rls(conn) -> list[str]:
    """RLS on, no policy, for every public table missing it (ADR-029): REST is blocked, the backend is not."""
    tables = conn.execute(text("select tablename from pg_tables where schemaname = 'public' and not rowsecurity"))
    names = sorted(r[0] for r in tables)
    for name in names:
        conn.execute(text(f'alter table "{name}" enable row level security'))
    return names


def migrate(url: str) -> None:
    env = {**os.environ, "DATABASE_URL": url}
    subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], env=env, check=True)
    engine = create_engine(url)
    with engine.begin() as conn:
        print("RLS enabled on:", ", ".join(enable_rls(conn)) or "(none)")
        print("alembic:", conn.execute(text("select version_num from alembic_version")).scalar())
    engine.dispose()


def main() -> None:
    url = _url()
    if "--check" in sys.argv:
        check(url)
    elif "--migrate" in sys.argv:
        migrate(url)
        check(url)
    elif "--yes" in sys.argv:
        push(url)
        check(url)
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
