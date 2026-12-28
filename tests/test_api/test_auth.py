"""Login gate on /api (ADR-031). Supabase is faked; no network."""

import httpx
import pytest
from fastapi.testclient import TestClient

from src.api import auth
from src.config import Settings
from src.main import app

client = TestClient(app)


@pytest.fixture
def gate_on(monkeypatch):
    settings = Settings(supabase_url="https://example.supabase.co", supabase_publishable_key="sb_publishable_x")
    monkeypatch.setattr(auth, "get_settings", lambda: settings)
    monkeypatch.setattr(auth, "_valid_until", {})
    calls = []

    def fake_get(url, headers, timeout):
        calls.append(headers["Authorization"])
        return httpx.Response(200 if headers["Authorization"] == "Bearer good" else 401)

    monkeypatch.setattr(auth.httpx, "get", fake_get)
    return calls


def test_api_needs_a_token_when_the_gate_is_on(gate_on):
    assert client.get("/api/v1/car-models").status_code == 401
    assert client.get("/api/v1/car-models", headers={"Authorization": "Bearer bad"}).status_code == 401
    assert client.get("/health").status_code == 200  # Render's health check stays open
    assert gate_on == ["Bearer bad"]  # no token → rejected without asking Supabase


def test_valid_token_is_checked_once_then_remembered(gate_on):
    assert auth.require_user("Bearer good") == "user"  # the fake reply has no account id
    assert auth.require_user("Bearer good") == "user"
    assert gate_on == ["Bearer good"]


def test_gate_is_off_without_supabase_url(monkeypatch):
    monkeypatch.setattr(auth, "get_settings", lambda: Settings(supabase_url=""))
    assert auth.require_user(None) == auth.LOCAL_USER
