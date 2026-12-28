from unittest.mock import AsyncMock

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from src.api import auth
from src.config import get_settings
from src.main import app
from src.services import tracing


@pytest.fixture(autouse=True)
def no_tracing(monkeypatch):
    """Tests never send traces, even when LANGFUSE_* keys are in .env."""
    monkeypatch.setattr(tracing, "client", lambda: None)


@pytest.fixture(autouse=True)
def no_login_gate(monkeypatch):
    """API tests run without the login gate (ADR-031), even when SUPABASE_URL is in .env.

    tests/test_api/test_auth.py turns the gate on itself with its own settings.
    """
    settings = get_settings().model_copy(update={"supabase_url": ""})
    monkeypatch.setattr(auth, "get_settings", lambda: settings)


@pytest_asyncio.fixture
async def client():
    """Async HTTP client for testing API endpoints."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


@pytest.fixture
def mock_llm():
    """Mock LLM to avoid calling OpenAI during tests.

    Usage in test:
        def test_something(mock_llm):
            # LLM calls will return mock response instead of hitting OpenAI
            ...
    """
    mock = AsyncMock()
    mock.ainvoke.return_value = AsyncMock(content="Mocked LLM response")
    return mock
