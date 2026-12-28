"""Read endpoints against the seeded local Postgres (python -m src.db.seed); skipped without DB."""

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


def test_leads_sorted_by_score_without_invalid(client):
    leads = client.get("/api/v1/leads").json()
    assert leads
    scores = [lead["score"] for lead in leads]
    assert scores == sorted(scores, reverse=True)
    for lead in leads:
        assert client.get(f"/api/v1/leads/{lead['id']}").json()["id"] == lead["id"]
        assert len(lead["reasons"]) <= 5  # ADR-034: up to 5 reasons


def test_every_reason_quote_is_verbatim_in_its_raw_entry(client):
    for lead in client.get("/api/v1/leads").json():
        for reason in lead["reasons"]:
            raw = client.get(f"/api/v1/raw-entries/{reason['raw_entry_id']}").json()
            assert raw["lead_id"] == lead["id"]
            assert reason["quote"] in raw["text_original"]


def test_lead_filters(client):
    hot = client.get("/api/v1/leads", params={"tier": "hot"}).json()
    assert all(lead["tier"] == "hot" for lead in hot)
    first = client.get("/api/v1/leads").json()[0]
    assert [lead["id"] for lead in client.get("/api/v1/leads", params={"q": f"#{first['id']}"}).json()] == [first["id"]]
    assert client.get("/api/v1/leads", params={"tier": "lukewarm"}).status_code == 422


def test_missing_ids_are_404(client):
    assert client.get("/api/v1/leads/999999").status_code == 404
    assert client.get("/api/v1/raw-entries/999999").status_code == 404


def test_car_models_price_from_is_cheapest_color(client):
    for model in client.get("/api/v1/car-models").json():
        assert model["price_from"] == min(c["price"] for c in model["colors"])


def test_expired_promotions_hidden_by_default(client):
    active = client.get("/api/v1/promotions").json()
    everything = client.get("/api/v1/promotions", params={"include_expired": True}).json()
    assert not any(p["is_expired"] for p in active)
    assert len(everything) >= len(active)
