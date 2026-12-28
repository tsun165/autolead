"""Inventory summary against the seeded local Postgres; skipped when the DB is unreachable."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from src.db.session import SessionLocal
from src.main import app


@pytest.fixture
def client():
    try:
        with SessionLocal() as s:
            s.connection()
    except OperationalError:
        pytest.skip("Postgres not reachable")
    return TestClient(app)


def test_inventory_totals_and_sold_out_colors(client):
    body = client.get("/api/v1/inventory", params={"name": "VF 5"}).json()
    assert [m["name"] for m in body] == ["VF 5"]
    vf5 = body[0]
    assert vf5["total_qty"] == sum(c["stock_qty"] for c in vf5["colors"])
    assert any(c["stock_qty"] == 0 for c in vf5["colors"])  # sold-out colors are still listed
