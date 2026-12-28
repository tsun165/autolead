import logging
import mimetypes
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from src.api import errors
from src.api.auth import require_user
from src.api.routes import router
from src.config import get_settings
from src.services import tracing


def _fail_stale_imports() -> None:
    """An Excel batch still running was cut by the restart; mark it failed so "Nạp tiếp" can finish it (ADR-045)."""
    from src.db.session import SessionLocal
    from src.imports.service import fail_stale

    try:
        with SessionLocal() as db:
            fail_stale(db)
    except Exception:  # no DB at startup (tests, CI) must not stop the app
        logging.getLogger(__name__).warning("could not check stale imports", exc_info=True)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    print(f"Starting {settings.app_name} in {settings.app_env} mode")
    _fail_stale_imports()
    yield
    tracing.shutdown()  # flush Langfuse events (ADR-033)
    print("Shutting down...")


app = FastAPI(
    title="AutoLead",
    description="AI Agent built with LangGraph",
    version="1.0.0",
    lifespan=lifespan,
)

errors.install(app)
settings = get_settings()
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins.split(","),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router, prefix="/api/v1", dependencies=[Depends(require_user)])


@app.get("/health")
async def health():
    return {"status": "ok", "env": settings.app_env}


# Serve the built UI (npm --prefix frontend run build) from the same app; /api and /health
# are registered first, so they take precedence over this catch-all mount.
FRONTEND_DIST = Path(__file__).resolve().parents[1] / "frontend" / "dist"
if FRONTEND_DIST.is_dir():
    # Windows can map .js to text/plain via the registry; browsers then refuse the module.
    mimetypes.add_type("text/javascript", ".js")
    app.mount("/", StaticFiles(directory=FRONTEND_DIST, html=True), name="frontend")
