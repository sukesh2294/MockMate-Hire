from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db_session
from app.core.config import settings

router = APIRouter()


def get_process_rss_mb() -> Optional[float]:
    """Return current process RSS in MB without adding mandatory dependencies."""
    try:
        import psutil  # type: ignore

        return round(psutil.Process().memory_info().rss / (1024 * 1024), 1)
    except Exception:
        pass
    try:
        import resource

        usage = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        # Linux reports KB; macOS reports bytes.
        divisor = 1024 * 1024 if usage > 10_000_000 else 1024
        return round(usage / divisor, 1)
    except Exception:
        return None


@router.get("/ping")
async def ping() -> dict:
    return {"status": "ok", "message": "MockMate Hire backend is running"}


@router.get("/ready")
async def readiness(db: AsyncSession = Depends(get_db_session)) -> dict:
    """Readiness probe verifying database connectivity without exposing secrets."""
    try:
        await db.execute(text("SELECT 1"))
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database unavailable",
        ) from exc

    return {
        "status": "ready",
        "database": "ok",
        "environment": settings.ENVIRONMENT,
        "rss_mb": get_process_rss_mb(),
    }
