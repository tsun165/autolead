import pytest
from sqlalchemy.exc import OperationalError

from src.db.session import SessionLocal
from src.main import FRONTEND_DIST


@pytest.mark.asyncio
async def test_health(client):
    response = await client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"


@pytest.mark.asyncio
async def test_chat_message_empty_text_rejected(client):
    response = await client.post("/api/v1/chat/sessions/1/messages", json={"text": ""})
    assert response.status_code == 422  # Validation error


@pytest.mark.asyncio
async def test_chat_message_to_unknown_session_is_404(client):
    try:
        with SessionLocal() as db:
            db.connection()
    except OperationalError:
        pytest.skip("Postgres not reachable")
    response = await client.post("/api/v1/chat/sessions/999999/messages", json={"text": "chào"})
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_built_frontend_is_served_when_present(client):
    if not FRONTEND_DIST.is_dir():
        pytest.skip("frontend not built")
    response = await client.get("/")
    assert response.status_code == 200
    assert '<div id="root">' in response.text
    script = next(p for p in (FRONTEND_DIST / "assets").iterdir() if p.suffix == ".js")
    asset = await client.get(f"/assets/{script.name}")
    assert asset.headers["content-type"].startswith("text/javascript")
