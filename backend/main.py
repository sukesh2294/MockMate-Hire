import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.ai.client import shutdown_gemini_executor
from app.api.routes import router as api_router
from app.api.routes.health import get_process_rss_mb
from app.core.config import settings
from app.db.base import Base
from app.db.session import engine

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings.validate_startup_config()
    logger.info(
        "Starting %s (rss_mb=%s) with config: %s",
        settings.PROJECT_NAME,
        get_process_rss_mb(),
        settings.safe_summary(),
    )
    if settings.ENVIRONMENT != "test":
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
    try:
        yield
    finally:
        logger.info("Shutting down %s; closing Gemini executor and database engine.", settings.PROJECT_NAME)
        shutdown_gemini_executor(wait=False)
        await engine.dispose()


app = FastAPI(
    title=settings.PROJECT_NAME,
    description=(
        "MockMate Hire backend API for interviews, "
        "candidate evaluation and LiveKit orchestration."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

cors_kwargs = {
    "allow_origins": settings.ALLOW_ORIGINS,
    "allow_credentials": True,
    "allow_methods": ["*"],
    "allow_headers": ["*"],
}
if settings.ALLOW_ORIGIN_REGEX:
    cors_kwargs["allow_origin_regex"] = settings.ALLOW_ORIGIN_REGEX

app.add_middleware(CORSMiddleware, **cors_kwargs)

app.include_router(api_router, prefix="/api")


@app.get("/health/ping")
async def ping():
    return {"status": "ok", "message": "pong"}
